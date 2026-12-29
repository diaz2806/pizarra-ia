"""Calcula las métricas de un partido y las guarda en Gold.

Las cifras las calculan los demás módulos de `pizarra.metricas`; aquí solo se
reúnen, se cambian los nombres de selección y jugador por sus ids y se cargan.

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.
"""

import numpy as np
import pandas as pd
from sqlalchemy import select

from pizarra.gold import metricas as tablas
from pizarra.gold import modelo
from pizarra.ingesta.gold import _filas, _insertar, transaccion
from pizarra.metricas.dominio import TRAMOS, dominio_por_tramos
from pizarra.metricas.estilos import RASGOS, agrupar_estilos, etiqueta_estilo
from pizarra.metricas.formaciones import formacion_inicial
from pizarra.metricas import presion
from pizarra.metricas.presion import altura_recuperacion, ppda
from pizarra.metricas.red_pases import red_de_pases
from pizarra.metricas.xt import COLUMNAS, FILAS, xt_por_equipo, xt_por_jugador
from pizarra.torneos import TORNEOS

# En el orden en que se devuelven y se cargan.
TABLAS = (
    tablas.metrica_tramo,
    tablas.metrica_partido,
    tablas.red_pases_nodo,
    tablas.red_pases_arista,
    tablas.xt_jugador,
    tablas.xt_seleccion,
)

# Estilos de juego: grupos y semilla fijos para que el resultado se repita.
ESTILOS_K = 3
ESTILOS_SEMILLA = 0


def _columnas(tabla):
    """Columnas de la tabla que salen del DataFrame (`partido_id` va aparte)."""
    return [columna.name for columna in tabla.columns if columna.name != "partido_id"]


def _ids(eventos, nombre, id_):
    """Diccionario nombre -> id a partir de dos columnas de los eventos."""
    pares = eventos[[nombre, id_]].dropna().drop_duplicates()
    return dict(zip(pares[nombre], pares[id_]))


def calcular_metricas_partido(eventos, alineacion, cambio_tactico, rejilla_xt=None):
    """Métricas de un partido a partir de los DataFrames de Silver.

    Devuelve `(metrica_tramo, metrica_partido, red_pases_nodo, red_pases_arista,
    xt_jugador, xt_seleccion)`, con las columnas de las tablas de Gold del mismo nombre salvo `partido_id`.

    `rejilla_xt` es la rejilla entrenada de `gold.xt_rejilla` (`rejilla_gold`); sin
    ella, el xT se ajusta con los eventos del partido.

    `cambio_tactico` no se usa todavía: ninguna de las tablas guarda los
    cambios de sistema, que ya están en `gold.cambio_tactico`.
    """
    selecciones = _ids(eventos, "team", "team_id")

    dominio = dominio_por_tramos(eventos)
    dominio["seleccion_id"] = dominio["seleccion"].map(selecciones)

    partido, nodos, aristas = [], [], []
    for equipo, seleccion_id in selecciones.items():
        partido.append(
            {
                "seleccion_id": seleccion_id,
                "ppda": ppda(eventos, equipo),
                "altura_recuperacion": altura_recuperacion(eventos, equipo),
                "formacion_inicial": formacion_inicial(alineacion, equipo),
            }
        )
        jugadores = _ids(eventos[eventos["team"] == equipo], "player", "player_id")
        nodos_equipo, aristas_equipo = red_de_pases(eventos, equipo)
        nodos.append(
            nodos_equipo.assign(
                seleccion_id=seleccion_id,
                jugador_id=nodos_equipo["jugador"].map(jugadores),
            )
        )
        aristas.append(
            aristas_equipo.assign(
                seleccion_id=seleccion_id,
                de_id=aristas_equipo["de"].map(jugadores),
                a_id=aristas_equipo["a"].map(jugadores),
            )
        )

    jugadores_xt = xt_por_jugador(eventos, rejilla_xt)
    jugadores_xt["jugador_id"] = jugadores_xt["jugador"].map(
        _ids(eventos, "player", "player_id")
    )
    jugadores_xt["seleccion_id"] = jugadores_xt["team"].map(selecciones)
    selecciones_xt = xt_por_equipo(eventos, rejilla_xt)
    selecciones_xt["seleccion_id"] = selecciones_xt["team"].map(selecciones)

    resultados = (
        dominio,
        pd.DataFrame(partido),
        pd.concat(nodos, ignore_index=True),
        pd.concat(aristas, ignore_index=True),
        jugadores_xt,
        selecciones_xt,
    )
    return tuple(
        datos[_columnas(tabla)] for datos, tabla in zip(resultados, TABLAS)
    )


def cargar_metricas(
    engine,
    partido_id,
    metrica_tramo,
    metrica_partido,
    red_pases_nodo,
    red_pases_arista,
    xt_jugador,
    xt_seleccion,
):
    """Sustituye en Gold las métricas de un partido, todo en una transacción.

    Las tablas deben existir (`crear_tablas`) y el partido estar ya en Gold. `engine`
    puede ser también una `Connection` con la transacción abierta (`transaccion`).
    """
    datos = (
        metrica_tramo,
        metrica_partido,
        red_pases_nodo,
        red_pases_arista,
        xt_jugador,
        xt_seleccion,
    )
    with transaccion(engine) as conexion:
        for tabla, filas in zip(TABLAS, datos):
            conexion.execute(tabla.delete().where(tabla.c.partido_id == partido_id))
            mapa = {columna: columna for columna in _columnas(tabla)}
            _insertar(conexion, tabla, _filas(filas, mapa, partido_id=partido_id))


TABLAS_360 = (
    tablas.rivales_superados_jugador,
    tablas.rivales_superados_seleccion,
    tablas.presion_recibir_jugador,
    tablas.linea_defensiva_tramo,
)


def calcular_metricas_360(eventos, fotos):
    """Métricas 360 de un partido: `(rivales_superados_jugador, rivales_superados_seleccion,
    presion_recibir_jugador, linea_defensiva_tramo)`, con las columnas de las tablas de
    Gold del mismo nombre salvo `partido_id`.

    `fotos` es `fotos_360_silver` o las filas de `gold.foto_360` del partido. Sin fotos
    (`None` o vacío) los cuatro DataFrames salen vacíos: «sin datos 360», no ceros.
    """
    columnas = [_columnas(tabla) for tabla in TABLAS_360]
    if fotos is None or len(fotos) == 0:
        return tuple(pd.DataFrame(columns=c) for c in columnas)

    selecciones = _ids(eventos, "team", "team_id")
    jugadores = _ids(eventos, "player", "player_id")

    por_jugador = presion.rivales_superados(eventos, fotos)
    por_seleccion = presion.rivales_superados_seleccion(eventos, fotos)
    recibir = presion.presion_al_recibir(eventos, fotos)
    linea = presion.altura_linea_defensiva(fotos, eventos)

    for datos in (por_jugador, recibir):
        datos["jugador_id"] = datos["jugador"].map(jugadores)
        datos["seleccion_id"] = datos["team"].map(selecciones)
    por_seleccion["seleccion_id"] = por_seleccion["team"].map(selecciones)
    linea["seleccion_id"] = linea["seleccion"].map(selecciones)

    resultados = (por_jugador, por_seleccion, recibir, linea)
    return tuple(
        datos[c].reset_index(drop=True) for datos, c in zip(resultados, columnas)
    )


def cargar_metricas_360(engine, partido_id, *resultados):
    """Sustituye en Gold las métricas 360 de un partido (las de `calcular_metricas_360`).

    Con DataFrames vacíos solo borra: el partido queda «sin datos 360». `engine` puede
    ser una `Connection` con la transacción abierta.
    """
    with transaccion(engine) as conexion:
        for tabla, filas in zip(TABLAS_360, resultados):
            conexion.execute(tabla.delete().where(tabla.c.partido_id == partido_id))
            mapa = {columna: columna for columna in _columnas(tabla)}
            _insertar(conexion, tabla, _filas(filas, mapa, partido_id=partido_id))


def fotos_gold(engine, partido_id):
    """Las fotos 360 de un partido en `gold.foto_360` (vacío si no tiene)."""
    foto = modelo.foto_360.c
    with transaccion(engine) as conexion:
        filas = conexion.execute(
            select(
                foto.evento_id, foto.orden, foto.companero, foto.actor,
                foto.portero, foto.x, foto.y,
            ).where(foto.partido_id == partido_id)
        ).fetchall()
    return pd.DataFrame(
        filas, columns=["evento_id", "orden", "companero", "actor", "portero", "x", "y"]
    )


def rasgos_del_torneo(engine, origen=modelo.ORIGEN_EURO):
    """Una fila por selección con las medias por partido de los `RASGOS`, desde Gold.

    Es de un solo torneo (`origen`, por defecto la Euro): cada torneo se agrupa por
    separado (ADR 0016). Devuelve `seleccion_id`, `seleccion` (nombre), `partidos` y
    los `RASGOS`. El `field_tilt` de un partido es la media de sus tramos; `pases`,
    los pases completados del partido (suma de los tramos). Ordenado por `seleccion_id`.
    """
    tramo, partido = tablas.metrica_tramo.c, tablas.metrica_partido.c
    # Solo los partidos del torneo: los subidos (ADR 0010) no entran en los estilos.
    de_la_euro = select(modelo.partido.c.id).where(modelo.partido.c.origen == origen)
    with modelo.preparar_engine(engine).connect() as conexion:
        nombres = conexion.execute(
            select(modelo.seleccion.c.id, modelo.seleccion.c.nombre)
        ).fetchall()
        por_partido = conexion.execute(
            select(
                partido.partido_id,
                partido.seleccion_id,
                partido.ppda,
                partido.altura_recuperacion,
            ).where(partido.partido_id.in_(de_la_euro))
        ).fetchall()
        tramos = conexion.execute(
            select(
                tramo.partido_id,
                tramo.seleccion_id,
                tramo.field_tilt,
                tramo.pases_completados,
            ).where(
                tramo.partido_id.in_(de_la_euro),
                # Solo los 90 minutos: la prórroga sumaría pases y haría parecer que
                # «circula mucho el balón» quien jugó 120.
                tramo.tramo.in_([t for periodo in (1, 2) for t, _ in TRAMOS[periodo]]),
            )
        ).fetchall()
    nombres = pd.DataFrame(nombres, columns=["seleccion_id", "seleccion"])
    por_partido = pd.DataFrame(
        por_partido,
        columns=["partido_id", "seleccion_id", "ppda", "altura_recuperacion"],
    ).astype({"ppda": float, "altura_recuperacion": float})
    tramos = pd.DataFrame(
        tramos,
        columns=["partido_id", "seleccion_id", "field_tilt", "pases_completados"],
    ).astype({"field_tilt": float, "pases_completados": float})

    clave = ["partido_id", "seleccion_id"]
    tramos = tramos.groupby(clave, as_index=False).agg(
        field_tilt=("field_tilt", "mean"), pases=("pases_completados", "sum")
    )
    datos = por_partido.merge(tramos, on=clave, how="inner")
    medias = datos.groupby("seleccion_id", as_index=False).agg(
        partidos=("partido_id", "nunique"),
        ppda=("ppda", "mean"),
        altura_recuperacion=("altura_recuperacion", "mean"),
        field_tilt=("field_tilt", "mean"),
        pases=("pases", "mean"),
    )
    return medias.merge(nombres, on="seleccion_id").sort_values(
        "seleccion_id", ignore_index=True
    )[["seleccion_id", "seleccion", "partidos", *RASGOS]]


def calcular_estilos(engine, k=ESTILOS_K, semilla=ESTILOS_SEMILLA, origen=modelo.ORIGEN_EURO):
    """Estilos de juego de las selecciones de un torneo (`origen`) con las métricas de Gold.

    Devuelve un DataFrame con las columnas de `estilo_seleccion`. Las selecciones sin
    todos los rasgos no se agrupan. Si hay menos de `k` selecciones agrupables,
    devuelve un DataFrame vacío (no hay torneo del que sacar estilos). Con los mismos
    datos en Gold el resultado es siempre el mismo.
    """
    rasgos = rasgos_del_torneo(engine, origen)
    completas = rasgos.dropna(subset=list(RASGOS)).reset_index(drop=True)
    columnas = [columna.name for columna in tablas.estilo_seleccion.columns]
    if len(completas) < k:
        return pd.DataFrame(columns=columnas)

    grupos = agrupar_estilos(completas, k=k, semilla=semilla)
    centroides = grupos.attrs["centroides"]
    resultado = completas.assign(grupo=grupos["grupo"].astype(int))
    resultado["etiqueta"] = [etiqueta_estilo(g, centroides) for g in resultado["grupo"]]
    return resultado[columnas]


def cargar_estilos(engine, k=ESTILOS_K, semilla=ESTILOS_SEMILLA):
    """Recalcula los estilos de juego y sustituye todo `estilo_seleccion`.

    Es de todo el torneo, no de un partido: se llama una vez, cuando todos los
    partidos y sus métricas ya están en Gold. Los estilos se calculan por torneo
    (cada uno con sus propias selecciones y centroides, ADR 0016) y se guardan juntos; la
    selección que juega varios se queda con el del primero de `TORNEOS`.
    Borrar e insertar va en una sola transacción, así que repetirlo con los mismos
    datos deja la misma tabla. Devuelve el número de selecciones guardadas.
    """
    por_torneo = [calcular_estilos(engine, k, semilla, t.origen) for t in TORNEOS]
    por_torneo = [estilos for estilos in por_torneo if len(estilos)]
    if por_torneo:
        # Una selección de varios torneos (Francia: Euro y Mundial) se queda con el estilo
        # del primero en `TORNEOS`: `estilo_seleccion` tiene una fila por selección.
        estilos = pd.concat(por_torneo, ignore_index=True).drop_duplicates(
            "seleccion_id", keep="first"
        )
    else:
        estilos = calcular_estilos(engine, k, semilla)  # vacío, con las columnas
    tabla = tablas.estilo_seleccion
    mapa = {columna.name: columna.name for columna in tabla.columns}
    with modelo.preparar_engine(engine).begin() as conexion:
        conexion.execute(tabla.delete())
        _insertar(conexion, tabla, _filas(estilos, mapa))
    return len(estilos)


def rejilla_gold(engine):
    """La rejilla de xT de `gold.xt_rejilla` como array (COLUMNAS, FILAS), o `None`."""
    tabla = tablas.xt_rejilla
    with modelo.preparar_engine(engine).connect() as conexion:
        filas = conexion.execute(select(tabla.c.columna, tabla.c.fila, tabla.c.xt)).all()
    if len(filas) != COLUMNAS * FILAS:
        return None
    rejilla = np.zeros((COLUMNAS, FILAS))
    for columna, fila, valor in filas:
        rejilla[columna, fila] = valor
    return rejilla


def cargar_rejilla(engine, rejilla, origen):
    """Sustituye `gold.xt_rejilla` por `rejilla` (COLUMNAS, FILAS)."""
    filas = [
        {"columna": c, "fila": f, "xt": float(rejilla[c, f]), "origen": origen}
        for c in range(COLUMNAS)
        for f in range(FILAS)
    ]
    with modelo.preparar_engine(engine).begin() as conexion:
        conexion.execute(tablas.xt_rejilla.delete())
        conexion.execute(tablas.xt_rejilla.insert(), filas)
