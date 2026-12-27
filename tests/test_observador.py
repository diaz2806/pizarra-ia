"""Observador con la final de la Euro 2024 y casos mínimos."""

import json
from itertools import count
from pathlib import Path

import numpy as np
import pytest

from pizarra.agentes import Observador
from pizarra.agentes.observador import XT_AMENAZA, xt_de_eventos
from pizarra.metricas.xt import COLUMNAS, FILAS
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


# --- amenaza_sostenida (ADR 0008) ---

# Rejilla de juguete: el valor de una zona crece 0,01 por columna.
REJILLA = np.tile(np.arange(COLUMNAS)[:, None] * 0.01, (1, FILAS))

# Veces que salta la regla en la final con `XT_AMENAZA` (ver el ADR 0008).
AMENAZAS_EN_LA_FINAL = 5


def avance(minuto, team="Spain", second=0, **datos):
    """Pase completado de la columna 6 a la 10: xT de 0,04 con `REJILLA`."""
    return jugada(
        minuto, team=team, second=second, x=60.0, y=40.0, fin_x=100.0, fin_y=40.0, **datos
    )


def observar_amenaza(eventos):
    observador = Observador(REJILLA)
    return de_tipo(
        [a for e in eventos for a in observador.procesar(e)], "amenaza_sostenida"
    )


def test_amenaza_sostenida_salta_por_encima_del_umbral():
    # 8 avances x 0,04 = 0,32 > 0,30 en menos de 5 minutos.
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [avance(minuto, second=s) for minuto in range(1, 5) for s in (0, 30)]
    [alerta] = observar_amenaza(eventos)
    assert (alerta.seleccion, alerta.minuto) == ("Spain", 4)
    assert alerta.datos["xt"] == pytest.approx(0.32)
    assert alerta.datos["acciones"] == 8
    assert (alerta.datos["desde_minuto"], alerta.datos["hasta_minuto"]) == (1, 4)
    assert "0.32" in alerta.descripcion


def test_amenaza_sostenida_no_salta_por_debajo_del_umbral():
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [avance(minuto, second=s) for minuto in range(1, 5) for s in (0, 30)][:7]  # 0,28
    assert observar_amenaza(eventos) == []


def test_amenaza_sostenida_fuera_de_la_ventana_no_se_suma():
    # Ocho avances, pero separados de modo que nunca caben en 5 minutos.
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [avance(minuto) for minuto in range(1, 17, 2)]
    assert observar_amenaza(eventos) == []


def test_amenaza_sostenida_no_se_repite_dentro_de_la_ventana():
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [avance(1, second=segundo) for segundo in range(20)]  # 0,80
    eventos += [avance(2, second=segundo) for segundo in range(20)]
    assert len(observar_amenaza(eventos)) == 1


def test_amenaza_sostenida_solo_cuenta_lo_que_genera_xt_y_por_seleccion():
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [avance(1, pass_outcome="Incomplete") for _ in range(20)]
    eventos += [jugada(1, x=100.0, y=40.0, fin_x=60.0, fin_y=40.0) for _ in range(20)]
    # Cada selección, por separado, se queda por debajo del umbral.
    eventos += [avance(2, team="Spain") for _ in range(7)]
    eventos += [avance(2, team="France") for _ in range(7)]
    assert observar_amenaza(eventos) == []


def test_amenaza_sostenida_cuenta_las_conducciones():
    eventos = [jugada(0, tipo="Half Start")]
    eventos += [
        avance(minuto, second=s, tipo="Carry") for minuto in range(1, 5) for s in (0, 30)
    ]
    assert len(observar_amenaza(eventos)) == 1


def test_sin_rejilla_no_hay_amenaza_sostenida():
    observador = Observador()
    eventos = [avance(minuto) for minuto in range(1, 20)]
    assert [a for e in eventos for a in observador.procesar(e)] == []


def test_amenaza_sostenida_en_la_final(final, alertas):
    silver = eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))
    observador = Observador(xt_por_evento=xt_de_eventos(silver))
    todas = [a for e in final for a in observador.procesar(e)]
    amenazas = de_tipo(todas, "amenaza_sostenida")
    assert len(amenazas) == AMENAZAS_EN_LA_FINAL
    for a in amenazas:
        assert a.datos["xt"] > XT_AMENAZA
        assert a.datos["desde_minuto"] <= a.datos["hasta_minuto"] <= a.minuto
    # La regla nueva no cambia las alertas que ya existían.
    assert [a for a in todas if a.tipo != "amenaza_sostenida"] == alertas


# --- Reglas sobre estadísticas del directo (T2901, ADR 0015) ---


def lectura(minuto, spain=(0, 0, 0), italy=(0, 0, 0), periodo=1, segundo=0):
    """Instantánea con (tiros, tiros a puerta, córners) acumulados de cada equipo."""

    def stats(t):
        return {"tiros": t[0], "tiros_a_puerta": t[1], "corners": t[2]}

    return {
        "minuto": minuto,
        "segundo": segundo,
        "periodo": periodo,
        "por_seleccion": {"Spain": stats(spain), "Italy": stats(italy)},
    }


def pasar(lecturas):
    obs = Observador()
    return [a for lec in lecturas for a in obs.procesar_estadisticas(lec)]


def test_racha_de_tiros_en_directo_salta_con_las_cifras():
    res = pasar([lectura(10), lectura(12, spain=(1, 0, 0)), lectura(14, spain=(3, 1, 0))])
    assert [a.tipo for a in res] == ["racha_tiros_directo"]
    a = res[0]
    assert (a.seleccion, a.minuto, a.periodo) == ("Spain", 14, 1)
    assert a.datos["tiros_inicio"] == 0 and a.datos["tiros_fin"] == 3
    assert a.datos["tiros"] == 3 and a.datos["segundos"] == 120


def test_racha_de_tiros_en_directo_no_salta_fuera_de_ventana_ni_con_rival():
    lento = pasar([lectura(10), lectura(11, spain=(1, 0, 0)), lectura(20, spain=(3, 0, 0))])
    assert lento == []
    cortada = pasar(
        [lectura(10), lectura(11, spain=(1, 0, 0)),
         lectura(12, spain=(1, 0, 0), italy=(1, 0, 0)),
         lectura(13, spain=(3, 0, 0), italy=(1, 0, 0))]
    )
    assert [a for a in cortada if a.tipo == "racha_tiros_directo"] == []


def test_la_primera_lectura_solo_fija_la_base():
    assert pasar([lectura(60, spain=(9, 4, 6))]) == []


def test_racha_de_tiros_en_directo_no_repite_la_misma_racha():
    res = pasar(
        [lectura(10), lectura(12, spain=(3, 0, 0)), lectura(13, spain=(4, 0, 0)),
         lectura(14, spain=(5, 0, 0))]
    )
    assert len(res) == 1
    assert res[0].datos["tiros_fin"] == 3


def test_asedio_en_directo_salta_con_las_cifras():
    res = pasar([lectura(30), lectura(34, spain=(2, 1, 2)), lectura(38, spain=(4, 2, 3))])
    asedios = [a for a in res if a.tipo == "asedio_directo"]
    assert len(asedios) == 1
    d = asedios[0].datos
    assert asedios[0].seleccion == "Spain"
    assert (d["corners_inicio"], d["corners_fin"]) == (0, 3)
    assert (d["tiros_a_puerta_inicio"], d["tiros_a_puerta_fin"]) == (0, 2)
    assert (d["tiros_inicio"], d["tiros_fin"]) == (0, 4)


def test_asedio_en_directo_no_salta_si_no_cabe_en_diez_minutos():
    res = pasar([lectura(30), lectura(38, spain=(2, 1, 2)), lectura(45, spain=(4, 2, 3))])
    assert [a for a in res if a.tipo == "asedio_directo"] == []


def test_asedio_en_directo_no_salta_con_pocos_corners():
    res = pasar([lectura(30), lectura(35, spain=(2, 2, 2))])
    assert [a for a in res if a.tipo == "asedio_directo"] == []


def test_asedio_en_directo_no_repite_hasta_que_acaba_la_ventana():
    obs = Observador()
    obs.procesar_estadisticas(lectura(30))
    primera = obs.procesar_estadisticas(lectura(34, spain=(2, 2, 3)))
    assert [a.tipo for a in primera if a.tipo == "asedio_directo"] == ["asedio_directo"]
    seguida = obs.procesar_estadisticas(lectura(36, spain=(3, 3, 4)))
    assert [a for a in seguida if a.tipo == "asedio_directo"] == []
    # Pasada la ventana, un asedio nuevo vuelve a avisar.
    obs.procesar_estadisticas(lectura(46, spain=(3, 3, 4)))
    nuevas = obs.procesar_estadisticas(lectura(50, spain=(5, 5, 7)))
    assert "asedio_directo" in [a.tipo for a in nuevas]


def test_el_descanso_no_cuenta_en_las_lecturas():
    res = pasar(
        [lectura(44), lectura(45, spain=(1, 0, 0)),
         lectura(46, spain=(2, 0, 0), periodo=2), lectura(47, spain=(3, 0, 0), periodo=2)]
    )
    assert [a.tipo for a in res] == ["racha_tiros_directo"]


def test_la_tanda_de_penaltis_no_cuenta_en_las_lecturas():
    assert pasar([lectura(120), lectura(121, spain=(5, 5, 5), periodo=5)]) == []
