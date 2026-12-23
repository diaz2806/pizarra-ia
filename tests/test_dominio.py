"""Dominio por tramos con la final de la Euro 2024 y casos mínimos."""

import json
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.dominio import dominio_por_tramos

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"
TRAMOS = ["0-15", "15-30", "30-45+", "45-60", "60-75", "75-90+"]


@pytest.fixture(scope="module")
def eventos():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def dominio(eventos):
    return dominio_por_tramos(eventos)


def jugada(period, minute, team="A", tipo="Pass", x=90.0, **extra):
    return {
        "period": period,
        "minute": minute,
        "team": team,
        "tipo": tipo,
        "x": x,
        **extra,
    }


def test_una_fila_por_tramo_y_seleccion(dominio):
    assert list(zip(dominio["tramo"], dominio["seleccion"])) == [
        (tramo, seleccion) for tramo in TRAMOS for seleccion in ("Spain", "England")
    ]


def test_tiros_y_xg_de_la_final(eventos, dominio):
    totales = dominio.groupby("seleccion")[["tiros", "xg"]].sum()
    assert totales["tiros"].to_dict() == {"Spain": 16, "England": 9}
    tiros = eventos[eventos["tipo"] == "Shot"]
    esperado = tiros.groupby("team")["shot_statsbomb_xg"].sum()
    for seleccion, xg in esperado.items():
        assert totales.loc[seleccion, "xg"] == pytest.approx(xg)


def test_pases_completados_de_la_final(eventos, dominio):
    pases = eventos[(eventos["tipo"] == "Pass") & eventos["pass_outcome"].isna()]
    assert dominio.groupby("seleccion")["pases_completados"].sum().to_dict() == (
        pases["team"].value_counts().to_dict()
    )


def test_field_tilt_de_la_final(dominio):
    por_tramo = dominio.groupby("tramo")["field_tilt"].sum()
    assert por_tramo.to_list() == pytest.approx([100.0] * 6)

    sumado = dominio.groupby("seleccion")["field_tilt"].sum()
    assert sumado["Spain"] > sumado["England"]
    pases = dominio.groupby("seleccion")["pases_ultimo_tercio"].sum()
    assert pases["Spain"] > pases["England"]


def test_el_descuento_se_queda_en_su_parte():
    dominio = dominio_por_tramos(
        pd.DataFrame(
            [
                jugada(1, 14),
                jugada(1, 15),
                jugada(1, 47),  # descuento de la 1.ª parte
                jugada(2, 45),
                jugada(2, 96),  # descuento de la 2.ª parte
            ]
        )
    )
    assert dominio.set_index("tramo")["pases_completados"].to_dict() == {
        "0-15": 1,
        "15-30": 1,
        "30-45+": 1,
        "45-60": 1,
        "60-75": 0,
        "75-90+": 1,
    }


def test_prorroga_si_y_tanda_de_penaltis_no():
    dominio = dominio_por_tramos(
        pd.DataFrame(
            [
                jugada(3, 106, tipo="Shot", shot_statsbomb_xg=0.1),
                jugada(4, 121, tipo="Shot", shot_statsbomb_xg=0.2),
                jugada(5, 120, tipo="Shot", shot_statsbomb_xg=0.7),
            ]
        )
    )
    assert dominio["tramo"].to_list() == TRAMOS + ["90-105+", "105-120+"]
    assert dominio["tiros"].to_list() == [0] * 6 + [1, 1]
    assert dominio["xg"].sum() == pytest.approx(0.3)


def test_field_tilt_cuenta_desde_x_80_y_solo_pases_completados():
    dominio = dominio_por_tramos(
        pd.DataFrame(
            [
                jugada(1, 1, "A", x=80.0),
                jugada(1, 2, "A", x=79.9),
                jugada(1, 3, "B", x=100.0),
                jugada(1, 4, "B", x=100.0),
                jugada(1, 5, "B", x=100.0),
                jugada(1, 6, "A", x=100.0, pass_outcome="Incomplete"),
            ]
        )
    )
    primero = dominio[dominio["tramo"] == "0-15"].set_index("seleccion")
    assert primero["pases_completados"].to_dict() == {"A": 2, "B": 3}
    assert primero["field_tilt"].to_dict() == {"A": 25.0, "B": 75.0}
    # Sin pases en el último tercio no hay porcentaje que dar.
    assert dominio.loc[dominio["tramo"] != "0-15", "field_tilt"].isna().all()
