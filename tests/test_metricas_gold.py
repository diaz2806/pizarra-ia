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
    cargar_estilos,
    cargar_metricas,
    rasgos_del_torneo,
)
from pizarra.metricas.red_pases import red_de_pases
from pizarra.metricas.xt import xt_por_equipo, xt_por_jugador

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

    assert conteos(engine) == [0] * len(TABLAS)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    assert conteos(engine)[0] == 12


def test_xt_de_la_final_coincide_con_la_metrica(engine, silver, calculadas):
    cargar_metricas(engine, FINAL, *calculadas)
    nombres = {
        fila.id: fila.nombre for fila in consultar(engine, select(modelo.jugador))
    }
    selecciones = {
        fila.id: fila.nombre for fila in consultar(engine, select(modelo.seleccion))
    }

    jugadores = consultar(engine, select(metricas.xt_jugador))
    esperado = xt_por_jugador(silver[0])
    assert {(nombres[f.jugador_id], selecciones[f.seleccion_id]) for f in jugadores} == set(
        zip(esperado["jugador"], esperado["team"])
    )
    assert {nombres[f.jugador_id]: f.xt for f in jugadores} == pytest.approx(
        dict(zip(esperado["jugador"], esperado["xt"]))
    )
    assert all(f.xt >= 0 and f.acciones > 0 for f in jugadores)

    equipos = consultar(engine, select(metricas.xt_seleccion))
    esperado = xt_por_equipo(silver[0])
    assert {selecciones[f.seleccion_id]: f.xt for f in equipos} == pytest.approx(
        dict(zip(esperado["team"], esperado["xt"]))
    )
    # El xT de una selección es la suma del de sus jugadores.
    for fila in equipos:
        suma = sum(f.xt for f in jugadores if f.seleccion_id == fila.seleccion_id)
        assert suma == pytest.approx(fila.xt)


def estilos_guardados(engine):
    tabla = metricas.estilo_seleccion
    return sorted(tuple(fila) for fila in consultar(engine, select(tabla)))


def test_estilos_se_guardan_y_repetir_no_duplica(engine, calculadas):
    pytest.importorskip("sklearn")
    cargar_metricas(engine, FINAL, *calculadas)

    assert cargar_estilos(engine, k=2) == 2
    primera = estilos_guardados(engine)
    assert cargar_estilos(engine, k=2) == 2

    assert estilos_guardados(engine) == primera
    assert len(primera) == 2
    fila = consultar(engine, select(metricas.estilo_seleccion))[0]
    assert fila.partidos == 1
    assert fila.etiqueta.startswith(f"Grupo {fila.grupo}")
    ppda = {
        f.seleccion_id: f.ppda for f in consultar(engine, select(metricas.metrica_partido))
    }
    assert {f[0]: f[4] for f in primera} == pytest.approx(ppda)


def test_estilos_sin_selecciones_suficientes_deja_la_tabla_vacia(engine, calculadas):
    pytest.importorskip("sklearn")
    cargar_metricas(engine, FINAL, *calculadas)
    cargar_estilos(engine, k=2)
    assert len(estilos_guardados(engine)) == 2

    # Solo hay dos selecciones y k=3 por defecto: no hay estilos que guardar,
    # y lo anterior no se queda obsoleto.
    assert cargar_estilos(engine) == 0
    assert estilos_guardados(engine) == []


def test_estilos_del_dag_con_dos_selecciones_no_guardan_nada(base, engine):
    # No necesita scikit-learn: con menos selecciones que grupos no se agrupa.
    pipeline.cargar_metricas_silver(engine, base, FINAL)

    assert pipeline.cargar_estilos_gold(engine) == 0
    assert estilos_guardados(engine) == []


def test_rasgos_del_torneo_salen_de_gold(engine, calculadas):
    cargar_metricas(engine, FINAL, *calculadas)
    tramos, partido = calculadas[0], calculadas[1]

    rasgos = rasgos_del_torneo(engine)

    assert len(rasgos) == 2
    assert (rasgos["partidos"] == 1).all()
    for _, fila in rasgos.iterrows():
        propios = tramos[tramos["seleccion_id"] == fila["seleccion_id"]]
        assert fila["pases"] == propios["pases_completados"].sum()
        assert fila["field_tilt"] == pytest.approx(propios["field_tilt"].mean())
        ppda = partido[partido["seleccion_id"] == fila["seleccion_id"]]["ppda"].iloc[0]
        assert fila["ppda"] == pytest.approx(ppda)


def test_metricas_sin_dato_se_guardan_como_nulo(engine, calculadas):
    tramo, partido, nodos, aristas, xt_jugadores, xt_selecciones = calculadas

    cargar_metricas(
        engine,
        FINAL,
        tramo.assign(field_tilt=float("nan")),
        partido.assign(ppda=float("nan")),
        nodos,
        aristas,
        xt_jugadores,
        xt_selecciones,
    )

    assert all(fila.ppda is None for fila in por_seleccion(engine).values())
    tramos = consultar(engine, select(metricas.metrica_tramo))
    assert all(fila.field_tilt is None for fila in tramos)


def test_una_seleccion_de_varios_torneos_se_queda_con_el_estilo_del_primero(engine, calculadas, monkeypatch):
    # Francia jugó la Euro y el Mundial: `estilo_seleccion` tiene una fila por selección.
    from pizarra.metricas import calcular

    cargar_metricas(engine, FINAL, *calculadas)
    a, b = sorted(f.id for f in consultar(engine, select(modelo.seleccion.c.id)))[:2]
    with modelo.preparar_engine(engine).begin() as conexion:
        conexion.execute(modelo.seleccion.insert(), [{"id": 999, "nombre": "Morocco"}])

    def estilo(seleccion_id, etiqueta):
        return {
            "seleccion_id": seleccion_id, "grupo": 0, "etiqueta": etiqueta, "partidos": 1,
            "ppda": 9.0, "altura_recuperacion": 50.0, "field_tilt": 50.0, "pases": 400.0,
        }

    por_torneo = {
        "euro2024": pd.DataFrame([estilo(a, "de la Euro"), estilo(b, "de la Euro")]),
        "copa_america2024": pd.DataFrame(),
        "mundial2022": pd.DataFrame([estilo(b, "del Mundial"), estilo(999, "del Mundial")]),
    }
    monkeypatch.setattr(calcular, "calcular_estilos", lambda engine, k, semilla, origen=None: por_torneo[origen])
    assert calcular.cargar_estilos(engine) == 3
    guardados = {f.seleccion_id: f.etiqueta for f in consultar(engine, select(metricas.estilo_seleccion))}
    assert guardados == {a: "de la Euro", b: "de la Euro", 999: "del Mundial"}
