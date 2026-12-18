"""Onces y formaciones con el fixture de la final de la Euro 2024 (sin red)."""

import json
from pathlib import Path

import pytest

from pizarra.ingesta.silver import alineacion_silver, cambio_tactico_silver
from pizarra.metricas.formaciones import cambios_de_sistema, formacion_inicial

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"


@pytest.fixture(scope="module")
def crudo():
    return json.loads(RUTA.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def alineacion(crudo):
    return alineacion_silver(crudo)


@pytest.fixture(scope="module")
def cambio_tactico(crudo):
    return cambio_tactico_silver(crudo)


@pytest.mark.parametrize("equipo", ["Spain", "England"])
def test_formacion_inicial_y_once_titulares(alineacion, equipo):
    assert formacion_inicial(alineacion, equipo) == "4-2-3-1"
    titulares = alineacion[alineacion["seleccion"] == equipo]
    assert titulares["jugador_id"].nunique() == 11


def test_formacion_inicial_de_un_equipo_que_no_juega(alineacion):
    with pytest.raises(ValueError):
        formacion_inicial(alineacion, "France")


@pytest.mark.parametrize(
    "equipo, esperados",
    [
        ("Spain", [(89, "4-2-3-1")]),
        ("England", [(69, "4-2-3-1"), (89, "4-1-2-1-2")]),
    ],
)
def test_cambios_de_sistema(cambio_tactico, equipo, esperados):
    cambios = cambios_de_sistema(cambio_tactico, equipo)
    assert list(cambios.columns) == ["minuto", "formacion"]
    assert list(cambios.itertuples(index=False, name=None)) == esperados


def test_cambios_en_orden_de_juego(cambio_tactico):
    desordenado = cambio_tactico.iloc[::-1]
    assert cambios_de_sistema(desordenado, "England")["minuto"].tolist() == [69, 89]


def test_sin_cambios_devuelve_vacio_con_columnas():
    cambios = cambios_de_sistema(cambio_tactico_silver([]), "Spain")
    assert cambios.empty
    assert list(cambios.columns) == ["minuto", "formacion"]
