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


# --- Entrenamiento y evaluación (T3102) ---

import importlib.util  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

from pizarra.metricas.xg import (  # noqa: E402
    cargar_modelo,
    entrenar_xg,
    evaluar_xg,
    guardar_modelo,
    tiros_etiquetados,
)


def _eventos_sinteticos(partido, azar):
    """Un partido inventado: la probabilidad de gol baja con la distancia."""
    filas = []
    for i in range(30):
        x = float(azar.uniform(85, 119))
        y = float(azar.uniform(25, 55))
        distancia = np.hypot(120 - x, y - 40)
        gol = azar.random() < max(0.02, 0.6 - 0.03 * distancia)
        filas.append({"id": f"{partido}-{i}", "tipo": "Shot", "team": "A", "x": x, "y": y,
                      "shot_body_part": "Right Foot", "shot_type": "Open Play",
                      "shot_outcome": "Goal" if gol else "Saved",
                      "shot_statsbomb_xg": 0.5 if gol else 0.1, "period": 1})
    filas.append({"id": f"{partido}-p", "tipo": "Shot", "team": "A", "x": 108.0, "y": 40.0,
                  "shot_body_part": "Right Foot", "shot_type": "Penalty",
                  "shot_outcome": "Goal" if partido % 2 else "Saved", "period": 2})
    filas.append({"id": f"{partido}-t", "tipo": "Shot", "team": "A", "x": 108.0, "y": 40.0,
                  "shot_type": "Penalty", "shot_outcome": "Goal", "period": 5})
    return pd.DataFrame(filas)


def _tiros_sinteticos(partidos, semilla):
    azar = np.random.default_rng(semilla)
    return pd.concat(
        [tiros_etiquetados(_eventos_sinteticos(p, azar), p) for p in partidos],
        ignore_index=True,
    )


def test_tiros_etiquetados_sin_tanda_y_con_partido():
    tiros = _tiros_sinteticos([1], 0)
    assert len(tiros) == 31  # 30 de juego + 1 penalti; la tanda (period 5) fuera
    assert set(tiros["partido"]) == {1}
    assert tiros["gol"].isin([0, 1]).all()
    assert tiros["penalti"].sum() == 1


def test_entrenar_penalti_fijo_y_modelo_elegido():
    tiros = _tiros_sinteticos(range(1, 21), 1)
    modelo, informe = entrenar_xg(tiros, pliegues=4)
    assert informe["modelo"] in informe["candidatos"]
    elegido = min(informe["candidatos"], key=lambda n: informe["candidatos"][n]["log_loss"])
    assert informe["modelo"] == elegido
    assert informe["penaltis"] == 20
    assert informe["tasa_penalti"] == pytest.approx(0.5)
    p = modelo.predecir(tiros)
    assert (p[tiros["penalti"].to_numpy()] == 0.5).all()
    assert ((p >= 0) & (p <= 1)).all()
    cerca = tiros[(tiros["distancia"] < 8) & ~tiros["penalti"]]
    lejos = tiros[(tiros["distancia"] > 25) & ~tiros["penalti"]]
    assert modelo.predecir(cerca).mean() > modelo.predecir(lejos).mean()


def test_evaluar_contra_statsbomb_y_por_partido():
    modelo, _ = entrenar_xg(_tiros_sinteticos(range(1, 21), 2), pliegues=4)
    euro = _tiros_sinteticos(range(100, 104), 3)
    evaluacion = evaluar_xg(modelo, euro)
    assert evaluacion["tiros"] == len(euro)
    for clave in ("propio", "statsbomb"):
        assert evaluacion[clave]["log_loss"] > 0
        assert 0 <= evaluacion[clave]["brier"] <= 1
        assert 0 <= evaluacion[clave]["auc"] <= 1
    assert sum(t["tiros"] for t in evaluacion["calibracion"]) == len(euro)
    por_partido = evaluacion["por_partido"]
    assert list(por_partido["partido"]) == [100, 101, 102, 103]
    assert por_partido["xg_propio"].sum() == pytest.approx(modelo.predecir(euro).sum())


def test_guardar_y_cargar_modelo(tmp_path):
    tiros = _tiros_sinteticos(range(1, 11), 4)
    modelo, informe = entrenar_xg(tiros, pliegues=3)
    ruta = guardar_modelo(modelo, informe, tmp_path / "modelos" / "xg.joblib")
    assert ruta.with_suffix(".json").exists()
    cargado = cargar_modelo(ruta)
    assert np.allclose(cargado.predecir(tiros), modelo.predecir(tiros))
    assert cargar_modelo(tmp_path / "no_existe.joblib") is None


def test_script_escribe_informe_y_grafico(tmp_path):
    ruta = Path(__file__).resolve().parents[1] / "scripts" / "entrenar_xg.py"
    spec = importlib.util.spec_from_file_location("entrenar_xg", ruta)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    modelo, informe = entrenar_xg(_tiros_sinteticos(range(1, 21), 5), pliegues=4)
    evaluacion = evaluar_xg(modelo, _tiros_sinteticos(range(100, 103), 6))
    png = script.grafico_calibracion(evaluacion, tmp_path / "img" / "calibracion.png")
    assert png.stat().st_size > 0
    texto = script.informe_markdown(informe, evaluacion, fecha="2027-01-01")
    assert "xG de StatsBomb" in texto and "| 100 |" in texto
    assert "Ningún tiro de la Euro 2024" in texto


def test_sin_tiros_con_coordenadas_no_hay_xg_propio():
    from pizarra.metricas.xg import ModeloXg, xg_propio_eventos

    class SinUso:
        def predict_proba(self, _):
            raise AssertionError("no debería predecir nada")

    modelo = ModeloXg(SinUso(), tasa_penalti=0.78)
    tiro = pd.DataFrame([{"tipo": "Shot", "x": None, "y": None, "period": 1}])

    assert modelo.predecir(pd.DataFrame()).size == 0
    assert xg_propio_eventos(tiro, modelo).isna().all()


def test_al_entrenar_se_quitan_los_eventos_sueltos_sin_posicion():
    """La Copa África 2023 trae un evento de portero sin `location` (partido 3922240)."""
    import importlib.util

    ruta = Path(__file__).resolve().parents[1] / "scripts" / "entrenar_xg.py"
    spec = importlib.util.spec_from_file_location("entrenar_xg", ruta)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    eventos = {
        "a": {"type": {"name": "Shot"}, "location": [100.0, 40.0]},
        "b": {"type": {"name": "Goal Keeper"}},
        "c": {"type": {"name": "Starting XI"}},
        "d": {"type": {"name": "Half Start*"}},
    }

    buenos, quitados = script.con_posicion(eventos)

    assert quitados == 1
    assert [e["type"]["name"] for e in buenos] == ["Shot", "Starting XI", "Half Start*"]
