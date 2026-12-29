"""Táctica por tramos (`pizarra.metricas.tactica`)."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas import tactica as t

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"


@pytest.fixture(scope="module")
def final():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


def ev(indice, equipo, tipo, x=60.0, y=40.0, minuto=1, segundo=0, periodo=1, **extra):
    return {
        "id": f"e{indice}", "index": indice, "period": periodo, "minute": minuto,
        "second": segundo, "team": equipo, "player": extra.pop("player", f"{equipo}1"),
        "tipo": tipo, "x": x, "y": y, **extra,
    }


def partido(*filas):
    return pd.DataFrame(list(filas))


# --- presión (sin balón) ---


def test_presion_de_la_final_un_tramo_por_seleccion(final):
    tabla = t.presion_por_tramo(final)
    assert list(tabla["tramo"].unique()) == ["0-15", "15-30", "30-45+", "45-60", "60-75", "75-90+"]
    assert set(tabla["seleccion"]) == {"Spain", "England"}
    presiones = final[(final["tipo"] == "Pressure") & (final["period"] < 5)]
    assert tabla["presiones"].sum() == len(presiones)
    assert tabla["contrapresion"].between(0, 100).all()


def test_ppda_altura_y_contrapresion_de_un_tramo():
    eventos = partido(
        ev(1, "A", "Pass", x=30, pass_outcome="Incomplete", segundo=0),  # A pierde
        ev(2, "A", "Pressure", x=60, segundo=3),  # y presiona a los 3 s: contrapresión
        ev(3, "B", "Pass", x=50, segundo=10),
        ev(4, "B", "Pass", x=70, segundo=12),
        ev(5, "A", "Interception", x=72, segundo=14),
        ev(6, "A", "Dispossessed", x=80, segundo=20),  # pierde y nadie reacciona a tiempo
        ev(7, "A", "Pressure", x=60, segundo=40),
        ev(8, "A", "Duel", x=24, duel_type="Tackle", segundo=50),  # fuera de la zona del PPDA
    )
    fila = t.presion_por_tramo(eventos).set_index("seleccion").loc["A"]
    assert fila["presiones"] == 2
    assert fila["ppda"] == 2.0  # 2 pases de B con x <= 72 / 1 acción de A con x >= 48
    assert fila["altura"] == pytest.approx(t.a_metros_largo((60 + 72 + 60 + 24) / 4))
    assert (fila["perdidas"], fila["contrapresion"]) == (2, 50.0)


def test_sin_acciones_ni_perdidas_sale_nan():
    eventos = partido(ev(1, "A", "Pass", x=30), ev(2, "B", "Pass", x=30))
    fila = t.presion_por_tramo(eventos).set_index("seleccion").loc["A"]
    assert math.isnan(fila["ppda"]) and math.isnan(fila["altura"])
    assert fila["perdidas"] == 0 and math.isnan(fila["contrapresion"])


def test_la_contrapresion_no_cruza_de_parte_ni_cuenta_la_tanda():
    eventos = partido(
        ev(1, "A", "Miscontrol", minuto=44, segundo=59),
        ev(2, "A", "Pressure", minuto=45, segundo=0, periodo=2),  # ya es otra parte
        ev(3, "A", "Pressure", periodo=5),
        ev(4, "B", "Pass", minuto=44),
    )
    tabla = t.presion_por_tramo(eventos)
    assert set(tabla["tramo"]) == {"30-45+", "45-60"}
    primera = tabla[(tabla["tramo"] == "30-45+") & (tabla["seleccion"] == "A")].iloc[0]
    assert primera["contrapresion"] == 0.0


def test_puntos_de_presion_con_su_tramo():
    eventos = partido(
        ev(1, "A", "Pressure", x=70, y=10, minuto=20),
        ev(2, "B", "Pressure", x=None, y=None),
        ev(3, "B", "Pass"),
    )
    puntos = t.puntos_de_presion(eventos)
    assert puntos.to_dict("records") == [{"tramo": "15-30", "seleccion": "A", "x": 70, "y": 10}]


# --- progresión (con balón) ---


def test_carriles_cuentan_solo_lo_que_avanza_diez_o_mas():
    eventos = partido(
        ev(1, "A", "Pass", x=40, y=5, fin_x=55, fin_y=5),  # izquierda
        ev(2, "A", "Carry", x=40, y=40, fin_x=50, fin_y=40),  # centro, justo 10
        ev(3, "A", "Pass", x=40, y=79, fin_x=70, fin_y=79),  # derecha
        ev(4, "A", "Pass", x=40, y=80, fin_x=70, fin_y=79, pass_outcome="Incomplete"),  # fallado
        ev(5, "A", "Pass", x=40, y=40, fin_x=45, fin_y=40),  # avanza poco
        ev(6, "B", "Pass", x=40, y=40, fin_x=30, fin_y=40),  # hacia atrás
    )
    tabla = t.carriles_por_tramo(eventos).set_index("seleccion")
    assert tabla.loc["A", ["izquierda", "centro", "derecha", "progresiones"]].tolist() == [1, 1, 1, 3]
    assert tabla.loc["B", "progresiones"] == 0


def test_el_borde_del_campo_es_de_la_derecha():
    assert t._carril(80.0) == "derecha"
    assert t._carril(0.0) == "izquierda"


def test_carriles_de_la_final_suman_las_progresiones(final):
    tabla = t.carriles_por_tramo(final)
    assert (tabla[["izquierda", "centro", "derecha"]].sum(axis=1) == tabla["progresiones"]).all()


# --- red de pases por tramo ---


def test_red_del_tramo_incluye_a_quien_entra_de_cambio():
    eventos = partido(
        ev(1, "A", "Pass", x=40, player="Ana", pass_recipient="Bea", minuto=2),
        ev(2, "A", "Substitution", player="Ana", minuto=3),
        ev(3, "A", "Pass", x=60, player="Bea", pass_recipient="Ana", minuto=4),
        ev(4, "A", "Pass", x=80, player="Bea", pass_recipient="Eva", minuto=5),  # Eva no pasa
        ev(5, "A", "Pass", x=50, player="Ana", pass_recipient="Bea", minuto=20),  # otro tramo
        ev(6, "B", "Pass"),
    )
    nodos, aristas = t.red_de_pases_tramo(eventos, "A", "0-15")
    assert nodos.set_index("jugador")["pases"].to_dict() == {"Ana": 1, "Bea": 2}
    assert nodos.set_index("jugador").loc["Bea", "x"] == 70
    assert aristas.to_dict("records") == [
        {"de": "Ana", "a": "Bea", "pases": 1},
        {"de": "Bea", "a": "Ana", "pases": 1},
    ]


def test_red_del_tramo_de_la_final(final):
    nodos, aristas = t.red_de_pases_tramo(final, "Spain", "0-15")
    assert len(nodos) >= 10 and aristas["pases"].sum() > 0


# --- forma (360) ---


def foto(evento_id, jugadores):
    """`jugadores`: (companero, x, y, portero)."""
    return [
        {"evento_id": evento_id, "orden": i, "companero": c, "actor": False, "portero": p, "x": x, "y": y}
        for i, (c, x, y, p) in enumerate(jugadores)
    ]


def test_bloque_con_y_sin_balon_en_las_coordenadas_de_cada_seleccion():
    eventos = partido(ev(1, "A", "Pass", minuto=1), ev(2, "B", "Pass", minuto=2))
    # Seis de A (con balón) en x 40..90, y 10..60; seis de B en el marco de A; porteros fuera.
    a = [(True, 40 + 10 * i, 10 + 10 * i, False) for i in range(6)] + [(True, 5, 40, True)]
    b = [(False, 30 + 10 * i, 20 + 10 * i, False) for i in range(6)] + [(False, 115, 40, True)]
    fotos = pd.DataFrame(foto("e1", a + b))
    tabla = t.bloque_360(fotos, eventos)
    assert tabla[["seleccion", "fase"]].values.tolist() == [["A", "con"], ["B", "sin"]]
    con = tabla.iloc[0]
    assert con["x_min"] == pytest.approx(pd.Series([40, 50, 60, 70, 80, 90]).quantile(0.1))
    assert con["altura"] == pytest.approx(t.a_metros_largo(65))
    assert con["ancho"] == pytest.approx(t.a_metros_ancho(con["y_max"] - con["y_min"]))
    sin = tabla.iloc[1]
    assert sin["altura"] == pytest.approx(t.a_metros_largo(120 - 55))  # invertido: 120 - x
    assert sin["y_min"] == pytest.approx(80 - pd.Series([20, 30, 40, 50, 60, 70]).quantile(0.9))
    assert (con["fotos"], sin["fotos"]) == (1, 1)


def test_bloque_sin_fotos_que_valgan_sale_vacio():
    eventos = partido(ev(1, "A", "Pass"), ev(2, "B", "Pass"))
    pocos = pd.DataFrame(foto("e1", [(True, 50, 40, False)] * 5))
    assert t.bloque_360(pocos, eventos).empty
    otra = pd.DataFrame(foto("x9", [(True, 50, 40, False)] * 6))
    assert list(t.bloque_360(otra, eventos).columns) == t.COLUMNAS_BLOQUE
    assert t.bloque_360(otra, eventos).empty


def test_bloque_con_un_solo_equipo_falla():
    with pytest.raises(ValueError):
        t.bloque_360(pd.DataFrame(foto("e1", [])), partido(ev(1, "A", "Pass")))
