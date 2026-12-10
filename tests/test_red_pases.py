"""Red de pases con la final de la Euro 2024 y casos mínimos."""

import json
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.red_pases import red_de_pases

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"
SELECCIONES = ("Spain", "England")


@pytest.fixture(scope="module")
def eventos():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


def pase(player="Ana", receptor="Bea", x=60.0, y=40.0, outcome=None, **otros):
    return {
        "period": 1,
        "team": "A",
        "tipo": "Pass",
        "player": player,
        "pass_recipient": receptor,
        "pass_outcome": outcome,
        "x": x,
        "y": y,
        **otros,
    }


def partido(*filas):
    """DataFrame con `index` en el orden en que se dan las filas."""
    return pd.DataFrame([{"index": i, **fila} for i, fila in enumerate(filas, 1)])


@pytest.mark.parametrize("equipo", SELECCIONES)
def test_en_la_final_los_nodos_y_las_aristas_cuadran(eventos, equipo):
    nodos, aristas = red_de_pases(eventos, equipo)

    assert list(nodos.columns) == ["jugador", "x", "y", "pases"]
    assert list(aristas.columns) == ["de", "a", "pases"]
    assert 10 <= len(nodos) <= 11
    assert nodos["jugador"].is_unique
    assert nodos["x"].between(0, 120).all()
    assert nodos["y"].between(0, 80).all()
    assert not aristas.empty
    assert set(aristas["de"]) | set(aristas["a"]) <= set(nodos["jugador"])


def test_posicion_media_y_conteos():
    nodos, aristas = red_de_pases(
        partido(
            pase("Ana", "Bea", x=10.0, y=20.0),
            pase("Ana", "Bea", x=30.0, y=40.0),
            pase("Bea", "Ana", x=50.0, y=60.0),
            pase("Ana", "Bea", x=90.0, y=70.0, outcome="Incomplete"),
            pase("Cris", "Ana", team="B"),
        ),
        "A",
    )

    assert nodos.to_dict("records") == [
        {"jugador": "Ana", "x": 20.0, "y": 30.0, "pases": 2},
        {"jugador": "Bea", "x": 50.0, "y": 60.0, "pases": 1},
    ]
    assert aristas.to_dict("records") == [
        {"de": "Ana", "a": "Bea", "pases": 2},
        {"de": "Bea", "a": "Ana", "pases": 1},
    ]


def test_se_corta_en_la_primera_sustitucion_propia():
    eventos = partido(
        pase("Ana", "Bea"),
        pase("Cris", "Dani", team="B", tipo="Substitution"),  # del rival: no corta
        pase("Bea", "Ana"),
        pase("Bea", None, tipo="Substitution"),
        pase("Ana", "Eva"),
        pase("Eva", "Ana"),
        pase("Ana", None, tipo="Substitution"),
    )
    # El orden lo marca `index`, no el de las filas.
    nodos, aristas = red_de_pases(eventos.iloc[::-1], "A")

    assert nodos[["jugador", "pases"]].values.tolist() == [["Ana", 1], ["Bea", 1]]
    assert aristas["pases"].sum() == 2


def test_sin_sustituciones_cuenta_todo_menos_la_tanda_de_penaltis():
    nodos, _ = red_de_pases(
        partido(pase(), pase(period=4), pase(period=5)).drop(columns="pass_outcome"),
        "A",
    )

    assert nodos["pases"].tolist() == [2]


def test_quien_no_completa_ningun_pase_no_tiene_nodo_ni_aristas():
    nodos, aristas = red_de_pases(partido(pase("Ana", "Bea")), "A")

    assert nodos["jugador"].tolist() == ["Ana"]
    assert aristas.empty
    assert list(aristas.columns) == ["de", "a", "pases"]


def test_seleccion_que_no_esta_en_los_eventos():
    with pytest.raises(ValueError, match="España"):
        red_de_pases(partido(pase()), "España")
