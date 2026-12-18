"""Rejilla de xT entrenada con Wyscout: lectura, entrenamiento y carga en Gold."""

import json

import numpy as np
import pandas as pd
import pytest

from pizarra.ingesta import wyscout
from pizarra.ingesta.wyscout import LIGAS, entrenar_rejilla, eventos_wyscout, ficheros
from pizarra.metricas.xt import COLUMNAS, FILAS, rejilla_de_lotes, rejilla_xt, xt_por_equipo


def pase(x, y, fin_x, fin_y, preciso=True):
    return {
        "eventName": "Pass",
        "subEventName": "Simple pass",
        "positions": [{"x": x, "y": y}, {"x": fin_x, "y": fin_y}],
        "tags": [{"id": 1801 if preciso else 1802}],
    }


def tiro(x, y, gol):
    return {
        "eventName": "Shot",
        "subEventName": "Shot",
        "positions": [{"x": x, "y": y}, {"x": 100, "y": 50}],
        "tags": [{"id": 101}, {"id": 1801}] if gol else [{"id": 1802}],
    }


# Una «liga» en miniatura: se llega al área con pases y desde ahí se marca a veces.
LIGA = [
    pase(50, 50, 80, 50),
    pase(80, 50, 92, 50),
    pase(80, 50, 92, 50, preciso=False),
    tiro(92, 50, gol=True),
    tiro(92, 50, gol=False),
    {"eventName": "Free Kick", "subEventName": "Corner", "positions": [{"x": 100, "y": 0}]},
    {"eventName": "Pass", "subEventName": "Simple pass", "positions": [{"x": 10, "y": 10}]},
]


def test_pasa_wyscout_al_esquema_silver():
    eventos = eventos_wyscout(LIGA)

    assert list(eventos["tipo"]) == ["Pass", "Pass", "Pass", "Shot", "Shot"]
    primero = eventos.iloc[0]
    assert (primero["x"], primero["y"], primero["fin_x"], primero["fin_y"]) == (60, 40, 96, 40)
    assert eventos["pass_outcome"].isna().tolist()[:3] == [True, True, False]
    assert eventos["shot_outcome"].fillna("").tolist()[3:] == ["Goal", ""]


def test_sin_todas_las_ligas_no_entrena(tmp_path):
    (tmp_path / "events_Spain.json").write_text("[]", encoding="utf-8")

    assert ficheros(tmp_path) == []


def test_descarta_posiciones_fuera_del_campo():
    raros = [pase(50, 50, 101, 50), tiro(-1, 50, gol=False), pase(50, 50, 100, 100)]

    eventos = eventos_wyscout(raros)

    assert len(eventos) == 1
    assert (eventos.iloc[0]["fin_x"], eventos.iloc[0]["fin_y"]) == (120, 80)


def test_sin_eventos_utiles_devuelve_una_tabla_vacia_valida():
    eventos = eventos_wyscout([{"eventName": "Duel", "positions": [{"x": 1, "y": 1}]}])

    assert eventos.empty
    assert list(eventos.columns) == [
        "tipo", "x", "y", "fin_x", "fin_y", "pass_outcome", "shot_outcome"
    ]


def test_el_esquema_rechaza_un_pase_sin_fin():
    import pandera.errors

    from pizarra.ingesta.esquemas import ESQUEMA_WYSCOUT

    malo = eventos_wyscout(LIGA[:1]).assign(fin_x=None)
    with pytest.raises(pandera.errors.SchemaError):
        ESQUEMA_WYSCOUT.validate(malo)


@pytest.fixture
def carpeta(tmp_path):
    for liga in LIGAS:
        (tmp_path / f"events_{liga}.json").write_text(json.dumps(LIGA), encoding="utf-8")
    return tmp_path


def test_entrena_la_rejilla_con_todas_las_ligas(carpeta):
    rejilla, resumen = entrenar_rejilla(ficheros(carpeta))

    assert rejilla.shape == (COLUMNAS, FILAS)
    assert resumen == {"pases": 15, "tiros": 10, "goles": 5}
    # Desde el área se marca la mitad de las veces; antes, menos.
    area = rejilla[int(110.4 / 120 * COLUMNAS), int(40 / 80 * FILAS)]
    assert area == pytest.approx(0.5)
    assert 0 < rejilla[int(96 / 120 * COLUMNAS), 4] < area


def test_varios_lotes_dan_la_misma_rejilla_que_uno():
    a, b = eventos_wyscout(LIGA[:3]), eventos_wyscout(LIGA[3:])

    np.testing.assert_allclose(
        rejilla_de_lotes([a, b]), rejilla_xt(pd.concat([a, b], ignore_index=True))
    )
    with pytest.raises(ValueError):
        rejilla_de_lotes([])


def test_el_xt_usa_la_rejilla_que_se_le_da():
    eventos = eventos_wyscout(LIGA).assign(team="A", player="J")
    plana = np.zeros((COLUMNAS, FILAS))

    assert xt_por_equipo(eventos, plana)["xt"].tolist() == [0.0]
    assert xt_por_equipo(eventos)["xt"].iloc[0] > 0


# Gold: se entrena una vez y las métricas de cada partido la usan.

from sqlalchemy import create_engine  # noqa: E402

from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import pipeline  # noqa: E402
from pizarra.metricas.calcular import rejilla_gold  # noqa: E402


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def test_entrena_una_vez_y_la_guarda_en_gold(engine, carpeta, monkeypatch):
    base = carpeta.parent
    carpeta.rename(base / "wyscout")
    assert rejilla_gold(engine) is None

    resumen = pipeline.entrenar_xt_gold(engine, base)

    assert resumen["goles"] == 5
    guardada = rejilla_gold(engine)
    assert guardada.shape == (COLUMNAS, FILAS)
    # Ya está: no vuelve a leer los ficheros salvo que se fuerce.
    monkeypatch.setattr(wyscout, "entrenar_rejilla", lambda rutas: pytest.fail("repite"))
    assert pipeline.entrenar_xt_gold(engine, base) is None


def test_sin_wyscout_no_entrena(engine, tmp_path):
    assert pipeline.entrenar_xt_gold(engine, tmp_path) is None
    assert rejilla_gold(engine) is None
