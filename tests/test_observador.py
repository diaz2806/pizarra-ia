"""Observador con la final de la Euro 2024 y casos mínimos."""

import json
from itertools import count
from pathlib import Path

import pytest

from pizarra.agentes import Observador
from pizarra.ingesta.silver import eventos_silver
from pizarra.replay import ReplaySource

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"

_ids = count()


@pytest.fixture(scope="module")
def final():
    eventos = eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))
    return list(ReplaySource(eventos, dormir=lambda segundos: None))


@pytest.fixture(scope="module")
def alertas(final):
    return observar(final)


def observar(eventos):
    observador = Observador()
    return [alerta for evento in eventos for alerta in observador.procesar(evento)]


def de_tipo(alertas, tipo):
    return [a for a in alertas if a.tipo == tipo]


def jugada(minute, tipo="Pass", team="Spain", second=0, period=1, **datos):
    return {
        "id": f"evento-{next(_ids)}",
        "period": period,
        "minute": minute,
        "second": second,
        "tipo": tipo,
        "team": team,
        "x": 90.0,
        "pass_outcome": None,
        **datos,
    }


def test_goles_de_la_final(alertas):
    goles = de_tipo(alertas, "gol")
    assert [(a.minuto, a.seleccion) for a in goles] == [
        (46, "Spain"),
        (72, "England"),
        (85, "Spain"),
    ]
    assert all(a.datos["evento_id"] and a.datos["jugador"] for a in goles)


def test_rachas_de_tiros_de_la_final(alertas):
    rachas = de_tipo(alertas, "racha_tiros")
    espana = [a for a in rachas if a.seleccion == "Spain" and a.minuto in (54, 55)]
    inglaterra = [a for a in rachas if a.seleccion == "England"]
    assert len(espana) == 1
    assert [a.minuto for a in inglaterra] == [89]
    for racha in espana + inglaterra:
        assert racha.datos["tiros"] == 3
        assert len(set(racha.datos["evento_ids"])) == 3
        assert racha.datos["segundos"] <= 360


def test_cambios_de_sistema_de_la_final(alertas):
    cambios = de_tipo(alertas, "cambio_sistema")
    # Los `Tactical Shift` del 69' (England) y del 89' (Spain) repiten el 4-2-3-1.
    [cambio] = cambios
    assert (cambio.minuto, cambio.segundo, cambio.seleccion) == (89, 20, "England")
    assert cambio.datos["formacion_anterior"] == "4-2-3-1"
    assert cambio.datos["formacion"] == "4-1-2-1-2"


def test_la_final_no_tiene_penaltis_expulsiones_ni_ocasiones(alertas):
    # Ningún tiro sin gol de la final llega a 0,3 de xG.
    assert {a.tipo for a in alertas} <= {
        "gol",
        "racha_tiros",
        "cambio_sistema",
        "cambio_dominio",
    }


def test_un_autogol_es_gol_de_la_seleccion_que_lo_suma():
    [alerta] = observar([jugada(10, tipo="Own Goal For", team="England")])
    assert (alerta.tipo, alerta.seleccion) == ("gol", "England")
    assert alerta.datos["autogol"] is True


def test_el_autogol_no_se_cuenta_dos_veces():
    eventos = [
        jugada(10, tipo="Own Goal Against", team="Spain"),
        jugada(10, tipo="Own Goal For", team="England"),
    ]
    assert [a.seleccion for a in observar(eventos)] == ["England"]


@pytest.mark.parametrize(
    "tipo, columna",
    [
        ("Foul Committed", "foul_committed_card"),
        ("Bad Behaviour", "bad_behaviour_card"),
    ],
)
@pytest.mark.parametrize("tarjeta", ["Red Card", "Second Yellow"])
def test_expulsion(tipo, columna, tarjeta):
    evento = jugada(30, tipo=tipo, player="Jugador", **{columna: tarjeta})
    [alerta] = observar([evento])
    assert (alerta.tipo, alerta.seleccion) == ("expulsion", "Spain")
    assert alerta.datos["jugador"] == "Jugador"
    assert alerta.datos["tarjeta"] == tarjeta


@pytest.mark.parametrize("tarjeta", ["Yellow Card", None])
def test_una_falta_sin_roja_no_es_expulsion(tarjeta):
    evento = jugada(30, tipo="Foul Committed", foul_committed_card=tarjeta)
    assert observar([evento]) == []


@pytest.mark.parametrize(
    "resultado, xg, tipos",
    [
        ("Goal", 0.78, ["gol", "penalti"]),
        ("Saved", 0.78, ["penalti", "ocasion"]),
        ("Off T", 0.2, ["penalti"]),
    ],
)
def test_penalti(resultado, xg, tipos):
    tiro = jugada(
        30,
        tipo="Shot",
        shot_type="Penalty",
        shot_outcome=resultado,
        shot_statsbomb_xg=xg,
    )
    alertas = observar([tiro])
    assert [a.tipo for a in alertas] == tipos
    [penalti] = de_tipo(alertas, "penalti")
    assert penalti.datos["resultado"] == resultado


@pytest.mark.parametrize(
    "resultado, xg, tipos",
    [
        ("Saved", 0.3, ["ocasion"]),
        ("Saved", 0.29, []),
        ("Goal", 0.9, ["gol"]),
    ],
)
def test_ocasion(resultado, xg, tipos):
    tiro = jugada(30, tipo="Shot", shot_outcome=resultado, shot_statsbomb_xg=xg)
    assert [a.tipo for a in observar([tiro])] == tipos


def tactica(minuto, formacion, tipo="Tactical Shift", team="Spain"):
    return jugada(minuto, tipo=tipo, team=team, tactics_formation=formacion)


def test_un_cambio_tactico_sin_cambio_de_dibujo_no_avisa():
    eventos = [tactica(0, 4231, tipo="Starting XI"), tactica(60, 4231)]
    assert observar(eventos) == []


def test_cada_cambio_de_dibujo_se_compara_con_el_anterior():
    eventos = [
        tactica(0, 4231, tipo="Starting XI"),
        tactica(0, 433, tipo="Starting XI", team="England"),
        tactica(50, 433),
        tactica(60, 433),
        tactica(70, 4231),
        tactica(80, 433, team="England"),
    ]
    alertas = observar(eventos)
    assert [(a.minuto, a.seleccion) for a in alertas] == [(50, "Spain"), (70, "Spain")]
    assert alertas[1].datos["formacion_anterior"] == "4-3-3"
    assert alertas[1].datos["formacion"] == "4-2-3-1"


def test_sin_formacion_anterior_no_se_afirma_un_cambio():
    assert observar([tactica(60, 433)]) == []


def test_las_alertas_de_dominio_de_la_final_cumplen_la_regla(alertas):
    for alerta in de_tipo(alertas, "cambio_dominio"):
        datos = alerta.datos
        assert datos["field_tilt"] - datos["field_tilt_anterior"] >= 25
        assert datos["pases_ultimo_tercio_total"] >= 15


def test_la_mayoria_de_eventos_no_da_alertas():
    assert Observador().procesar(jugada(0)) == []


def test_un_evento_repetido_no_repite_la_alerta():
    gol = jugada(10, tipo="Shot", shot_outcome="Goal")
    observador = Observador()
    assert [a.tipo for a in observador.procesar(gol)] == ["gol"]
    assert observador.procesar(gol) == []


def test_la_tanda_de_penaltis_no_cuenta():
    penalti = jugada(120, tipo="Shot", period=5, shot_outcome="Goal")
    assert observar([penalti]) == []


@pytest.mark.parametrize("ultimo_segundo, rachas", [(0, 1), (1, 0)])
def test_la_racha_cabe_en_seis_minutos(ultimo_segundo, rachas):
    tiros = [jugada(m, tipo="Shot") for m in (10, 13)]
    tiros.append(jugada(16, tipo="Shot", second=ultimo_segundo))
    assert len(observar(tiros)) == rachas


def test_un_tiro_rival_corta_la_racha():
    selecciones = ["Spain", "Spain", "England", "Spain"]
    tiros = [jugada(10, tipo="Shot", team=s) for s in selecciones]
    assert observar(tiros) == []


def test_cada_tiro_cuenta_en_una_sola_racha():
    tiros = [jugada(10, tipo="Shot", second=s) for s in range(6)]
    assert [a.segundo for a in observar(tiros)] == [2, 5]


def test_el_descanso_no_cuenta_en_la_racha():
    # En el marcador el tercer tiro es "anterior" a los otros dos.
    tiros = [jugada(47, tipo="Shot"), jugada(48, tipo="Shot")]
    tiros += [jugada(45, tipo="Shot", period=2)]
    [racha] = observar(tiros)
    assert racha.datos["segundos"] == 60


def pases(minuto, team, cuantos, **datos):
    return [jugada(minuto, team=team, **datos) for _ in range(cuantos)]


def partido_que_cambia(pases_despues=15):
    """Inglaterra domina los 10 primeros minutos y España los 10 siguientes."""
    eventos = [jugada(0, tipo="Half Start")]
    eventos += pases(5, "England", 10)
    eventos += pases(15, "Spain", pases_despues)
    eventos.append(jugada(20, tipo="Half End"))
    return eventos


def test_cambio_de_dominio():
    [alerta] = observar(partido_que_cambia())
    assert (alerta.tipo, alerta.seleccion, alerta.minuto) == (
        "cambio_dominio",
        "Spain",
        20,
    )
    assert alerta.datos == {
        "field_tilt": 100,
        "field_tilt_anterior": 0,
        "pases_ultimo_tercio": 15,
        "pases_ultimo_tercio_total": 15,
        "pases_ultimo_tercio_anterior": 0,
        "pases_ultimo_tercio_total_anterior": 10,
    }


def test_sin_pases_suficientes_no_hay_cambio_de_dominio():
    assert observar(partido_que_cambia(pases_despues=14)) == []


@pytest.mark.parametrize("datos", [{"x": 79.9}, {"pass_outcome": "Incomplete"}])
def test_solo_cuentan_los_pases_completados_en_el_ultimo_tercio(datos):
    eventos = [jugada(0, tipo="Half Start")]
    eventos += pases(5, "England", 10)
    eventos += pases(15, "Spain", 15, **datos)
    eventos.append(jugada(20, tipo="Half End"))
    assert observar(eventos) == []


def test_una_alerta_de_dominio_cada_diez_minutos_por_seleccion():
    eventos = partido_que_cambia()
    # La condición se sigue cumpliendo justo después de avisar.
    eventos.append(jugada(20, tipo="Half End", second=30))
    assert len(observar(eventos)) == 1
