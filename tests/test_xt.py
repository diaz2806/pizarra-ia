"""xT con la final de la Euro 2024 y casos mínimos."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.xt import xt_por_equipo, xt_por_jugador

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"


@pytest.fixture(scope="module")
def eventos():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


def mov(tipo, x, y, fin_x, fin_y, jugador="J", outcome=None, team="A"):
    return {
        "tipo": tipo,
        "team": team,
        "player": jugador,
        "x": x,
        "y": y,
        "fin_x": fin_x,
        "fin_y": fin_y,
        "pass_outcome": outcome,
    }


def test_xt_por_equipo_en_la_final_es_finito_y_positivo(eventos):
    resultado = xt_por_equipo(eventos)
    assert set(resultado["team"]) == {"Spain", "England"}
    assert resultado["xt"].map(math.isfinite).all()
    assert (resultado["xt"] > 0).all()


def test_xt_por_jugador_en_la_final_es_finito(eventos):
    resultado = xt_por_jugador(eventos)
    assert not resultado.empty
    assert resultado["xt"].map(math.isfinite).all()
    assert resultado["xt"].sum() == pytest.approx(xt_por_equipo(eventos)["xt"].sum())


def test_en_la_final_ningun_pase_hacia_atras_suma_xt(eventos):
    atras = eventos[(eventos["tipo"] == "Pass") & (eventos["fin_x"] < eventos["x"])]
    assert not atras.empty
    # Los pases hacia atrás de cada jugador, solos, no pueden sumar xT positivo.
    resultado = xt_por_jugador(atras)
    assert (resultado["xt"] == 0).all()


def test_pase_hacia_atras_no_suma_xt_positivo_aunque_la_zona_valga_mas():
    eventos = pd.DataFrame(
        [
            mov("Pass", 100, 40, 40, 40),  # hacia atrás
            mov("Pass", 40, 40, 100, 40, jugador="K"),
            mov("Pass", 40, 40, 100, 40, jugador="K", outcome="Incomplete"),
            {**mov("Carry", 100, 40, 100, 40), "tipo": "Shot", "shot_outcome": "Goal"},
        ]
    )
    por_jugador = xt_por_jugador(eventos).set_index("jugador")
    assert por_jugador.loc["J", "xt"] == 0
    assert por_jugador.loc["K", "xt"] > 0


def test_pase_fallido_no_suma_ni_resta_xt():
    eventos = pd.DataFrame(
        [
            mov("Pass", 40, 40, 100, 40, jugador="K"),
            mov("Pass", 40, 40, 100, 40, outcome="Incomplete"),
        ]
    )
    assert xt_por_jugador(eventos).set_index("jugador").loc["J", "xt"] == 0
