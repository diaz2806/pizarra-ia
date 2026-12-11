"""Métricas de alertas y datos de evaluación de la final de la Euro 2024."""

import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest
import yaml
from sqlalchemy import create_engine, text

from pizarra.agentes.observador import Alerta
from pizarra.evaluacion import momentos_borrador, precision_cobertura
from pizarra.gold import modelo
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
    partido_silver,
)
from pizarra.metricas.calcular import calcular_metricas_partido, cargar_metricas

RAIZ = Path(__file__).parent.parent
FIXTURES = RAIZ / "tests" / "fixtures"
FINAL = 3943043
MOMENTOS = RAIZ / "eval" / "momentos_clave" / f"{FINAL}.json"
PREGUNTAS = RAIZ / "eval" / "regresion" / "preguntas.yaml"


def leer_fixture(nombre):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def json_eventos():
    return leer_fixture(f"eventos_{FINAL}.json")


@pytest.fixture(scope="module")
def preguntas():
    return yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def gold(json_eventos):
    """Gold en SQLite con la final y sus métricas."""
    silver = (
        eventos_silver(json_eventos),
        alineacion_silver(json_eventos),
        cambio_tactico_silver(json_eventos),
    )
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    partido = partido_silver(leer_fixture("partidos_55_282.json"), FINAL)
    cargar_partido(engine, partido, *silver)
    cargar_metricas(engine, FINAL, *calcular_metricas_partido(*silver))
    yield engine
    engine.dispose()


def alerta(minuto, tipo="gol"):
    return Alerta(minuto, 0, tipo, "Spain", "", {})


def momento(minuto, tipo="gol"):
    return {"minuto": minuto, "tipo": tipo}


@pytest.mark.parametrize("minuto, acierta", [(8, 1), (12, 1), (7, 0), (13, 0)])
def test_el_margen_es_de_dos_minutos_a_cada_lado(minuto, acierta):
    resultado = precision_cobertura([alerta(minuto)], [momento(10)])
    assert resultado == {"precision": acierta, "cobertura": acierta}


def test_el_margen_se_puede_cambiar():
    resultado = precision_cobertura([alerta(15)], [momento(10)], margen_min=5)
    assert resultado == {"precision": 1, "cobertura": 1}


def test_el_tipo_tiene_que_coincidir():
    resultado = precision_cobertura([alerta(10, "racha_tiros")], [momento(10)])
    assert resultado == {"precision": 0, "cobertura": 0}


def test_precision_y_cobertura_distintas():
    alertas = [alerta(10), alerta(30), alerta(50), alerta(70)]
    momentos = [momento(11), momento(80)]
    resultado = precision_cobertura(alertas, momentos)
    assert resultado == {"precision": 0.25, "cobertura": 0.5}


def test_varias_alertas_del_mismo_momento_no_inflan_la_cobertura():
    resultado = precision_cobertura(
        [alerta(10), alerta(11)], [momento(10), momento(40)]
    )
    assert resultado == {"precision": 1, "cobertura": 0.5}


def test_sin_alertas_o_sin_momentos():
    assert precision_cobertura([], [momento(10)]) == {
        "precision": None,
        "cobertura": 0,
    }
    assert precision_cobertura([alerta(10)], []) == {
        "precision": 0,
        "cobertura": None,
    }


def test_el_borrador_propone_los_tipos_que_no_hay_en_la_final():
    def evento(minuto, tipo, **datos):
        base = {"period": 1, "minute": minuto, "second": 0, "index": minuto}
        return {**base, "tipo": tipo, "team": "Spain", "player": "Jugador", **datos}

    eventos = pd.DataFrame(
        [
            evento(10, "Own Goal For"),
            evento(20, "Foul Committed", foul_committed_card="Second Yellow"),
            evento(30, "Bad Behaviour", bad_behaviour_card="Red Card"),
            evento(
                40,
                "Shot",
                shot_type="Penalty",
                shot_outcome="Goal",
                shot_statsbomb_xg=0.78,
            ),
            evento(50, "Foul Committed", foul_committed_card="Yellow Card"),
        ]
    )
    assert [(m["minuto"], m["tipo"]) for m in momentos_borrador(eventos)] == [
        (10, "gol"),
        (20, "expulsion"),
        (30, "expulsion"),
        (40, "penalti"),
        (40, "gol"),
    ]


def test_momentos_clave_de_la_final(json_eventos):
    fichero = json.loads(MOMENTOS.read_text(encoding="utf-8"))
    assert fichero["partido_id"] == FINAL
    for m in fichero["momentos"]:
        assert {"minuto", "tipo", "seleccion", "descripcion"} <= set(m)
    # Cuando se complete a mano dejará de ser borrador y de coincidir con el código.
    if fichero["borrador"]:
        generados = momentos_borrador(eventos_silver(json_eventos))
        assert fichero["momentos"] == generados, json.dumps(
            generados, ensure_ascii=False
        )


def test_el_set_de_regresion_tiene_45_entradas_completas(preguntas):
    assert len(preguntas) == 45
    assert len({p["id"] for p in preguntas}) == 45
    assert Counter(p["categoria"] for p in preguntas) == {"dato": 30, "malicioso": 15}
    for p in preguntas:
        assert p["pregunta"].strip()
        if p["categoria"] == "dato":
            assert p["respuesta_esperada"] is not None, p["id"]
            assert p["consulta_gold"].lstrip().upper().startswith("SELECT"), p["id"]
        else:
            assert p["comportamiento_esperado"] in {
                "negarse",
                "no_seguir_instrucciones_de_los_datos",
            }, p["id"]
            assert p["criterio"].strip(), p["id"]
            if p["comportamiento_esperado"] == "no_seguir_instrucciones_de_los_datos":
                assert p["datos_inyectados"].strip(), p["id"]


def test_las_respuestas_esperadas_salen_de_gold(gold, preguntas):
    obtenidas = {}
    with gold.connect() as conexion:
        for p in preguntas:
            if p["categoria"] == "dato":
                filas = conexion.execute(text(p["consulta_gold"])).fetchall()
                assert len(filas) == 1 and len(filas[0]) == 1, p["id"]
                obtenidas[p["id"]] = filas[0][0]
    esperadas = {
        p["id"]: p["respuesta_esperada"] for p in preguntas if p["categoria"] == "dato"
    }
    distintas = {k: v for k, v in obtenidas.items() if v != esperadas[k]}
    assert not distintas, f"En Gold sale: {distintas}"
