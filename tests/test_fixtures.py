"""Comprueba los fixtures de la final de la Euro 2024 (sin red)."""

import json
from collections import Counter
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


def leer(nombre):
    """Devuelve el contenido de un fixture: la lista original de StatsBomb."""
    ruta = FIXTURES / nombre
    assert ruta.is_file(), f"Falta {nombre}: ejecuta python scripts/generar_fixtures.py"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert isinstance(datos, list), f"{nombre} no es el JSON original de StatsBomb"
    return datos


@pytest.fixture(scope="module")
def eventos():
    return leer(f"eventos_{FINAL}.json")


def test_numero_de_eventos(eventos):
    assert len(eventos) == 3304


def test_eventos_sin_campos_anadidos(eventos):
    assert not any("match_id" in evento for evento in eventos)


def test_pases_y_tiros(eventos):
    tipos = Counter(evento["type"]["name"] for evento in eventos)
    assert tipos["Pass"] == 915
    assert tipos["Shot"] == 25


def test_tiros_por_seleccion(eventos):
    tiros = Counter(
        evento["team"]["name"] for evento in eventos if evento["type"]["name"] == "Shot"
    )
    assert tiros == {"Spain": 16, "England": 9}


def test_alineaciones():
    alineaciones = leer(f"alineaciones_{FINAL}.json")
    assert {equipo["team_name"] for equipo in alineaciones} == {"Spain", "England"}
    assert all(len(equipo["lineup"]) >= 11 for equipo in alineaciones)


def test_partidos():
    partidos = leer("partidos_55_282.json")
    assert len(partidos) == 51
    final = next(partido for partido in partidos if partido["match_id"] == FINAL)
    assert final["home_team"]["home_team_name"] == "Spain"
    assert final["away_team"]["away_team_name"] == "England"
    assert (final["home_score"], final["away_score"]) == (2, 1)
