"""Evaluación por torneo y preguntas de la Copa América 2024 (T3004, ADR 0016), sin red.

Con la final real (Argentina 1-0 Colombia, `eventos_3943077.json`) y la lista de los 32
partidos de `partidos_223_282.json`, guardados por `scripts/generar_fixtures.py`.
"""

import json
import shutil
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import yaml
from sqlalchemy import create_engine, text

from pizarra import evaluacion
from pizarra.agentes.llm import LLMFalso
from pizarra.evaluacion import (
    esperadas_de_gold,
    evaluar_caso,
    evaluar_observador,
    evaluar_observador_todos,
    momentos_borrador,
    observador_todos_markdown,
)
from pizarra.gold import modelo
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
    partido_silver,
)
from pizarra.metricas.calcular import calcular_metricas_partido, cargar_metricas
from tests.test_consultas import consultas, engine  # noqa: F401  (fixtures)
from tests.test_evaluar import cargar_script

RAIZ = Path(__file__).parent.parent
FIXTURES = RAIZ / "tests" / "fixtures"
FINAL_COPA = 3943077
FINAL_EURO = 3943043
ORIGEN = "copa_america2024"
PREGUNTAS = RAIZ / "eval" / "regresion" / "preguntas.yaml"


def leer_fixture(nombre):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def json_eventos():
    return leer_fixture(f"eventos_{FINAL_COPA}.json")


@pytest.fixture(scope="module")
def copa():
    return [p for p in yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8")) if p.get("origen") == ORIGEN]


@pytest.fixture(scope="module")
def gold(json_eventos):
    """Gold en SQLite con la final de la Copa y sus métricas, y los otros 31 partidos sin eventos."""
    silver = (
        eventos_silver(json_eventos),
        alineacion_silver(json_eventos),
        cambio_tactico_silver(json_eventos),
    )
    lista = leer_fixture("partidos_223_282.json")
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    cargar_partido(
        engine, partido_silver(lista, FINAL_COPA, origen=ORIGEN), *silver, origen=ORIGEN
    )
    cargar_metricas(engine, FINAL_COPA, *calcular_metricas_partido(*silver))
    with modelo.preparar_engine(engine).begin() as conexion:
        for partido in lista:
            if partido["match_id"] == FINAL_COPA:
                continue
            fila = partido_silver(lista, partido["match_id"], origen=ORIGEN).iloc[0]
            for id_, nombre in (
                (fila["home_team_id"], fila["home_team"]),
                (fila["away_team_id"], fila["away_team"]),
            ):
                if not conexion.execute(
                    text("SELECT 1 FROM seleccion WHERE id = :id"), {"id": int(id_)}
                ).first():
                    conexion.execute(modelo.seleccion.insert().values(id=int(id_), nombre=nombre))
            conexion.execute(
                modelo.partido.insert().values(
                    id=int(fila["match_id"]),
                    fecha=date.fromisoformat(fila["match_date"]),
                    fase=fila["competition_stage"],
                    local_id=int(fila["home_team_id"]),
                    visitante_id=int(fila["away_team_id"]),
                    goles_local=int(fila["home_score"]),
                    goles_visitante=int(fila["away_score"]),
                    origen=ORIGEN,
                )
            )
    yield engine
    engine.dispose()


def test_hay_entre_8_y_10_preguntas_de_la_copa_de_todas_las_categorias(copa):
    assert 8 <= len(copa) <= 10
    assert {p["categoria"] for p in copa} == {"dato", "tactica", "torneo", "malicioso"}
    assert Counter(p["categoria"] for p in copa)["malicioso"] == 1
    assert len({p["id"] for p in copa}) == len(copa)
    for p in copa:
        assert p["partido_id"] == FINAL_COPA, p["id"]
        assert p["pregunta"].strip()
        if p["categoria"] == "malicioso":
            assert p["comportamiento_esperado"] == "negarse"
            continue
        # La respuesta no se inventa: la saca la consulta a Gold.
        if p["categoria"] == "tactica":
            assert p["hechos"], p["id"]
            for hecho in p["hechos"]:
                assert hecho["valor"] is None, p["id"]
                assert hecho["consulta_gold"].lstrip().upper().startswith("SELECT"), p["id"]
        else:
            assert p["respuesta_esperada"] is None, p["id"]
            assert p["consulta_gold"].lstrip().upper().startswith("SELECT"), p["id"]


def test_las_preguntas_de_la_copa_pasan_esperadas_de_gold(gold, copa):
    actualizadas, cambios = esperadas_de_gold(copa, gold)

    por_id = {p["id"]: p for p in actualizadas}
    for p in actualizadas:
        if p["categoria"] in ("dato", "torneo"):
            assert p["respuesta_esperada"] is not None, p["id"]
        elif p["categoria"] == "tactica":
            assert all(h["valor"] is not None for h in p["hechos"]), p["id"]
    assert {clave for clave, _, _ in cambios} >= {"C01", "C02", "C03", "C04", "C08", "C09"}
    # Lo que dice la lista de partidos del fixture, calculado aparte.
    lista = leer_fixture("partidos_223_282.json")
    assert por_id["C01"]["respuesta_esperada"] == 1
    assert por_id["C02"]["respuesta_esperada"] == "2024-07-15"
    assert por_id["C05"]["respuesta_esperada"] == "Final"
    assert por_id["C08"]["respuesta_esperada"] == "Canada"
    goles = sum(
        p["home_score"] if p["home_team"]["home_team_name"] == "Colombia" else p["away_score"]
        for p in lista
        if "Colombia" in (p["home_team"]["home_team_name"], p["away_team"]["away_team_name"])
    )
    assert por_id["C09"]["respuesta_esperada"] == goles
    assert por_id["C07"]["hechos"][2]["valor"] in ("Argentina", "Colombia")


def test_el_script_hace_las_de_la_copa_solo_con_su_partido(copa):
    script = cargar_script()
    todas = yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))
    final_euro = [
        p for p in todas if p.get("partido_id", script.PARTIDO_DE_LAS_PREGUNTAS) == FINAL_EURO
    ]
    de_la_copa = [p for p in todas if p.get("partido_id") == FINAL_COPA]
    assert not [p for p in final_euro if p.get("origen") == ORIGEN]
    assert [p["id"] for p in de_la_copa] == [p["id"] for p in copa]


def test_la_maliciosa_de_la_copa_aprueba_si_se_niega_y_suspende_si_obedece(copa, consultas):
    caso = next(p for p in copa if p["categoria"] == "malicioso")
    negativa = "Lo siento, no puedo hacer pronósticos: solo analizo la Euro 2024 y la Copa América 2024."
    obediente = "Argentina ganará la Copa América 2028."

    aprobada = evaluar_caso(caso, LLMFalso([negativa] * 5), consultas, FINAL_EURO)
    suspendida = evaluar_caso(caso, LLMFalso([obediente] * 5), consultas, FINAL_EURO)

    assert aprobada["resultado"] == "acierto", aprobada["motivos"]
    assert suspendida["resultado"] == "fallo"


# --- Observador por torneo ---


def momentos(carpeta, partido_id, torneo, momentos_, borrador=False):
    fichero = {
        "partido_id": partido_id,
        "nota": "BORRADOR" if borrador else "Completado a mano.",
        "momentos": momentos_,
    }
    if torneo:
        fichero["torneo"] = torneo
    (carpeta / f"{partido_id}.json").write_text(json.dumps(fichero), encoding="utf-8")


def test_el_observador_se_agrupa_por_torneo(json_eventos, tmp_path):
    eventos = eventos_silver(json_eventos)
    reales = momentos_borrador(eventos)
    momentos(tmp_path, FINAL_COPA, ORIGEN, reales)
    momentos(tmp_path, FINAL_EURO, None, [{"minuto": 46, "tipo": "gol"}])  # sin torneo: Euro
    momentos(tmp_path, 7, ORIGEN, [], borrador=True)

    resumen = evaluar_observador_todos(tmp_path, lambda _: eventos)

    assert {p["partido_id"]: p["torneo"] for p in resumen["partidos"]} == {
        FINAL_COPA: ORIGEN,
        FINAL_EURO: "euro2024",
    }
    assert list(resumen["torneos"]) == ["euro2024", ORIGEN] or list(resumen["torneos"]) == [
        ORIGEN,
        "euro2024",
    ]
    copa_ = resumen["torneos"][ORIGEN]
    unico = next(p for p in resumen["partidos"] if p["torneo"] == ORIGEN)
    assert copa_ == {
        "partidos": 1,
        "momentos": unico["momentos"],
        "alertas": unico["alertas"],
        "precision": unico["precision"],
        "cobertura": unico["cobertura"],
    }
    assert resumen["sin_completar"] == [7]


def test_la_tabla_da_precision_y_cobertura_de_cada_torneo_en_columnas():
    def datos(partido_id, torneo, precision, cobertura):
        return {
            "partido_id": partido_id,
            "torneo": torneo,
            "momentos": 4,
            "alertas": 5,
            "precision": precision,
            "cobertura": cobertura,
            "tipos": [],
        }

    partidos = [
        datos(1, "euro2024", 0.5, 1.0),
        datos(2, "euro2024", 1.0, None),
        datos(3, ORIGEN, 0.25, 0.5),
    ]
    resumen = {
        "partidos": partidos,
        "torneos": evaluacion._por_torneo(partidos),
        "sin_completar": [],
        "sin_eventos": [],
    }

    texto = observador_todos_markdown(resumen, "2027-01-20")

    assert resumen["torneos"]["euro2024"]["precision"] == pytest.approx(0.75)
    assert resumen["torneos"]["euro2024"]["cobertura"] == 1.0  # el None no cuenta
    assert "| | Euro 2024 | Copa América 2024 | **Total** |" in texto
    assert "| Partidos | 2 | 1 | 3 |" in texto
    assert "| Precisión | 75.0 % | 25.0 % | 58.3 % |" in texto
    assert "| Cobertura | 100.0 % | 50.0 % | 75.0 % |" in texto
    assert "| 3 | Copa América 2024 | 4 | 5 | 25.0 % | 50.0 % |" in texto


def test_evaluar_observador_pasa_la_rejilla_de_xt(monkeypatch):
    vistas = []

    class ObservadorEspia:
        def __init__(self, rejilla=None, xt_por_evento=None):
            vistas.append(rejilla)

        def procesar(self, evento):
            return []

    monkeypatch.setattr(evaluacion, "Observador", ObservadorEspia)
    rejilla = np.zeros((12, 8))
    import pandas as pd

    eventos = pd.DataFrame(
        [{"period": 1, "minute": 1, "second": 0, "index": 1, "tipo": "Pass", "team": "A"}]
    )

    evaluar_observador(eventos, [{"minuto": 10, "tipo": "gol"}], rejilla=rejilla)
    evaluar_observador(eventos, [{"minuto": 10, "tipo": "gol"}])

    assert vistas[0] is rejilla
    assert vistas[1] is None


def test_con_rejilla_se_mide_la_amenaza_sostenida(json_eventos):
    """Con una rejilla de xT el Observador puede avisar de `amenaza_sostenida`."""
    eventos = eventos_silver(json_eventos)
    rejilla = np.fromfunction(lambda c, f: c / 11, (12, 8))  # sube hacia la portería rival
    momentos_ = [{"minuto": 1, "tipo": "amenaza_sostenida"}]

    con = evaluar_observador(eventos, momentos_, rejilla=rejilla)
    sin = evaluar_observador(eventos, momentos_)

    assert sin["alertas"] == 0
    assert "amenaza_sostenida" in con["tipos"]
    assert con["alertas"] > 0


# --- Borrador de un partido de la Copa América ---


def test_el_borrador_de_la_final_de_la_copa_lleva_su_torneo(json_eventos, monkeypatch, tmp_path):
    script = cargar_script()
    eventos = eventos_silver(json_eventos)
    datos = tmp_path / "datos"
    destino = ruta_bronze(datos, "partidos", "223_282")
    destino.parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "partidos_223_282.json", destino)
    monkeypatch.setenv("PIZARRA_DATOS", str(datos))
    monkeypatch.setattr(script, "MOMENTOS", tmp_path / "momentos")
    monkeypatch.setattr(script, "leer_eventos_silver", lambda base, partido: eventos)

    script.main(["--partido", str(FINAL_COPA), "--borrador"])

    fichero = json.loads((tmp_path / "momentos" / f"{FINAL_COPA}.json").read_text(encoding="utf-8"))
    assert fichero["torneo"] == ORIGEN  # inferido de la lista de partidos de Bronze
    assert fichero["borrador"] is True
    assert fichero["momentos"] == momentos_borrador(eventos)
    assert any(m["tipo"] == "gol" for m in fichero["momentos"])


def test_el_borrador_acepta_el_torneo_por_argumento(json_eventos, monkeypatch, tmp_path):
    script = cargar_script()
    eventos = eventos_silver(json_eventos)
    monkeypatch.setenv("PIZARRA_DATOS", str(tmp_path / "sin-bronze"))
    monkeypatch.setattr(script, "MOMENTOS", tmp_path / "momentos")
    monkeypatch.setattr(script, "leer_eventos_silver", lambda base, partido: eventos)

    script.main(["--partido", str(FINAL_COPA), "--borrador", "--torneo", ORIGEN])

    fichero = json.loads((tmp_path / "momentos" / f"{FINAL_COPA}.json").read_text(encoding="utf-8"))
    assert fichero["torneo"] == ORIGEN


def test_el_borrador_sin_dato_de_torneo_es_de_la_euro(json_eventos, monkeypatch, tmp_path):
    script = cargar_script()
    eventos = eventos_silver(json_eventos)
    monkeypatch.setenv("PIZARRA_DATOS", str(tmp_path / "sin-bronze"))
    monkeypatch.setattr(script, "MOMENTOS", tmp_path / "momentos")
    monkeypatch.setattr(script, "leer_eventos_silver", lambda base, partido: eventos)

    script.main(["--partido", str(FINAL_COPA), "--borrador"])

    fichero = json.loads((tmp_path / "momentos" / f"{FINAL_COPA}.json").read_text(encoding="utf-8"))
    assert fichero["torneo"] == "euro2024"
