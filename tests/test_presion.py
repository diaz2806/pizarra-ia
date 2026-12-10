"""Presión con la final de la Euro 2024 y casos mínimos."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.presion import altura_recuperacion, ppda

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"
SELECCIONES = ("Spain", "England")


@pytest.fixture(scope="module")
def eventos():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


def jugada(team="A", tipo="Pass", x=60.0, period=1, duel_type=None):
    return {
        "period": period,
        "team": team,
        "tipo": tipo,
        "x": x,
        "duel_type": duel_type,
    }


@pytest.mark.parametrize("equipo", SELECCIONES)
@pytest.mark.parametrize("metrica", [ppda, altura_recuperacion])
def test_valores_positivos_y_finitos_en_la_final(eventos, metrica, equipo):
    valor = metrica(eventos, equipo)
    assert math.isfinite(valor)
    assert valor > 0


def test_en_la_final_espana_presiona_mas_que_inglaterra(eventos):
    assert ppda(eventos, "Spain") < ppda(eventos, "England")


def test_ppda_cuenta_pases_del_rival_hasta_x_72_y_acciones_desde_x_48():
    eventos = pd.DataFrame(
        [
            jugada("B", x=10.0),
            jugada("B", x=72.0),
            jugada("B", x=72.1),  # fuera de la zona
            jugada("A", x=10.0),  # pase propio
            jugada("A", "Interception", x=48.0),
            jugada("A", "Interception", x=47.9),  # fuera de la zona
            jugada("B", "Interception", x=90.0),  # del rival
        ]
    )
    assert ppda(eventos, "A") == 2.0


def test_ppda_acciones_defensivas():
    eventos = pd.DataFrame(
        [jugada("B")] * 8
        + [
            jugada("A", "Duel", duel_type="Tackle"),
            jugada("A", "Interception"),
            jugada("A", "Foul Committed"),
            jugada("A", "Ball Recovery"),
            # Ninguna de estas cuenta.
            jugada("A", "Duel", duel_type="Aerial Lost"),
            jugada("A", "Pressure"),
            jugada("A", "Clearance"),
        ]
    )
    assert ppda(eventos, "A") == 2.0


def test_ppda_sin_columna_de_duelos():
    eventos = pd.DataFrame([jugada("B"), jugada("A", "Interception")])
    assert ppda(eventos.drop(columns="duel_type"), "A") == 1.0


def test_altura_es_la_media_de_x_de_las_recuperaciones_propias():
    eventos = pd.DataFrame(
        [
            jugada("A", "Ball Recovery", x=20.0),
            jugada("A", "Ball Recovery", x=70.0),
            jugada("A", "Interception", x=110.0),
            jugada("B", "Ball Recovery", x=100.0),
        ]
    )
    assert altura_recuperacion(eventos, "A") == 45.0


def test_la_tanda_de_penaltis_no_cuenta():
    eventos = pd.DataFrame(
        [
            jugada("B"),
            jugada("A", "Ball Recovery", x=50.0),
            jugada("B", period=5),
            jugada("A", "Ball Recovery", x=100.0, period=5),
        ]
    )
    assert ppda(eventos, "A") == 1.0
    assert altura_recuperacion(eventos, "A") == 50.0


def test_sin_acciones_no_hay_cifra():
    eventos = pd.DataFrame([jugada("A"), jugada("B")])
    assert math.isnan(ppda(eventos, "A"))
    assert math.isnan(altura_recuperacion(eventos, "A"))


@pytest.mark.parametrize("metrica", [ppda, altura_recuperacion])
def test_seleccion_que_no_esta_en_los_eventos(metrica):
    with pytest.raises(ValueError, match="España"):
        metrica(pd.DataFrame([jugada("Spain")]), "España")
