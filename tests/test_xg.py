import math

import pandas as pd
import pytest

from pizarra.metricas.xg import VARIABLES, variables_tiro


def _eventos():
    return pd.DataFrame(
        [
            {"id": "a", "tipo": "Pass", "team": "ESP", "x": 90.0, "y": 20.0,
             "pass_cross": True},
            {"id": "b", "tipo": "Shot", "team": "ESP", "x": 108.0, "y": 40.0,
             "shot_body_part": "Head", "shot_type": "Open Play",
             "shot_first_time": True, "shot_key_pass_id": "a"},
            {"id": "c", "tipo": "Pass", "team": "ESP", "x": 70.0, "y": 40.0,
             "pass_technique": "Through Ball", "pass_cross": None},
            {"id": "d", "tipo": "Shot", "team": "ESP", "x": 120.0, "y": 40.0,
             "shot_body_part": "Right Foot", "shot_type": "Penalty",
             "shot_first_time": None},
            {"id": "e", "tipo": "Pass", "team": "GER", "x": 50.0, "y": 40.0},
            {"id": "f", "tipo": "Shot", "team": "ESP", "x": 100.0, "y": 10.0,
             "shot_body_part": "Left Foot", "shot_type": "Open Play"},
            {"id": "g", "tipo": "Pass", "team": "ESP", "x": 70.0, "y": 40.0,
             "pass_technique": "Through Ball"},
            {"id": "h", "tipo": "Shot", "team": "ESP", "x": 105.0, "y": 40.0,
             "shot_body_part": "Right Foot", "shot_type": "Open Play"},
        ]
    )


def test_distancia_y_angulo_exactos():
    tiros = variables_tiro(_eventos())
    primero = tiros.iloc[0]
    assert primero["distancia"] == pytest.approx(12.0)
    # Vectores (12, -4) y (12, 4): atan2(96, 128).
    assert primero["angulo"] == pytest.approx(math.atan2(96, 128))
    assert list(tiros.columns) == VARIABLES
    assert len(tiros) == 4


def test_cabeza_primeras_y_centro_previo():
    primero = variables_tiro(_eventos()).iloc[0]
    assert primero["cuerpo"] == "Head"
    assert bool(primero["de_primeras"]) and bool(primero["centro"])
    assert not primero["pase_profundidad"] and not primero["penalti"]


def test_penalti():
    penalti = variables_tiro(_eventos()).iloc[1]
    assert penalti["penalti"] and penalti["jugada"] == "Penalty"
    assert penalti["distancia"] == pytest.approx(0.0)
    assert not penalti["de_primeras"]
    # El evento anterior es un pase en profundidad de la misma selección.
    assert penalti["pase_profundidad"] and not penalti["centro"]


def test_pase_previo_de_otra_seleccion_no_cuenta():
    eventos = pd.DataFrame(
        [
            {"tipo": "Pass", "team": "GER", "x": 90.0, "y": 40.0, "pass_cross": True},
            {"tipo": "Shot", "team": "ESP", "x": 100.0, "y": 40.0},
        ]
    )
    assert not variables_tiro(eventos).iloc[0]["centro"]


def test_lejos_del_centro_y_pase_en_profundidad_previo():
    tiros = variables_tiro(_eventos())
    lejano = tiros.iloc[2]
    assert lejano["distancia"] == pytest.approx(math.hypot(20, 30))
    assert not lejano["centro"]
    assert bool(tiros.iloc[3]["pase_profundidad"])
    assert tiros.iloc[3]["angulo"] > lejano["angulo"]


def test_sin_columnas_de_wyscout():
    eventos = pd.DataFrame(
        [
            {"tipo": "Pass", "team": "A", "x": 80.0, "y": 40.0},
            {"tipo": "Shot", "team": "A", "x": 110.0, "y": 30.0},
        ]
    )
    tiro = variables_tiro(eventos).iloc[0]
    assert tiro["cuerpo"] == "Other" and tiro["jugada"] == "Open Play"
    assert not (tiro["de_primeras"] or tiro["pase_profundidad"] or tiro["centro"] or tiro["penalti"])


def test_sin_tiros():
    eventos = pd.DataFrame([{"tipo": "Pass", "team": "A", "x": 1.0, "y": 1.0}])
    assert variables_tiro(eventos).empty
