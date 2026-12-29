"""Consultas y herramientas con torneo (T3002, ADR 0016): Euro y Copa América en SQLite.

Gold lleva la final de la Euro (España–Inglaterra) y la de la Copa América 2024
(Argentina 1-0 Colombia), de `tests/fixtures/`. Sin red ni base real.
"""

import shutil
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from pizarra.consultas import Consultas
from pizarra.gold import modelo
from pizarra.herramientas import ejecutar, validar
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.metricas.calcular import cargar_estilos
from pizarra.torneos import COPA_AMERICA_2024

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043
FINAL_COPA = 3943077
COPA = modelo.ORIGEN_COPA_AMERICA


@pytest.fixture(scope="module")
def consultas(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
        ("partidos", "223_282", "partidos_223_282.json"),
        ("eventos", FINAL_COPA, f"eventos_{FINAL_COPA}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    pipeline.transformar_partido(base, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_silver(engine, base, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_metricas_silver(engine, base, FINAL_COPA)
    cargar_estilos(engine, k=2)
    yield Consultas(engine)
    engine.dispose()


def test_listar_partidos_separa_los_torneos(consultas):
    euro = consultas.listar_partidos()
    copa = consultas.listar_partidos(origen=COPA)

    assert [p["id"] for p in euro["datos"]] == [FINAL]
    assert [p["id"] for p in copa["datos"]] == [FINAL_COPA]
    assert copa["datos"][0]["origen"] == COPA
    assert "origen" not in euro["fuente"]["filtros"]  # la respuesta de siempre
    assert copa["fuente"]["filtros"]["origen"] == COPA
    assert len(consultas.listar_partidos(origen="todos")["datos"]) == 2


def test_un_torneo_desconocido_es_un_error(consultas):
    with pytest.raises(ValueError, match="mundial2018"):
        consultas.listar_partidos(origen="mundial2018")


def test_goleadores_de_la_copa_america(consultas):
    copa = consultas.goleadores_torneo(origen=COPA)["datos"]
    euro = consultas.goleadores_torneo()["datos"]

    assert [g["seleccion"] for g in copa] == ["Argentina"]  # 1-0
    assert sum(g["goles"] for g in copa) == 1
    assert not {g["jugador_id"] for g in copa} & {g["jugador_id"] for g in euro}
    assert {g["seleccion"] for g in euro} <= {"Spain", "England"}
    assert sum(g["goles"] for g in euro) == 3  # 2-1 y el gol de la final


def test_ranking_de_la_copa_america(consultas):
    copa = consultas.ranking_torneo(origen=COPA)
    euro = consultas.ranking_torneo()

    assert {f["seleccion"] for f in copa["datos"]} == {"Argentina", "Colombia"}
    assert {f["seleccion"] for f in euro["datos"]} == {"Spain", "England"}
    primero = copa["datos"][0]
    assert (primero["seleccion"], primero["goles"], primero["partidos"]) == ("Argentina", 1, 1)
    assert copa["datos"][1]["goles"] == 0
    assert copa["fuente"]["filtros"]["origen"] == COPA
    assert "origen" not in euro["fuente"]["filtros"]


def test_ranking_de_una_seleccion_de_otro_torneo_no_sale(consultas):
    assert consultas.ranking_torneo("Argentina")["datos"] == []
    [fila] = consultas.ranking_torneo("Argentina", origen=COPA)["datos"]
    assert fila["seleccion"] == "Argentina"


def test_estilo_de_juego_por_torneo(consultas):
    copa = consultas.estilo_juego("Argentina", origen=COPA)
    assert copa["datos"]["seleccion"] == "Argentina"
    # Solo cuentan las selecciones del torneo: ni los grupos ni las medias se mezclan.
    assert set(copa["datos"]["similares"]) <= {"Colombia"}
    assert consultas.estilo_juego("Argentina")["datos"] == {}
    assert consultas.estilo_juego("Spain", origen=COPA)["datos"] == {}
    assert consultas.estilo_juego("Spain")["datos"]["seleccion"] == "Spain"
    assert copa["datos"]["rango_torneo"]["ppda"]["max"] >= copa["datos"]["ppda"]


def test_las_herramientas_aceptan_torneo(consultas):
    argumentos = validar("listar_partidos", {"torneo": "Copa_America2024"})
    assert argumentos == {"torneo": COPA}
    partidos = ejecutar(consultas, "listar_partidos", argumentos)
    assert [p["id"] for p in partidos["datos"]] == [FINAL_COPA]

    ranking = ejecutar(consultas, "ranking_torneo", validar("ranking_torneo", {"torneo": COPA}))
    assert {f["seleccion"] for f in ranking["datos"]} == {"Argentina", "Colombia"}

    estilo = ejecutar(
        consultas, "estilo_juego", validar("estilo_juego", {"seleccion": "Colombia", "torneo": COPA})
    )
    assert estilo["datos"]["seleccion"] == "Colombia"

    # Sin `torneo`, la Euro: la llamada de siempre no cambia.
    sin = ejecutar(consultas, "ranking_torneo", validar("ranking_torneo", {}))
    assert {f["seleccion"] for f in sin["datos"]} == {"Spain", "England"}


def test_un_torneo_que_no_existe_no_pasa_la_validacion():
    with pytest.raises(ValueError, match="torneo"):
        validar("ranking_torneo", {"torneo": "mundial2018"})
