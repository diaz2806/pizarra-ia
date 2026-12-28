"""Pasos del pipeline que encadenan las capas, sin depender de Airflow.

Silver se guarda en ``<base>/silver/<tipo>/<match_id>.pkl`` para pasarlo de una tarea
a otra: los DataFrames no caben en un XCom. Se usa pickle porque conserva los tipos;
solo se leen ficheros que escribe este mismo módulo.
"""

import json
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import bindparam, func, select

from pizarra.gold import modelo
from pizarra.ingesta.apodos import cargar_apodos_de_bronze
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.gold import CARGAR, cargar_partido
from pizarra.metricas import xg
from pizarra.torneos import EURO_2024, TORNEOS
from pizarra.ingesta.silver import (
    alineacion_silver,
    areas_360_silver,
    fotos_volteadas,
    fotos_360_silver,
    cambio_tactico_silver,
    eventos_silver,
    partido_silver,
)
from pizarra import rag
from pizarra.consultas import Consultas
from pizarra.ingesta import wyscout
from pizarra.metricas.calcular import (
    calcular_metricas_360,
    calcular_metricas_partido,
    cargar_estilos,
    cargar_metricas,
    cargar_metricas_360,
    cargar_rejilla,
    fotos_gold,
    rejilla_gold,
)

# En el orden de los argumentos de `cargar_partido`.
TABLAS_SILVER = ("partido", "eventos", "alineacion", "cambio_tactico")
TABLAS_SILVER_360 = ("fotos_360", "areas_360")  # opcionales: no todo partido tiene 360
PARTIDOS_EURO_2024 = EURO_2024.partidos_esperados

registro = logging.getLogger(__name__)


def _ruta_silver(base, tipo, match_id):
    return Path(base) / "silver" / tipo / f"{match_id}.pkl"


def _leer_bronze(base, tipo, identificador):
    return json.loads(ruta_bronze(base, tipo, identificador).read_text(encoding="utf-8"))


def silver_de_eventos(eventos):
    """Bronze → Silver de los eventos de un partido (el JSON de StatsBomb).

    Devuelve `(eventos, alineacion, cambio_tactico)`, validados con Pandera. Es el
    camino de la Euro y de los partidos subidos (`pizarra.ingesta.subida`).
    """
    return (
        eventos_silver(eventos),
        alineacion_silver(eventos),
        cambio_tactico_silver(eventos),
    )


def calcular_y_cargar_metricas(engine, match_id, eventos, alineacion, cambio_tactico, rejilla):
    """Calcula las métricas de un partido con su Silver y las guarda en Gold.

    `engine` puede ser una `Connection` con la transacción abierta, para que la carga
    del partido y la de sus métricas se confirmen juntas.
    """
    cargar_metricas(
        engine,
        match_id,
        *calcular_metricas_partido(eventos, alineacion, cambio_tactico, rejilla),
    )
    # Métricas 360 (ADR 0018): con las fotos que haya en Gold; sin ellas, sin filas.
    cargar_metricas_360(
        engine, match_id, *calcular_metricas_360(eventos, fotos_gold(engine, match_id))
    )


def transformar_partido(base, match_id, torneo=EURO_2024):
    """Bronze → Silver de un partido del `torneo` (por defecto la Euro).

    Sobrescribe lo que hubiera en Silver. El origen del torneo queda en Silver.
    """
    partidos = _leer_bronze(
        base, "partidos", f"{torneo.competicion_id}_{torneo.temporada_id}"
    )
    eventos = _leer_bronze(base, "eventos", match_id)
    tablas = (
        partido_silver(partidos, match_id, origen=torneo.origen),
        *silver_de_eventos(eventos),
    )
    # Datos 360 (ADR 0018): sin fichero en Bronze no hay Silver 360, y se borra el de una
    # transformación anterior para que Gold no cargue fotos que ya no están.
    ruta_360 = ruta_bronze(base, "frames360", match_id)
    if ruta_360.exists():
        frames = json.loads(ruta_360.read_text(encoding="utf-8"))
        volteadas = fotos_volteadas(frames, tablas[1])
        tablas_360 = (fotos_360_silver(frames, volteadas), areas_360_silver(frames, volteadas))
    else:
        tablas_360 = ()
    for tipo, tabla in zip(TABLAS_SILVER, tablas):
        ruta = _ruta_silver(base, tipo, match_id)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tabla.to_pickle(ruta)
    for tipo, tabla in zip(TABLAS_SILVER_360, tablas_360 or (None, None)):
        ruta = _ruta_silver(base, tipo, match_id)
        if tabla is None:
            ruta.unlink(missing_ok=True)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tabla.to_pickle(ruta)


def leer_eventos_silver(base, match_id):
    """Eventos Silver de un partido; `FileNotFoundError` si no se ha transformado."""
    return pd.read_pickle(_ruta_silver(base, "eventos", match_id))


def cargar_silver(engine, base, match_id, torneo=EURO_2024):
    """Silver → Gold de un partido.

    El origen sale de Silver (lo guardó `transformar_partido`); si falta, el del
    `torneo` (por defecto la Euro).
    """
    tablas = [pd.read_pickle(_ruta_silver(base, tipo, match_id)) for tipo in TABLAS_SILVER]
    origen = tablas[0]["origen"].iloc[0] if "origen" in tablas[0] else torneo.origen
    # Sin Silver 360 (el partido no tiene fichero) se carga igual, sin fotos.
    fotos, areas = (
        pd.read_pickle(ruta) if (ruta := _ruta_silver(base, tipo, match_id)).exists() else None
        for tipo in TABLAS_SILVER_360
    )
    cargar_partido(engine, *tablas, origen=origen, fotos_360_df=fotos, areas_360_df=areas)
    # Los apodos («Lautaro Martínez») salen de la alineación de Bronze, si está.
    cargar_apodos_de_bronze(engine, base, match_id)


def cargar_metricas_silver(engine, base, match_id):
    """Calcula las métricas de un partido desde Silver y las guarda en Gold."""
    silver = (
        pd.read_pickle(_ruta_silver(base, tipo, match_id))
        for tipo in ("eventos", "alineacion", "cambio_tactico")
    )
    calcular_y_cargar_metricas(engine, match_id, *silver, rejilla_gold(engine))


ORIGEN_XT = "Wyscout 2017/18, cinco grandes ligas"


def entrenar_xt_gold(engine, base, forzar=False):
    """Entrena la rejilla de xT con `<base>/wyscout` y la guarda en Gold.

    Si Gold ya la tiene, no hace nada salvo con `forzar`. Si faltan los ficheros de
    Wyscout, tampoco: las métricas ajustan el xT con cada partido. Devuelve el resumen
    del entrenamiento o `None` si no ha entrenado.
    """
    if not forzar and rejilla_gold(engine) is not None:
        return None
    rutas = wyscout.ficheros(Path(base) / "wyscout")
    if not rutas:
        return None
    rejilla, resumen = wyscout.entrenar_rejilla(rutas)
    cargar_rejilla(engine, rejilla, ORIGEN_XT)
    return resumen


def calcular_xg_propio_gold(engine, base, modelo_xg=CARGAR):
    """Rellena `gold.evento.xg_propio` de los partidos que ya están en Gold.

    Para cada partido con Silver en `<base>/silver/`, calcula el xG propio de sus tiros
    y lo escribe. Sin modelo (`modelos/xg.joblib`) no hace nada. Devuelve cuántos
    tiros ha actualizado.
    """
    if modelo_xg is CARGAR:
        try:
            modelo_xg = xg.cargar_modelo()
        except Exception:  # p. ej. otra versión de scikit-learn: no debe parar el DAG
            registro.exception("No se ha podido cargar el modelo de xG propio")
            modelo_xg = None
    if modelo_xg is None:
        registro.warning("Sin modelo de xG propio en %s: no se calcula", xg.RUTA_MODELO)
        return 0
    engine = modelo.preparar_engine(engine)
    tabla = modelo.evento
    with engine.begin() as conexion:
        ids = [fila[0] for fila in conexion.execute(select(modelo.partido.c.id))]
        actualizados = 0
        for match_id in sorted(ids):
            try:
                eventos = leer_eventos_silver(base, match_id)
            except FileNotFoundError:
                continue
            valores = xg.xg_propio_eventos(eventos.reset_index(drop=True), modelo_xg)
            filas = [
                {"identificador": evento_id, "valor": float(valor)}
                for evento_id, valor in zip(eventos["id"], valores)
                if valor == valor  # sin NaN
            ]
            if filas:
                conexion.execute(
                    tabla.update()
                    .where(tabla.c.id == bindparam("identificador"))
                    .values(xg_propio=bindparam("valor")),
                    filas,
                )
                actualizados += len(filas)
    return actualizados


def indexar_rag_gold(engine, carpeta_informes=None, embebedor=None):
    """Rehace el índice del RAG (`gold.fragmento`): fichas de los partidos de Gold e
    informes de `carpeta_informes`, con sus embeddings.

    Necesita pgvector en PostgreSQL y el modelo de embeddings en Ollama. Si Ollama no
    responde, avisa y no indexa: el resto del pipeline no depende del RAG. Devuelve el
    resumen de `pizarra.rag.indexar` o `None`.
    """
    rag.crear_tablas_rag(engine)
    try:
        embebedor = embebedor or rag.Embebedor()
        return rag.indexar(engine, Consultas(engine), embebedor, carpeta_informes)
    except Exception as error:  # noqa: BLE001  (sin Ollama no hay índice, pero sí datos)
        if type(error).__module__.startswith(("openai", "httpx", "httpcore")):
            registro.warning("RAG sin indexar: no responde el modelo de embeddings (%s)", error)
            return None
        raise


def cargar_estilos_gold(engine):
    """Agrupa las selecciones por estilo con las métricas de Gold y lo guarda.

    Es de todo el torneo: va una sola vez, tras las métricas de todos los partidos.
    Sustituye la tabla entera, así que se puede repetir. Devuelve cuántas
    selecciones guardó.
    """
    return cargar_estilos(engine)


def comprobar_calidad(engine, partidos_esperados=None, torneos=TORNEOS):
    """Falla si Gold no tiene todos los partidos, cada uno con eventos y 2 onces.

    Un once son 11 titulares de una misma selección. Por defecto se comprueba el
    número de partidos de cada torneo de `torneos` por separado (por su `origen`).
    Con `partidos_esperados` se cuentan, en cambio, todos los partidos de Gold. Si algún
    partido de la Euro no tiene datos 360 (`gold.foto_360`), lo avisa sin fallar.
    """
    eventos = modelo.evento.c
    alineacion = modelo.alineacion.c
    with modelo.preparar_engine(engine).connect() as conexion:
        filas_partido = conexion.execute(
            select(modelo.partido.c.id, modelo.partido.c.origen)
        ).fetchall()
        partidos = [fila[0] for fila in filas_partido]
        con_eventos = {
            fila[0]
            for fila in conexion.execute(select(eventos.partido_id).distinct())
        }
        euro = [
            fila[0]
            for fila in conexion.execute(
                select(modelo.partido.c.id).where(
                    modelo.partido.c.origen == modelo.ORIGEN_EURO
                )
            )
        ]
        con_360 = {
            fila[0]
            for fila in conexion.execute(select(modelo.foto_360.c.partido_id).distinct())
        }
        titulares = conexion.execute(
            select(alineacion.partido_id, func.count()).group_by(
                alineacion.partido_id, alineacion.seleccion_id
            )
        ).fetchall()

    onces = {}
    for partido_id, jugadores in titulares:
        onces.setdefault(partido_id, []).append(jugadores)

    # Aviso, no error: la Euro funciona sin 360, pero la vista y las métricas 360 no.
    sin_360 = sorted(set(euro) - con_360)
    if sin_360:
        registro.warning(
            "Gold: %d partidos de la Euro sin datos 360: %s", len(sin_360), sin_360
        )

    errores = []
    if partidos_esperados is not None:
        if len(partidos) != partidos_esperados:
            errores.append(f"hay {len(partidos)} partidos y deben ser {partidos_esperados}")
    else:
        for torneo in torneos:
            hay = sum(1 for _, origen in filas_partido if origen == torneo.origen)
            if hay != torneo.partidos_esperados:
                errores.append(
                    f"hay {hay} partidos y deben ser {torneo.partidos_esperados} "
                    f"({torneo.nombre})"
                )
    for partido_id in sorted(partidos):
        if partido_id not in con_eventos:
            errores.append(f"el partido {partido_id} no tiene eventos")
        if onces.get(partido_id) != [11, 11]:
            errores.append(
                f"el partido {partido_id} no tiene 2 onces "
                f"(titulares por selección: {onces.get(partido_id, [])})"
            )
    if errores:
        raise ValueError("Gold no pasa el control de calidad: " + "; ".join(errores))
