"""Métricas de la final de la Euro 2024 guardadas en Gold (SQLite, sin red)."""

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, event, func, select

from pizarra.gold import metricas, modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.metricas.calcular import (
    TABLAS,
    calcular_metricas_partido,
    cargar_metricas,
)
from pizarra.metricas.red_pases import red_de_pases

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """Carpeta de datos con la final ya en Bronze y transformada a Silver."""
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    pipeline.transformar_partido(base, FINAL)
    return base


@pytest.fixture(scope="module")
def silver(base):
    """`(eventos, alineacion, cambio_tactico)` de la final."""
    return tuple(
        pd.read_pickle(base / "silver" / tipo / f"{FINAL}.pkl")
        for tipo in ("eventos", "alineacion", "cambio_tactico")
    )


@pytest.fixture(scope="module")
def calculadas(silver):
    return calcular_metricas_partido(*silver)


@pytest.fixture
def engine(base):
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def activar_claves_ajenas(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    modelo.crear_tablas(engine)
    pipeline.cargar_silver(engine, base, FINAL)
    yield engine
    engine.dispose()


def consultar(engine, consulta):
    with modelo.preparar_engine(engine).connect() as conexion:
        return conexion.execute(consulta).fetchall()


def conteos(engine):
    return [
        consultar(engine, select(func.count()).select_from(tabla))[0][0]
        for tabla in TABLAS
    ]


def por_seleccion(engine):
    """Filas de `metrica_partido` indexadas por el nombre de la selección."""
    consulta = select(modelo.seleccion.c.nombre, *metricas.metrica_partido.c).join_from(
        metricas.metrica_partido, modelo.seleccion
    )
    return {fila.nombre: fila for fila in consultar(engine, consulta)}


def test_metricas_de_la_final(engine, calculadas):
    cargar_metricas(engine, FINAL, *calculadas)

    tramos = consultar(engine, select(metricas.metrica_tramo))
    assert len(tramos) == 12
    assert len({fila.tramo for fila in tramos}) == 6
    assert sum(fila.tiros for fila in tramos) == 25

    partido = por_seleccion(engine)
    assert set(partido) == {"Spain", "England"}
    assert partido["Spain"].ppda < partido["England"].ppda
    assert partido["Spain"].formacion_inicial == "4-2-3-1"
    assert all(0 < fila.altura_recuperacion < 120 for fila in partido.values())


def test_la_red_de_pases_usa_los_ids_de_los_jugadores(engine, silver, calculadas):
    cargar_metricas(engine, FINAL, *calculadas)
    nombres = {
        fila.id: fila.nombre for fila in consultar(engine, select(modelo.jugador))
    }
    ids = {fila.nombre: fila.id for fila in consultar(engine, select(modelo.seleccion))}

    for equipo in ("Spain", "England"):
        nodos, aristas = red_de_pases(silver[0], equipo)
        tabla = metricas.red_pases_nodo
        guardados = consultar(
            engine, select(tabla).where(tabla.c.seleccion_id == ids[equipo])
        )
        assert {(nombres[f.jugador_id], f.pases) for f in guardados} == set(
            zip(nodos["jugador"], nodos["pases"])
        )
        tabla = metricas.red_pases_arista
        guardadas = consultar(
            engine, select(tabla).where(tabla.c.seleccion_id == ids[equipo])
        )
        assert {(nombres[f.de_id], nombres[f.a_id], f.pases) for f in guardadas} == set(
            zip(aristas["de"], aristas["a"], aristas["pases"])
        )


def test_cargar_dos_veces_no_duplica(engine, calculadas):
    cargar_metricas(engine, FINAL, *calculadas)
    primera = conteos(engine)

    cargar_metricas(engine, FINAL, *calculadas)

    assert conteos(engine) == primera
    assert primera == [len(datos) for datos in calculadas]
    assert all(primera)


def test_recargar_el_partido_borra_sus_metricas(base, engine):
    # Es lo que pasa al relanzar el DAG: `gold` borra el partido antes de `metricas`.
    pipeline.cargar_metricas_silver(engine, base, FINAL)

    pipeline.cargar_silver(engine, base, FINAL)

    assert conteos(engine) == [0, 0, 0, 0]
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    assert conteos(engine)[0] == 12


def test_metricas_sin_dato_se_guardan_como_nulo(engine, calculadas):
    tramo, partido, nodos, aristas = calculadas

    cargar_metricas(
        engine,
        FINAL,
        tramo.assign(field_tilt=float("nan")),
        partido.assign(ppda=float("nan")),
        nodos,
        aristas,
    )

    assert all(fila.ppda is None for fila in por_seleccion(engine).values())
    tramos = consultar(engine, select(metricas.metrica_tramo))
    assert all(fila.field_tilt is None for fila in tramos)
