"""Lectura de las métricas: quién presionó más, quién generó más xT y el dominio por tramos."""

import math

import pytest

from pizarra.metricas.lectura import (
    lectura_partido,
    lectura_tramos,
    lectura_xt,
    tendencia,
)
from tests.test_consultas import FINAL, consultas, engine  # noqa: F401  (fixtures)


def fila(seleccion, **valores):
    return {"seleccion": seleccion, **valores}


def test_presiona_mas_la_de_menor_ppda():
    filas = [
        fila("Spain", ppda=5.67, altura_recuperacion=50.1),
        fila("England", ppda=9.69, altura_recuperacion=65.3),
    ]

    assert lectura_partido(filas) == {
        "presiona_mas": "Spain",
        "recupera_mas_arriba": "England",
    }


def test_sin_las_dos_selecciones_o_con_empate_no_hay_lectura():
    assert lectura_partido([fila("Spain", ppda=5.67, altura_recuperacion=50)]) == {}
    empate = [fila("Spain", ppda=7.0), fila("England", ppda=7.0)]
    assert "presiona_mas" not in lectura_partido(empate)


def test_un_nan_no_cuenta():
    filas = [fila("Spain", ppda=math.nan), fila("England", ppda=9.69)]

    assert "presiona_mas" not in lectura_partido(filas)


def test_genera_mas_xt():
    filas = [fila("Spain", xt=1.2), fila("England", xt=0.8)]

    assert lectura_xt(filas) == {"genera_mas_xt": "Spain"}
    assert lectura_xt(filas[:1]) == {}


@pytest.mark.parametrize(
    "anterior, actual, sentido",
    [(40, 50, "sube"), (50, 40, "baja"), (50, 53, "se mantiene"), (None, 50, None)],
)
def test_tendencia(anterior, actual, sentido):
    assert tendencia(anterior, actual) == sentido


def test_tramos_por_seleccion():
    filas = [
        fila("Spain", tramo="0-15", field_tilt=94.7),
        fila("England", tramo="0-15", field_tilt=5.3),
        fila("Spain", tramo="15-30", field_tilt=60.0),
        fila("England", tramo="15-30", field_tilt=40.0),
        fila("Spain", tramo="30-45+", field_tilt=62.0),
        fila("England", tramo="30-45+", field_tilt=math.nan),
    ]

    lectura = lectura_tramos(filas)

    assert lectura["Spain"] == {
        "mas_dominio": "0-15",
        "menos_dominio": "15-30",
        "tendencia": {"15-30": "baja", "30-45+": "se mantiene"},
    }
    # Sin dato en un tramo, ni ese tramo ni su tendencia cuentan.
    assert lectura["England"] == {
        "mas_dominio": "15-30",
        "menos_dominio": "0-15",
        "tendencia": {"15-30": "sube"},
    }


def test_las_consultas_traen_la_lectura_de_la_final(consultas):
    assert consultas.metricas_partido(FINAL)["lectura"]["presiona_mas"] == "Spain"
    assert consultas.xt_selecciones(FINAL)["lectura"] == {"genera_mas_xt": "Spain"}
    tramos = consultas.metricas_tramos(FINAL)["lectura"]
    assert set(tramos) == {"Spain", "England"}
    assert tramos["Spain"]["tendencia"]
    # La lectura no lleva cifras: las cifras salen de las filas de Gold.
    for por_seleccion in tramos.values():
        assert not any(isinstance(v, (int, float)) for v in por_seleccion.values())


def test_un_valor_que_no_es_numero_cuenta_como_sin_dato():
    # «n/d» no se puede leer como número: no hay con qué comparar la presión.
    filas = [{"seleccion": "Spain", "ppda": "n/d"}, {"seleccion": "England", "ppda": 9.69}]

    assert "presiona_mas" not in lectura_partido(filas)


def test_una_seleccion_sin_field_tilt_no_tiene_lectura_de_tramos():
    filas = [
        {"seleccion": "Spain", "tramo": "0-15", "field_tilt": 94.7},
        {"seleccion": "Spain", "tramo": "15-30", "field_tilt": 72.4},
        {"seleccion": "England", "tramo": "0-15", "field_tilt": None},
        {"seleccion": "England", "tramo": "15-30", "field_tilt": None},
    ]

    lectura = lectura_tramos(filas)

    assert "England" not in lectura
    assert lectura["Spain"]["mas_dominio"] == "0-15"
