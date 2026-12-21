"""xT con la final de la Euro 2024 y casos mínimos."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.xt import rejilla_xt, xt_por_equipo, xt_por_jugador, xt_por_zonas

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


def test_xt_por_zonas_a_mano():
    rejilla = np.zeros((12, 8))
    rejilla[4, 4], rejilla[10, 4] = 0.1, 0.3
    rejilla[10, 1] = 0.05
    eventos = pd.DataFrame(
        [
            mov("Pass", 40, 40, 100, 40),  # zona (4, 4): +0,2
            mov("Carry", 41, 45, 101, 45, jugador="K"),  # zona (4, 4): +0,2
            mov("Pass", 20, 10, 100, 10),  # zona (2, 1): +0,05
            mov("Pass", 40, 40, 100, 40, outcome="Incomplete"),  # fallido: 0
            mov("Pass", 100, 40, 40, 40),  # hacia atrás: 0
            mov("Pass", 40, 40, 100, 40, team="B"),  # otra selección: +0,2
        ]
    )

    zonas = xt_por_zonas(eventos, rejilla)

    esperado = {
        ("A", 2, 1): 0.05,
        ("A", 4, 4): 0.4,
        ("B", 4, 4): 0.2,
    }
    obtenido = {
        (t, int(c), int(f)): xt
        for t, c, f, xt in zip(zonas["team"], zonas["columna"], zonas["fila"], zonas["xt"])
    }
    assert obtenido.keys() == esperado.keys()
    for clave, valor in esperado.items():
        assert obtenido[clave] == pytest.approx(valor)


def test_xt_por_zonas_suma_el_xt_de_cada_seleccion_en_la_final(eventos):
    rejilla = rejilla_xt(eventos)

    por_zonas = xt_por_zonas(eventos, rejilla).groupby("team")["xt"].sum()
    por_equipo = xt_por_equipo(eventos, rejilla).set_index("team")["xt"]

    assert set(por_zonas.index) == {"Spain", "England"}
    for team in por_zonas.index:
        assert por_zonas[team] == pytest.approx(por_equipo[team])
    zonas = xt_por_zonas(eventos, rejilla)
    assert zonas["columna"].between(0, 11).all() and zonas["fila"].between(0, 7).all()
    assert (zonas["xt"] > 0).all()


def test_pase_fallido_no_suma_ni_resta_xt():
    eventos = pd.DataFrame(
        [
            mov("Pass", 40, 40, 100, 40, jugador="K"),
            mov("Pass", 40, 40, 100, 40, outcome="Incomplete"),
        ]
    )
    assert xt_por_jugador(eventos).set_index("jugador").loc["J", "xt"] == 0
