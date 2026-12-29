"""Lista de torneos y pipeline parametrizado (ADR 0016), sin red.

Con la final real de la Copa América 2024 (Argentina 1-0 Colombia), guardada por
`scripts/generar_fixtures.py --torneo copa_america2024`.
"""

import json

import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select

from pizarra.gold import modelo
from pizarra.ingesta import bronze, pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.torneos import COPA_AMERICA_2024, EURO_2024, MUNDIAL_2022, TORNEOS, torneo

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043
FINAL_COPA = 3943077  # Argentina 1-0 Colombia


def test_los_torneos():
    assert [t.origen for t in TORNEOS] == ["euro2024", "copa_america2024", "mundial2022"]
    assert (MUNDIAL_2022.competicion_id, MUNDIAL_2022.temporada_id, MUNDIAL_2022.partidos_esperados) == (43, 106, 16)
    assert "Group Stage" not in MUNDIAL_2022.fases
    assert (EURO_2024.competicion_id, EURO_2024.temporada_id, EURO_2024.partidos_esperados) == (
        55,
        282,
        51,
    )
    assert (
        COPA_AMERICA_2024.competicion_id,
        COPA_AMERICA_2024.temporada_id,
        COPA_AMERICA_2024.partidos_esperados,
    ) == (223, 282, 32)
    assert modelo.ORIGEN_COPA_AMERICA == "copa_america2024"
    assert "3rd Place Final" in COPA_AMERICA_2024.fases


def test_torneo_por_origen():
    assert torneo("copa_america2024") is COPA_AMERICA_2024
    with pytest.raises(ValueError, match="desconocido"):
        torneo("mundial2018")


def test_descargar_partidos_acepta_un_torneo(tmp_path, monkeypatch):
    llamadas = []

    def partidos(competition_id, season_id, fmt):
        llamadas.append((competition_id, season_id))
        return {"a": {"match_id": 2}, "b": {"match_id": 1}}

    monkeypatch.setattr(bronze.sb, "matches", partidos)

    assert bronze.descargar_partidos(tmp_path, COPA_AMERICA_2024) == [1, 2]
    assert llamadas == [(223, 282)]
    assert ruta_bronze(tmp_path, "partidos", "223_282").exists()


def test_descargar_partidos_de_un_torneo_solo_trae_sus_fases(tmp_path, monkeypatch):
    def partidos(competition_id, season_id, fmt):
        return {
            "a": {"match_id": 3, "competition_stage": {"name": "Group Stage"}},
            "b": {"match_id": 2, "competition_stage": {"name": "Final"}},
            "c": {"match_id": 1, "competition_stage": {"name": "Round of 16"}},
        }

    monkeypatch.setattr(bronze.sb, "matches", partidos)
    assert bronze.descargar_partidos(tmp_path, MUNDIAL_2022) == [1, 2]
    # Con el id de la competición, sin torneo, no se filtra.
    assert bronze.descargar_partidos(tmp_path, 43, 106) == [1, 2, 3]


@pytest.fixture
def base_copa(tmp_path):
    """Bronze con la final de la Copa América y la de la Euro."""
    for tipo, identificador, fixture in (
        ("partidos", "223_282", "partidos_223_282.json"),
        ("eventos", FINAL_COPA, f"eventos_{FINAL_COPA}.json"),
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(tmp_path, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    return tmp_path


def origen_en_gold(engine):
    with modelo.preparar_engine(engine).begin() as conexion:
        return conexion.execute(select(modelo.partido.c.origen)).scalar_one()


def test_la_fixture_de_la_copa_tiene_sus_32_partidos():
    partidos = json.loads((FIXTURES / "partidos_223_282.json").read_text(encoding="utf-8"))
    assert len(partidos) == COPA_AMERICA_2024.partidos_esperados
    [final] = [p for p in partidos if p["match_id"] == FINAL_COPA]
    assert final["competition_stage"]["name"] == "Final"
    assert {final["home_team"]["home_team_name"], final["away_team"]["away_team_name"]} == {
        "Argentina",
        "Colombia",
    }


def test_el_origen_del_torneo_llega_a_gold(base_copa):
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)

    pipeline.transformar_partido(base_copa, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_silver(engine, base_copa, FINAL_COPA, COPA_AMERICA_2024)

    assert origen_en_gold(engine) == "copa_america2024"
    with modelo.preparar_engine(engine).begin() as conexion:
        assert conexion.execute(
            select(modelo.partido.c.goles_local, modelo.partido.c.goles_visitante)
        ).one() in ((1, 0), (0, 1))
    engine.dispose()


def test_por_defecto_es_la_euro(base_copa):
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)

    pipeline.transformar_partido(base_copa, FINAL)
    pipeline.cargar_silver(engine, base_copa, FINAL)

    assert origen_en_gold(engine) == "euro2024"
    engine.dispose()


def test_la_calidad_cuenta_cada_torneo_por_separado(base_copa):
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base_copa, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_silver(engine, base_copa, FINAL_COPA, COPA_AMERICA_2024)

    with pytest.raises(ValueError) as error:
        pipeline.comprobar_calidad(engine)

    mensaje = str(error.value)
    assert "hay 0 partidos y deben ser 51 (Euro 2024)" in mensaje
    assert "hay 1 partidos y deben ser 32 (Copa América 2024)" in mensaje
    # Con un solo torneo en la lista, el partido de la Copa cuenta como esperado.
    una_copa = replace(COPA_AMERICA_2024, partidos_esperados=1)
    pipeline.comprobar_calidad(engine, torneos=(una_copa,))
    engine.dispose()
