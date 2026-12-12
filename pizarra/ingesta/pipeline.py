"""Pasos del pipeline que encadenan las capas, sin depender de Airflow.

Silver se guarda en ``<base>/silver/<tipo>/<match_id>.pkl`` para pasarlo de una tarea
a otra: los DataFrames no caben en un XCom. Se usa pickle porque conserva los tipos;
solo se leen ficheros que escribe este mismo módulo.
"""

import json
from pathlib import Path

import pandas as pd
from sqlalchemy import func, select

from pizarra.gold import modelo
from pizarra.ingesta.bronze import COMPETICION, TEMPORADA, ruta_bronze
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
    partido_silver,
)
from pizarra.metricas.calcular import (
    calcular_metricas_partido,
    cargar_estilos,
    cargar_metricas,
)

# En el orden de los argumentos de `cargar_partido`.
TABLAS_SILVER = ("partido", "eventos", "alineacion", "cambio_tactico")
PARTIDOS_EURO_2024 = 51


def _ruta_silver(base, tipo, match_id):
    return Path(base) / "silver" / tipo / f"{match_id}.pkl"


def _leer_bronze(base, tipo, identificador):
    return json.loads(ruta_bronze(base, tipo, identificador).read_text(encoding="utf-8"))


def transformar_partido(base, match_id):
    """Bronze → Silver de un partido. Sobrescribe lo que hubiera en Silver."""
    partidos = _leer_bronze(base, "partidos", f"{COMPETICION}_{TEMPORADA}")
    eventos = _leer_bronze(base, "eventos", match_id)
    tablas = (
        partido_silver(partidos, match_id),
        eventos_silver(eventos),
        alineacion_silver(eventos),
        cambio_tactico_silver(eventos),
    )
    for tipo, tabla in zip(TABLAS_SILVER, tablas):
        ruta = _ruta_silver(base, tipo, match_id)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tabla.to_pickle(ruta)


def leer_eventos_silver(base, match_id):
    """Eventos Silver de un partido; `FileNotFoundError` si no se ha transformado."""
    return pd.read_pickle(_ruta_silver(base, "eventos", match_id))


def cargar_silver(engine, base, match_id):
    """Silver → Gold de un partido."""
    cargar_partido(
        engine,
        *(pd.read_pickle(_ruta_silver(base, tipo, match_id)) for tipo in TABLAS_SILVER),
    )


def cargar_metricas_silver(engine, base, match_id):
    """Calcula las métricas de un partido desde Silver y las guarda en Gold."""
    silver = (
        pd.read_pickle(_ruta_silver(base, tipo, match_id))
        for tipo in ("eventos", "alineacion", "cambio_tactico")
    )
    cargar_metricas(engine, match_id, *calcular_metricas_partido(*silver))


def cargar_estilos_gold(engine):
    """Agrupa las selecciones por estilo con las métricas de Gold y lo guarda.

    Es de todo el torneo: va una sola vez, tras las métricas de todos los partidos.
    Sustituye la tabla entera, así que se puede repetir. Devuelve cuántas
    selecciones guardó.
    """
    return cargar_estilos(engine)


def comprobar_calidad(engine, partidos_esperados=PARTIDOS_EURO_2024):
    """Falla si Gold no tiene todos los partidos, cada uno con eventos y 2 onces.

    Un once son 11 titulares de una misma selección.
    """
    eventos = modelo.evento.c
    alineacion = modelo.alineacion.c
    with modelo.preparar_engine(engine).connect() as conexion:
        partidos = [
            fila[0] for fila in conexion.execute(select(modelo.partido.c.id))
        ]
        con_eventos = {
            fila[0]
            for fila in conexion.execute(select(eventos.partido_id).distinct())
        }
        titulares = conexion.execute(
            select(alineacion.partido_id, func.count()).group_by(
                alineacion.partido_id, alineacion.seleccion_id
            )
        ).fetchall()

    onces = {}
    for partido_id, jugadores in titulares:
        onces.setdefault(partido_id, []).append(jugadores)

    errores = []
    if len(partidos) != partidos_esperados:
        errores.append(f"hay {len(partidos)} partidos y deben ser {partidos_esperados}")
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
