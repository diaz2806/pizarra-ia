"""Adaptador de API-Football a eventos de StatsBomb, con las respuestas de `tests/fixtures/api_football/`."""

import copy
import json
from pathlib import Path

import pytest

from pizarra.ingesta.adaptadores.api_football import DESPLAZAMIENTO_IDS as D, adaptar_partido
from pizarra.ingesta.pipeline import silver_de_eventos

CARPETA = Path(__file__).parent / "fixtures" / "api_football"


def _respuesta(fichero):
    return json.loads(fichero.read_text(encoding="utf-8"))["response"][0]


@pytest.fixture(scope="module")
def final():
    return _respuesta(CARPETA / "fixture_1557527_FT.json")


@pytest.fixture(scope="module")
def adaptado(final):
    return adaptar_partido(final)


def _evento(id_equipo, id_jugador, elapsed, tipo, detalle, extra=None, nombre="Jugador", asiste=None):
    return {
        "time": {"elapsed": elapsed, "extra": extra},
        "team": {"id": id_equipo, "name": "Equipo"},
        "player": {"id": id_jugador, "name": nombre},
        "assist": asiste or {"id": None, "name": None},
        "type": tipo,
        "detail": detalle,
        "comments": None,
    }


def _con_eventos(final, *eventos):
    r = copy.deepcopy(final)
    r["events"] = list(eventos)
    return r


def test_todas_las_respuestas_grabadas_pasan_el_esquema_de_silver():
    ficheros = sorted(CARPETA.glob("*.json"))
    assert ficheros
    for fichero in ficheros:
        eventos, _, _ = adaptar_partido(_respuesta(fichero))
        silver, alineacion, _ = silver_de_eventos(eventos)
        assert len(silver) == len(eventos)
        assert len(alineacion) == 22


def test_los_ids_de_evento_son_deterministas_y_unicos(final, adaptado):
    eventos, _, _ = adaptado
    ids = [e["id"] for e in eventos]
    assert len(set(ids)) == len(ids)
    assert all(i.startswith("af-1557527-") for i in ids)
    assert [e["id"] for e in adaptar_partido(final)[0]] == ids


def test_gol_normal_es_un_tiro_con_resultado_gol_y_sin_coordenadas(adaptado):
    gol = next(e for e in adaptado[0] if e["type"]["name"] == "Shot")
    assert gol["shot"]["outcome"]["name"] == "Goal"
    assert "type" not in gol["shot"]
    assert (gol["team"]["id"], gol["player"]["id"]) == (66 + D, 283058 + D)
    assert gol["minute"] == 16 and gol["period"] == 1
    assert "location" not in gol


def test_autogol_da_own_goal_for_al_beneficiado_y_against_al_equipo_del_jugador(adaptado):
    eventos = adaptado[0]
    a_favor = next(e for e in eventos if e["type"]["name"] == "Own Goal For")
    contra = next(e for e in eventos if e["type"]["name"] == "Own Goal Against")
    assert a_favor["team"]["id"] == 66 + D  # Aston Villa, el beneficiado
    assert contra["team"]["id"] == 63 + D  # Leeds, el equipo de Gruev
    assert contra["player"]["id"] == 129142 + D
    assert a_favor["id"] != contra["id"]


def test_penalti_marcado_y_fallado(final):
    r = _con_eventos(
        final,
        _evento(66, 283058, 40, "Goal", "Penalty"),
        _evento(63, 19329, 50, "Goal", "Missed Penalty"),
    )
    marcado, fallado = adaptar_partido(r)[0][2:]
    assert marcado["shot"]["type"]["name"] == "Penalty"
    assert marcado["shot"]["outcome"]["name"] == "Goal"
    assert fallado["shot"]["type"]["name"] == "Penalty"
    assert fallado["shot"]["outcome"]["name"] == "Missed"
    silver, _, _ = silver_de_eventos(adaptar_partido(r)[0])
    assert list(silver["shot_outcome"].dropna()) == ["Goal", "Missed"]


def test_penalti_de_la_tanda_va_a_la_parte_5(final):
    penalti = _evento(66, 283058, 120, "Goal", "Penalty")
    penalti["comments"] = "Penalty Shootout"
    assert adaptar_partido(_con_eventos(final, penalti))[0][2]["period"] == 5


def test_roja_segunda_amarilla_y_amarilla(final):
    r = _con_eventos(
        final,
        _evento(66, 1904, 30, "Card", "Red Card"),
        _evento(63, 162465, 55, "Card", "Second Yellow card"),
        _evento(63, 48389, 60, "Card", "Yellow Card"),
    )
    eventos, _, descartados = adaptar_partido(r)
    tarjetas = [e["bad_behaviour"]["card"]["name"] for e in eventos[2:]]
    assert tarjetas == ["Red Card", "Second Yellow", "Yellow Card"]
    assert not descartados
    silver, _, _ = silver_de_eventos(eventos)
    assert list(silver["bad_behaviour_card"].dropna()) == tarjetas


def test_cambio_player_sale_y_assist_entra(adaptado):
    cambio = next(e for e in adaptado[0] if e["type"]["name"] == "Substitution")
    assert cambio["player"]["name"] == "Ilia Gruev"  # sale
    assert cambio["substitution"]["replacement"]["name"] == "Noah Okafor"  # entra
    assert cambio["team"]["id"] == 63 + D
    assert cambio["minute"] == 62 and cambio["period"] == 2


def test_el_descuento_suma_al_minuto_y_se_queda_en_su_parte(adaptado):
    ultimo = adaptado[0][-1]
    assert (ultimo["minute"], ultimo["period"]) == (92, 2)


def test_alineacion_con_formacion_dorsal_y_posicion(adaptado):
    eventos, alineaciones, _ = adaptado
    xi = [e for e in eventos if e["type"]["name"] == "Starting XI"]
    assert [e["team"]["name"] for e in xi] == ["Aston Villa", "Leeds"]
    assert xi[0]["tactics"]["formation"] == 4231
    portero = xi[0]["tactics"]["lineup"][0]
    assert portero["jersey_number"] == 1
    assert portero["position"]["name"] == "Goalkeeper"
    assert portero["player"]["id"] == 199578 + D
    villa = alineaciones[0]
    assert villa["team_id"] == 66 + D and len(villa["lineup"]) > 11


def test_lo_que_no_tiene_equivalente_se_descarta_y_se_cuenta(final):
    r = _con_eventos(final, _evento(66, 1, 30, "Var", "Goal cancelled"))
    eventos, _, descartados = adaptar_partido(r)
    assert len(eventos) == 2  # solo los dos once
    assert descartados == {"Var / Goal cancelled": 1}


def test_sin_alineacion_falla_con_un_mensaje_claro(final):
    r = copy.deepcopy(final)
    r["lineups"] = []
    with pytest.raises(ValueError, match="alineación"):
        adaptar_partido(r)
