"""Adaptador de Wyscout a eventos de StatsBomb, con la fixture sintética de `tests/fixtures/wyscout_partido/`."""

import json
import logging
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

from pizarra.consultas import Consultas
from pizarra.gold import metricas, modelo
from pizarra.ingesta import silver, subida
from pizarra.ingesta.adaptadores.wyscout import DESPLAZAMIENTO_IDS as D, adaptar_partido

CARPETA = Path(__file__).parent / "fixtures" / "wyscout_partido"


def _leer(nombre):
    return json.loads((CARPETA / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def adaptado():
    return adaptar_partido(
        _leer("eventos.json"), _leer("partido.json"), _leer("jugadores.json")
    )


@pytest.fixture(scope="module")
def por_id(adaptado):
    eventos, _, _ = adaptado
    return {evento["id"]: evento for evento in eventos}


def test_las_coordenadas_pasan_al_campo_de_120_por_80(por_id):
    pase = por_id["wyscout-9001"]
    assert pase["location"] == [60.0, 40.0]  # (50, 50) % de 120 x 80
    assert pase["pass"]["end_location"] == [72.0, 32.0]  # (60, 40) %
    assert por_id["wyscout-9007"]["location"] == [120.0, 0.0]  # el córner, en la esquina


def test_el_pase_impreciso_sale_incompleto_y_el_preciso_no(por_id):
    assert por_id["wyscout-9002"]["pass"]["outcome"]["name"] == "Incomplete"
    assert "outcome" not in por_id["wyscout-9001"]["pass"]


def test_el_receptor_es_el_jugador_del_siguiente_evento_del_equipo(por_id):
    def receptor(id_):
        id_jugador = por_id[id_]["pass"].get("recipient", {}).get("id")
        return id_jugador - D if id_jugador is not None else None

    assert receptor("wyscout-9001") == 109
    assert receptor("wyscout-9004") == 111  # a los 3 s, el tiro
    assert receptor("wyscout-9017") == 109  # justo a los 5 s: entra
    assert receptor("wyscout-9012") == 206  # los eventos del rival no cuentan
    assert receptor("wyscout-9022") == 110
    assert receptor("wyscout-9028") == 108  # el que entra en el cambio


def test_sin_receptor_si_el_pase_falla_si_pasan_mas_de_5_segundos_o_si_es_el_mismo_jugador(por_id):
    for id_ in ("wyscout-9002", "wyscout-9011", "wyscout-9029", "wyscout-9023"):
        assert "recipient" not in por_id[id_]["pass"], id_


def test_el_gol_sale_como_gol_y_los_tiros_sin_xg(por_id):
    resultados = {
        id_: por_id[id_]["shot"]["outcome"]["name"]
        for id_ in ("wyscout-9005", "wyscout-9008", "wyscout-9021")
    }
    assert resultados == {
        "wyscout-9005": "Goal",
        "wyscout-9008": "Off T",
        "wyscout-9021": "Saved",
    }
    tiros = [e for e in por_id.values() if e["type"]["name"] == "Shot"]
    assert len(tiros) == 5
    assert all("statsbomb_xg" not in tiro["shot"] for tiro in tiros)


def test_los_saques_son_pases_con_su_tipo_de_jugada(por_id):
    jugadas = {
        id_: por_id[id_]["pass"]["type"]["name"]
        for id_ in ("wyscout-9007", "wyscout-9016", "wyscout-9032")
    }
    assert jugadas == {
        "wyscout-9007": "Corner",
        "wyscout-9016": "Free Kick",
        "wyscout-9032": "Throw-in",
    }
    assert por_id["wyscout-9007"]["play_pattern"]["name"] == "From Corner"
    assert por_id["wyscout-9033"]["shot"]["type"]["name"] == "Free Kick"


def test_las_acciones_defensivas_y_las_faltas(por_id):
    assert por_id["wyscout-9003"]["type"]["name"] == "Duel"
    assert por_id["wyscout-9003"]["duel"]["type"]["name"] == "Tackle"
    assert por_id["wyscout-9010"]["type"]["name"] == "Clearance"
    assert por_id["wyscout-9014"]["type"]["name"] == "Interception"
    assert por_id["wyscout-9015"]["type"]["name"] == "Foul Committed"
    assert por_id["wyscout-9015"]["foul_committed"]["card"]["name"] == "Yellow Card"
    assert "foul_committed" not in por_id["wyscout-9031"]


def test_los_eventos_no_usados_se_descartan_y_se_cuentan(adaptado, por_id, caplog):
    _, _, descartados = adaptado
    for id_ in (9006, 9009, 9018, 9019, 9020, 9026):
        assert f"wyscout-{id_}" not in por_id
    assert descartados == {
        "Interruption / Ball out of the field": 1,
        "Save attempt / Save": 1,
        "Duel / Air duel": 1,
        "Duel / Ground defending duel": 1,  # el perdido
        "Offside / ": 1,
        "Pass: posición ausente o fuera del campo": 1,
    }
    with caplog.at_level(logging.INFO, logger="pizarra.ingesta.adaptadores.wyscout"):
        adaptar_partido(_leer("eventos.json"), _leer("partido.json"), _leer("jugadores.json"))
    assert "6 descartados" in caplog.text and "Save attempt / Save (1)" in caplog.text


def test_titulares_formacion_y_cambios(adaptado):
    eventos, alineaciones, _ = adaptado
    onces = [e for e in eventos if e["type"]["name"] == "Starting XI"]
    assert [e["team"]["name"] for e in onces] == ["Alfa", "Beta"]  # el local primero
    assert [e["tactics"]["formation"] for e in onces] == [442, 433]
    assert all(len(e["tactics"]["lineup"]) == 11 for e in onces)
    assert onces[0]["tactics"]["lineup"][0]["player"] == {"id": D + 101, "name": "Aitor Portero"}

    cambios = [e for e in eventos if e["type"]["name"] == "Substitution"]
    assert [(c["team"]["name"], c["player"]["id"], c["substitution"]["replacement"]["id"]) for c in cambios] == [
        ("Alfa", D + 111, D + 112),
        ("Beta", D + 210, D + 212),
    ]
    assert [(c["period"], c["minute"]) for c in cambios] == [(2, 60), (2, 70)]
    assert [a["team_name"] for a in alineaciones] == ["Alfa", "Beta"]
    assert len(alineaciones[0]["lineup"]) == 12  # once y banquillo


def test_los_eventos_van_en_orden_con_minutos_acumulados(adaptado):
    eventos, _, _ = adaptado
    assert [e["index"] for e in eventos] == list(range(1, len(eventos) + 1))
    orden = [(e["period"], e["minute"], e["second"]) for e in eventos[2:]]
    assert orden == sorted(orden)
    segunda = next(e for e in eventos if e["id"] == "wyscout-9028")
    assert (segunda["period"], segunda["minute"], segunda["second"]) == (2, 60, 50)  # 950 s


def test_sin_alineacion_falla_en_claro():
    partido = _leer("partido.json")
    partido["teamsData"]["1001"]["formation"]["lineup"] = []
    with pytest.raises(ValueError, match="alineación"):
        adaptar_partido(_leer("eventos.json"), partido, _leer("jugadores.json"))


def test_los_nombres_de_equipo_se_pueden_dar(adaptado):
    eventos, _, _ = adaptar_partido(
        _leer("eventos.json"),
        _leer("partido.json"),
        _leer("jugadores.json"),
        equipos={1001: "Real Alfa", "2002": "Beta CF"},
    )
    assert {e["team"]["name"] for e in eventos} == {"Real Alfa", "Beta CF"}


def test_el_silver_acepta_lo_adaptado(adaptado):
    eventos, _, _ = adaptado
    tabla = silver.eventos_silver(eventos)
    assert len(tabla) == len(eventos)
    assert "shot_statsbomb_xg" not in tabla


def test_de_punta_a_punta_pasa_por_ingerir_subido_y_salen_metricas(adaptado):
    eventos, alineaciones, _ = adaptado
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    try:
        partido_id = subida.ingerir_subido(
            engine,
            eventos,
            alineaciones,
            {"local": "Alfa", "visitante": "Beta", "fecha": "2018-03-18"},
        )
        with modelo.preparar_engine(engine).connect() as conexion:
            partido = conexion.execute(
                select(modelo.partido).where(modelo.partido.c.id == partido_id)
            ).one()
            por_equipo = {
                fila.seleccion_id: fila
                for fila in conexion.execute(
                    select(metricas.metrica_partido).where(
                        metricas.metrica_partido.c.partido_id == partido_id
                    )
                )
            }
            tramos = conexion.execute(
                select(func.count()).select_from(metricas.metrica_tramo)
            ).scalar()
            con_xg = conexion.execute(
                select(func.count())
                .select_from(modelo.evento)
                .where(modelo.evento.c.xg.isnot(None))
            ).scalar()
            tiros = conexion.execute(
                select(func.count())
                .select_from(modelo.evento)
                .where(modelo.evento.c.tipo == "Shot")
            ).scalar()
            aristas = conexion.execute(
                select(func.count()).select_from(metricas.red_pases_arista)
            ).scalar()
        jugadores = Consultas(engine).estadisticas_jugadores(partido_id)["datos"]
    finally:
        engine.dispose()

    # Sin xG en los datos de origen: nulo para quien tiró, no un 0.
    assert any(j["tiros"] for j in jugadores)
    assert all(j["xg"] is None for j in jugadores if j["tiros"])

    assert (partido.goles_local, partido.goles_visitante) == (1, 0)
    assert {fila.formacion_inicial for fila in por_equipo.values()} == {"4-4-2", "4-3-3"}
    assert all(fila.ppda is not None and fila.ppda > 0 for fila in por_equipo.values())
    assert all(fila.altura_recuperacion is None for fila in por_equipo.values())  # sin Ball Recovery
    assert tramos > 0 and aristas > 0
    assert tiros == 5 and con_xg == 0  # el pipeline tolera los tiros sin xG


def test_los_ids_de_wyscout_van_a_un_rango_propio(adaptado):
    eventos, alineaciones, _ = adaptado

    equipos = {e["team"]["id"] for e in eventos}
    assert equipos and all(id_ > D for id_ in equipos)
    assert all(a["team_id"] > D for a in alineaciones)
    assert all(j["player_id"] > D for a in alineaciones for j in a["lineup"])


def test_un_gol_en_propia_puerta_cuenta_para_el_rival():
    eventos_wy = _leer("eventos.json")
    propia = {**eventos_wy[0], "id": 99999, "eventName": "Others on the ball",
              "subEventName": "Touch", "tags": [{"id": 102}]}
    eventos, _, _ = adaptar_partido(
        [*eventos_wy, propia], _leer("partido.json"), _leer("jugadores.json")
    )

    contra = [e for e in eventos if e["type"]["name"] == "Own Goal Against"]
    a_favor = [e for e in eventos if e["type"]["name"] == "Own Goal For"]
    assert len(contra) == len(a_favor) == 1
    assert contra[0]["team"]["id"] != a_favor[0]["team"]["id"]
    assert contra[0]["team"]["id"] == propia["teamId"] + D


@pytest.mark.parametrize("etiqueta", ["Alfa - Beta, 1-0", "Alfa - Beta, 4 - 2"])
def test_los_nombres_salen_de_la_etiqueta_con_o_sin_espacios_en_el_marcador(etiqueta):
    # El dataset público de Wyscout escribe «France - Croatia, 4 - 2».
    partido = {**_leer("partido.json"), "label": etiqueta}
    _, alineaciones, _ = adaptar_partido(_leer("eventos.json"), partido, _leer("jugadores.json"))
    assert [a["team_name"] for a in alineaciones] == ["Alfa", "Beta"]


def test_los_nombres_con_escapes_sin_resolver_se_leen_bien():
    # El dataset público escribe «Ivan Peri\u0161i\u0107» con la barra literal.
    jugadores = _leer("jugadores.json")
    jugadores[0] = {**jugadores[0], "firstName": "Ivan", "lastName": "Peri\\u0161i\\u0107"}
    partido = {**_leer("partido.json"), "label": "Alfa - Cro\\u00e1cia, 1-0"}
    eventos, alineaciones, _ = adaptar_partido(_leer("eventos.json"), partido, jugadores)
    nombres = {j["player_name"] for a in alineaciones for j in a["lineup"]}
    assert "Ivan Perišić" in nombres
    assert alineaciones[1]["team_name"] == "Croácia"
