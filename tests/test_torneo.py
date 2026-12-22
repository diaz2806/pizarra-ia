"""«La Euro en datos»: ranking y goleadores del torneo.

Gold de prueba: la final de verdad (España-Inglaterra) y una semifinal inventada
(España-Francia) con las filas justas para comprobar cada regla, más una selección
que no ha jugado. SQLite en memoria, sin red.
"""

import datetime
import json
import shutil

import pytest
from sqlalchemy import create_engine

from pizarra.consultas import Consultas
from pizarra.gold import metricas, modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from tests.test_consultas import FINAL, FIXTURES

SEMI = 9100
FRANCIA, GEORGIA = 9001, 9002
# Jugadores inventados de la semifinal.
DELANTERO_ESPANA, DELANTERO_FRANCIA, DEFENSA_FRANCIA = 9201, 9301, 9302


@pytest.fixture(scope="module")
def consultas(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    consultas = Consultas(engine)
    _anadir_semifinal(consultas)
    yield consultas
    engine.dispose()


def _anadir_semifinal(consultas):
    espana = consultas._seleccion_id("Spain")
    contador = iter(range(1, 1000))

    def evento(seleccion, jugador, tipo, periodo=1, minuto=10, **resto):
        indice = next(contador)
        return {
            "id": f"semi-{indice}",
            "partido_id": SEMI,
            "indice": indice,
            "periodo": periodo,
            "minuto": minuto,
            "segundo": 0,
            "tipo": tipo,
            "seleccion_id": seleccion,
            "jugador_id": jugador,
            **resto,
        }

    eventos = [
        # España: un gol de 0,3 de xG, un tiro fallado y el penalti de la tanda (no cuenta).
        evento(espana, DELANTERO_ESPANA, "Shot", xg=0.3, resultado="Goal"),
        evento(espana, DELANTERO_ESPANA, "Shot", xg=0.1, resultado="Off T", minuto=30),
        evento(espana, DELANTERO_ESPANA, "Shot", periodo=5, xg=0.8, resultado="Goal"),
        # Francia mete el gol en propia puerta: es un gol de España (`Own Goal For`).
        evento(FRANCIA, DEFENSA_FRANCIA, "Own Goal Against", periodo=2, minuto=60),
        evento(espana, None, "Own Goal For", periodo=2, minuto=60),
        evento(FRANCIA, DEFENSA_FRANCIA, "Shot", periodo=2, xg=0.05, resultado="Blocked"),
        evento(FRANCIA, DELANTERO_FRANCIA, "Shot", periodo=2, xg=0.2, resultado="Goal"),
        evento(FRANCIA, DELANTERO_FRANCIA, "Shot", periodo=5, xg=0.8, resultado="Goal"),
        # Pases: España 1 de 2 (uno al último tercio); Francia 1 de 1 (también).
        evento(espana, DELANTERO_ESPANA, "Pass", x=85.0),
        evento(espana, DELANTERO_ESPANA, "Pass", x=40.0, resultado="Incomplete"),
        evento(FRANCIA, DELANTERO_FRANCIA, "Pass", x=90.0),
    ]
    with consultas.engine.begin() as conexion:
        conexion.execute(
            modelo.seleccion.insert(),
            [
                {"id": FRANCIA, "nombre": "France"},
                {"id": GEORGIA, "nombre": "Georgia"},
            ],
        )
        conexion.execute(
            modelo.jugador.insert(),
            [
                {"id": DELANTERO_ESPANA, "nombre": "Delantero Uno", "apodo": None, "seleccion_id": espana},
                {"id": DELANTERO_FRANCIA, "nombre": "Delantero Dos", "apodo": None, "seleccion_id": FRANCIA},
                {"id": DEFENSA_FRANCIA, "nombre": "Defensa Tres", "apodo": None, "seleccion_id": FRANCIA},
            ],
        )
        conexion.execute(
            modelo.partido.insert(),
            [
                {
                    "id": SEMI,
                    "fecha": datetime.date(2024, 7, 9),
                    "fase": "Semi-finals",
                    "local_id": espana,
                    "visitante_id": FRANCIA,
                    "goles_local": 2,
                    "goles_visitante": 1,
                }
            ],
        )
        conexion.execute(modelo.evento.insert(), [{**_vacio(), **e} for e in eventos])
        conexion.execute(
            modelo.alineacion.insert(),
            [
                {
                    "partido_id": SEMI,
                    "jugador_id": DELANTERO_ESPANA,
                    "seleccion_id": espana,
                    "formacion": 4231,
                    "posicion": "Center Forward",
                    "dorsal": 9,
                }
            ],
        )
        conexion.execute(
            metricas.metrica_partido.insert(),
            [
                {"partido_id": SEMI, "seleccion_id": espana, "ppda": 8.0, "altura_recuperacion": 40.0, "formacion_inicial": "4-3-3"},
                {"partido_id": SEMI, "seleccion_id": FRANCIA, "ppda": None, "altura_recuperacion": 38.0, "formacion_inicial": "4-3-3"},
            ],
        )


def _vacio():
    return {
        columna.name: None
        for columna in modelo.evento.columns
    }


def _por_seleccion(respuesta):
    return {fila["seleccion"]: fila for fila in respuesta["datos"]}


def test_los_goles_de_espana_suman_el_gol_en_propia_y_no_la_tanda(consultas):
    espana = _por_seleccion(consultas.ranking_torneo())["Spain"]

    # Final: 2 goles. Semifinal: 1 gol de juego + 1 en propia puerta; la tanda no cuenta.
    assert espana["goles"] == 2 + 2
    assert espana["partidos"] == 2


def test_el_ranking_cuadra_con_resumen_partido_sumado_a_mano(consultas):
    ranking = _por_seleccion(consultas.ranking_torneo())
    partidos = [p["id"] for p in consultas.listar_partidos()["datos"]]
    assert set(partidos) == {FINAL, SEMI}

    for nombre, fila in ranking.items():
        resumenes = []
        for partido in partidos:
            resumenes += [
                r for r in consultas.resumen_partido(partido)["datos"] if r["seleccion"] == nombre
            ]
        jugados = len(resumenes)
        assert fila["partidos"] == jugados
        if not jugados:
            continue
        assert fila["goles"] == sum(r["goles"] for r in resumenes)
        assert fila["xg_por_partido"] == round(sum(r["xg"] for r in resumenes) / jugados, 2)
        assert fila["tiros_por_partido"] == round(sum(r["tiros"] for r in resumenes) / jugados, 1)
        assert fila["acierto_pase"] == round(
            100 * sum(r["pases_completados"] for r in resumenes) / sum(r["pases"] for r in resumenes), 1
        )
        tilts = [r["field_tilt"] for r in resumenes]
        assert fila["field_tilt"] == round(sum(tilts) / jugados, 1)

    # Contado a mano en la semifinal: tiros, pases y field tilt (1 pase al último tercio cada una).
    semi = {r["seleccion"]: r for r in consultas.resumen_partido(SEMI)["datos"]}
    assert (semi["Spain"]["tiros"], semi["France"]["tiros"]) == (2, 2)
    assert (semi["Spain"]["pases"], semi["Spain"]["pases_completados"]) == (2, 1)
    assert semi["Spain"]["field_tilt"] == semi["France"]["field_tilt"] == 50.0
    assert ranking["France"]["acierto_pase"] == 100.0


def test_la_ppda_media_ignora_los_partidos_sin_ppda(consultas):
    ranking = _por_seleccion(consultas.ranking_torneo())
    de_la_final = {
        f["seleccion"]: f["ppda"] for f in consultas.metricas_partido(FINAL)["datos"]
    }

    assert ranking["Spain"]["ppda"] == round((de_la_final["Spain"] + 8.0) / 2, 2)
    # Francia solo tiene la semifinal y sin PPDA: nulo, no cero.
    assert ranking["France"]["ppda"] is None


def test_una_seleccion_sin_partidos_sale_a_cero_sin_dividir(consultas):
    georgia = _por_seleccion(consultas.ranking_torneo())["Georgia"]

    assert georgia["partidos"] == georgia["goles"] == 0
    for campo in ("xg_por_partido", "tiros_por_partido", "ppda", "field_tilt", "acierto_pase"):
        assert georgia[campo] is None


def test_el_ranking_va_de_mas_a_menos_goles_y_trae_su_fuente(consultas):
    respuesta = consultas.ranking_torneo()
    goles = [f["goles"] for f in respuesta["datos"]]

    assert goles == sorted(goles, reverse=True)
    assert respuesta["datos"][0]["seleccion"] == "Spain"
    assert "gold.evento" in respuesta["fuente"]["tabla"]
    assert "gold.metrica_partido" in respuesta["fuente"]["tabla"]
    json.dumps(respuesta)


def test_los_goleadores_excluyen_la_tanda_y_la_propia_puerta(consultas):
    respuesta = consultas.goleadores_torneo()
    goleadores = {g["jugador"]: g for g in respuesta["datos"]}

    # Los tres de la final y los dos de la semifinal; el defensa que marcó en su puerta no sale.
    assert len(goleadores) == 5
    assert "Defensa Tres" not in goleadores
    assert {g["goles"] for g in goleadores.values()} == {1}
    # La tanda de penaltis (0,8 de xG y un gol) no suma ni goles ni xG.
    assert goleadores["Delantero Uno"]["xg"] == 0.4  # 0,3 + 0,1 del tiro fallado
    assert goleadores["Delantero Dos"]["xg"] == 0.2
    assert goleadores["Delantero Uno"]["seleccion"] == "Spain"
    assert goleadores["Delantero Uno"]["tiros"] == 2
    assert respuesta["fuente"]["tabla"].startswith("gold.evento")
    json.dumps(respuesta)


def test_goleadores_con_dorsal_cuando_lo_hay_y_orden_por_xg(consultas):
    datos = consultas.goleadores_torneo()["datos"]
    por_nombre = {g["jugador"]: g for g in datos}

    assert por_nombre["Delantero Uno"]["dorsal"] == 9
    assert por_nombre["Delantero Dos"]["dorsal"] is None
    # Con los mismos goles, primero el de más xG.
    xg = [g["xg"] for g in datos]
    assert xg == sorted(xg, reverse=True)
    # Los de la final salen con el dorsal de su alineación.
    assert any(isinstance(g["dorsal"], int) for g in datos if g["seleccion"] == "England")


def test_el_limite_de_goleadores(consultas):
    assert len(consultas.goleadores_torneo(limite=2)["datos"]) == 2
    assert consultas.goleadores_torneo(limite=0)["datos"] == []
    assert consultas.goleadores_torneo(limite=2)["fuente"]["filtros"] == {"limite": 2}
