"""Calcula las métricas de un partido y las guarda en Gold.

Las cifras las calculan los demás módulos de `pizarra.metricas`; aquí solo se
reúnen, se cambian los nombres de selección y jugador por sus ids y se cargan.

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.
"""

import pandas as pd

from pizarra.gold import metricas as tablas
from pizarra.gold import modelo
from pizarra.ingesta.gold import _filas, _insertar
from pizarra.metricas.dominio import dominio_por_tramos
from pizarra.metricas.formaciones import formacion_inicial
from pizarra.metricas.presion import altura_recuperacion, ppda
from pizarra.metricas.red_pases import red_de_pases

# En el orden en que se devuelven y se cargan.
TABLAS = (
    tablas.metrica_tramo,
    tablas.metrica_partido,
    tablas.red_pases_nodo,
    tablas.red_pases_arista,
)


def _columnas(tabla):
    """Columnas de la tabla que salen del DataFrame (`partido_id` va aparte)."""
    return [columna.name for columna in tabla.columns if columna.name != "partido_id"]


def _ids(eventos, nombre, id_):
    """Diccionario nombre -> id a partir de dos columnas de los eventos."""
    pares = eventos[[nombre, id_]].dropna().drop_duplicates()
    return dict(zip(pares[nombre], pares[id_]))


def calcular_metricas_partido(eventos, alineacion, cambio_tactico):
    """Métricas de un partido a partir de los DataFrames de Silver.

    Devuelve `(metrica_tramo, metrica_partido, red_pases_nodo, red_pases_arista)`,
    con las columnas de las tablas de Gold del mismo nombre salvo `partido_id`.

    `cambio_tactico` no se usa todavía: ninguna de las cuatro tablas guarda los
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

    resultados = (
        dominio,
        pd.DataFrame(partido),
        pd.concat(nodos, ignore_index=True),
        pd.concat(aristas, ignore_index=True),
    )
    return tuple(
        datos[_columnas(tabla)] for datos, tabla in zip(resultados, TABLAS)
    )


def cargar_metricas(
    engine, partido_id, metrica_tramo, metrica_partido, red_pases_nodo, red_pases_arista
):
    """Sustituye en Gold las métricas de un partido, todo en una transacción.

    Las tablas deben existir (`crear_tablas`) y el partido estar ya en Gold.
    """
    datos = (metrica_tramo, metrica_partido, red_pases_nodo, red_pases_arista)
    with modelo.preparar_engine(engine).begin() as conexion:
        for tabla, filas in zip(TABLAS, datos):
            conexion.execute(tabla.delete().where(tabla.c.partido_id == partido_id))
            mapa = {columna: columna for columna in _columnas(tabla)}
            _insertar(conexion, tabla, _filas(filas, mapa, partido_id=partido_id))
