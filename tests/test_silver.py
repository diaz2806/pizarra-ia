"""Capa Silver con el fixture de la final de la Euro 2024 (sin red)."""

import copy
import json
from pathlib import Path

import pytest
from pandera.errors import SchemaError

from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
)

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"


@pytest.fixture(scope="module")
def crudo():
    return json.loads(RUTA.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def eventos(crudo):
    return eventos_silver(crudo)


def primero(crudo, tipo):
    """Copia del primer evento de un tipo, para alterarla sin tocar el fixture."""
    return copy.deepcopy(next(e for e in crudo if e["type"]["name"] == tipo))


def test_conteos(eventos):
    assert len(eventos) == 3304
    assert (eventos["tipo"] == "Shot").sum() == 25
    assert (eventos["tipo"] == "Pass").sum() == 915


def test_coordenadas_aplanadas(crudo, eventos):
    assert not {"location", "pass_end_location", "carry_end_location"} & set(eventos)
    assert "shot_end_location" not in eventos
    por_id = eventos.set_index("id")
    for tipo, detalle in [("Pass", "pass"), ("Carry", "carry"), ("Shot", "shot")]:
        original = primero(crudo, tipo)
        fila = por_id.loc[original["id"]]
        assert [fila["x"], fila["y"]] == original["location"]
        fin = original[detalle]["end_location"]
        assert [fila["fin_x"], fila["fin_y"], fila["fin_z"]][: len(fin)] == fin


def test_tipo_sin_asterisco(eventos):
    recepciones = eventos[eventos["tipo"] == "Ball Receipt"]
    assert len(recepciones) > 0
    assert (recepciones["type"] == "Ball Receipt*").all()
    assert not eventos["tipo"].str.contains("*", regex=False).any()


def test_el_minuto_no_se_reinicia(eventos):
    assert eventos.loc[eventos["period"] == 2, "minute"].min() == 45


def test_admite_el_diccionario_de_statsbombpy(crudo):
    por_id = {evento["id"]: evento for evento in crudo}
    assert len(eventos_silver(por_id)) == 3304
    assert len(alineacion_silver(por_id)) == 22


def test_alineacion(crudo, eventos):
    assert eventos.loc[eventos["tipo"] == "Starting XI", "team"].value_counts().to_dict() == {
        "Spain": 1,
        "England": 1,
    }
    alineacion = alineacion_silver(crudo)
    assert alineacion.groupby("seleccion").size().to_dict() == {
        "Spain": 11,
        "England": 11,
    }
    assert (alineacion["formacion"] == 4231).all()
    assert alineacion["posicion"].notna().all()


def test_cambio_tactico(crudo, eventos):
    cambios = cambio_tactico_silver(crudo)
    esperados = set(eventos.loc[eventos["tipo"] == "Tactical Shift", "id"])
    assert esperados
    assert set(cambios["evento_id"]) == esperados


def test_sin_cambios_tacticos_devuelve_vacio_con_columnas(crudo):
    vacio = cambio_tactico_silver([primero(crudo, "Pass")])
    assert vacio.empty
    assert "formacion" in vacio


@pytest.mark.parametrize(
    "posicion, esperada",
    [
        ([120.1, 40.0], (120.0, 40.0)),
        ([-0.1, 40.0], (0.0, 40.0)),
        ([60.0, 80.2], (60.0, 80.0)),
        ([60.0, -0.2], (60.0, 0.0)),
    ],
)
def test_lleva_al_borde_lo_que_se_sale_una_decima(crudo, posicion, esperada):
    pase = primero(crudo, "Pass")
    pase["location"] = posicion
    fila = eventos_silver([primero(crudo, "Shot"), pase]).iloc[1]
    assert (fila["x"], fila["y"]) == esperada


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("location", [120.5, 40.0]),
        ("location", [-1.0, 40.0]),
        ("location", [60.0, 80.5]),
        ("location", None),
        ("minute", -1),
    ],
)
def test_rechaza_eventos_invalidos(crudo, campo, valor):
    pase = primero(crudo, "Pass")
    pase[campo] = valor
    # Acompañado de un evento válido para que las columnas conserven su tipo.
    with pytest.raises(SchemaError):
        eventos_silver([primero(crudo, "Shot"), pase])
