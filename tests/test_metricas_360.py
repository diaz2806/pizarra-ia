"""Métricas 360 (T3202, ADR 0018): fotos inventadas de resultado conocido."""

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import metricas as tablas
from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.metricas.calcular import calcular_metricas_360, cargar_metricas_360
from pizarra.metricas.presion import (
    altura_linea_defensiva,
    presion_al_recibir,
    rivales_superados,
    rivales_superados_seleccion,
)

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


def evento(id_, indice, equipo, jugador, tipo, x, y=40.0, minuto=1, periodo=1, **extra):
    return {
        "id": id_, "index": indice, "period": periodo, "minute": minuto, "team": equipo,
        "team_id": 1 if equipo == "A" else 2, "player": jugador,
        "player_id": {"A1": 11, "A2": 12, "B1": 21}.get(jugador, 99),
        "tipo": tipo, "x": x, "y": y, "possession_team": extra.pop("posesion", equipo),
        **extra,
    }


def foto(evento_id, jugadores):
    """`jugadores`: (companero, x, y, actor, portero) por jugador visible."""
    return [
        {"evento_id": evento_id, "orden": i, "companero": c, "actor": a, "portero": p,
         "x": x, "y": y}
        for i, (c, x, y, a, p) in enumerate(jugadores)
    ]


def fotos_df(*grupos):
    return pd.DataFrame([fila for grupo in grupos for fila in grupo])


def rival(x, y=40.0):
    return (False, x, y, False, False)


# --- rivales superados ---


@pytest.fixture
def pases():
    return pd.DataFrame(
        [
            evento("p1", 1, "A", "A1", "Pass", 40, pass_recipient="A2", pass_outcome=None),
            evento("b1", 2, "B", "B1", "Pressure", 60, posesion="A"),
            evento("r1", 3, "A", "A2", "Ball Receipt", 60),
            evento("p2", 4, "A", "A2", "Pass", 60, pass_recipient="A1", pass_outcome=None),
            evento("r2", 5, "A", "A1", "Ball Receipt", 30),
            # Fallado: no cuenta.
            evento("p3", 6, "A", "A1", "Pass", 30, pass_recipient="A2", pass_outcome="Incomplete"),
            # Completado, pero sin foto: no cuenta.
            evento("p4", 7, "A", "A1", "Pass", 30, pass_recipient="A2", pass_outcome=None),
            evento("r4", 8, "A", "A2", "Ball Receipt", 50),
        ]
    )


@pytest.fixture
def fotos_pases():
    yo = (True, 0, 0, True, False)
    return fotos_df(
        foto("p1", [yo, rival(50), rival(55), rival(70), rival(30)]),
        foto("r1", [yo, rival(50), rival(55), rival(70)]),
        foto("p2", [yo, rival(70)]),
        foto("r2", [yo, rival(70), rival(80)]),  # entran más rivales: no resta
        foto("p3", [yo, rival(70)]),
        foto("r4", [yo]),
    )


def test_rivales_superados_por_jugador(pases, fotos_pases):
    resultado = rivales_superados(pases, fotos_pases)

    assert resultado.to_dict("records") == [
        {"jugador": "A1", "team": "A", "pases": 1, "rivales_superados": 2},
        {"jugador": "A2", "team": "A", "pases": 1, "rivales_superados": 0},
    ]


def test_rivales_superados_por_seleccion(pases, fotos_pases):
    resultado = rivales_superados_seleccion(pases, fotos_pases)

    assert resultado.to_dict("records") == [{"team": "A", "pases": 2, "rivales_superados": 2}]


def test_rivales_superados_sin_pases_medibles_sale_vacio(pases):
    sin_fotos = fotos_df(foto("zz", [rival(50)]))

    assert rivales_superados(pases, sin_fotos).empty
    assert rivales_superados_seleccion(pases, sin_fotos).empty


def test_rivales_superados_ignora_la_tanda_de_penaltis(pases, fotos_pases):
    pases["period"] = 5

    assert rivales_superados(pases, fotos_pases).empty


# --- presión al recibir ---


def test_presion_al_recibir_cuenta_rivales_a_menos_de_5():
    recepciones = pd.DataFrame(
        [
            evento("r1", 1, "A", "A1", "Ball Receipt", 60, 40),
            evento("r2", 2, "A", "A1", "Ball Receipt", 30, 40),
            evento("r3", 3, "A", "A1", "Ball Receipt", 60, 40, ball_receipt_outcome="Incomplete"),
            evento("r4", 4, "A", "A2", "Ball Receipt", 60, 40),
            evento("p", 5, "A", "A2", "Pass", 60, 40),
        ]
    )
    yo = (True, 60, 40, True, False)
    fotos = fotos_df(
        foto("r1", [
            yo,
            (True, 61, 40, False, False),  # compañero: no cuenta
            rival(62),  # a 2
            rival(64, 43),  # a 5 exactos: no cuenta
            rival(60, 44.9),  # a 4,9
            rival(80),
        ]),
        foto("r2", [(True, 30, 40, True, False), rival(60), rival(30, 46)]),
        foto("r3", [yo, rival(61)]),
        foto("p", [yo, rival(61)]),
    )

    resultado = presion_al_recibir(recepciones, fotos)

    assert resultado.to_dict("records") == [
        {"jugador": "A1", "team": "A", "recepciones": 2, "presion_media": 1.0},
    ]  # A2 no sale: r4 no tiene foto


def test_presion_al_recibir_usa_la_posicion_del_evento_si_falta_el_actor():
    recepciones = pd.DataFrame([evento("r1", 1, "A", "A1", "Ball Receipt", 60, 40)])
    fotos = fotos_df(foto("r1", [rival(62), rival(90)]))

    assert presion_al_recibir(recepciones, fotos)["presion_media"].tolist() == [1.0]


# --- línea defensiva ---


def test_altura_de_la_linea_defensiva_por_tramo_y_seleccion():
    eventos = pd.DataFrame(
        [
            evento("e1", 1, "A", "A1", "Pass", 50, minuto=5),
            evento("e2", 2, "B", "B1", "Pressure", 50, minuto=10, posesion="A"),
            evento("e3", 3, "B", "B1", "Pass", 50, minuto=20),
            evento("e4", 4, "A", "A1", "Pass", 50, minuto=7),  # solo 3 defensas visibles
        ]
    )
    yo = (True, 50, 40, True, False)
    # e1: balón de A; B defiende y su x está en las coordenadas de A (hay que invertirla).
    e1 = foto("e1", [yo, (False, 118, 40, False, True)] + [rival(x) for x in (100, 95, 90, 85, 70)])
    # e2: actúa B (defiende): sus compañeros están en sus coordenadas.
    e2 = foto("e2", [
        (True, 50, 40, True, False), (True, 2, 40, False, True),
        *[(True, x, 40, False, False) for x in (30, 30, 30, 30, 60)],
        rival(10),
    ])
    # e3: balón de B; A defiende; sus x en coordenadas de B: 100 -> 20 en las suyas.
    e3 = foto("e3", [yo, *[rival(100)] * 4, rival(90)])
    e4 = foto("e4", [yo, rival(100), rival(100), rival(100)])

    resultado = altura_linea_defensiva(fotos_df(e1, e2, e3, e4), eventos)

    assert resultado.to_dict("records") == [
        {"tramo": "0-15", "seleccion": "B", "altura": pytest.approx(28.75), "eventos": 2},
        {"tramo": "15-30", "seleccion": "A", "altura": pytest.approx(20.0), "eventos": 1},
    ]


def test_altura_de_la_linea_defensiva_sin_fotos_sale_vacia():
    eventos = pd.DataFrame(
        [evento("e1", 1, "A", "A1", "Pass", 50), evento("e2", 2, "B", "B1", "Pass", 50)]
    )

    assert altura_linea_defensiva(fotos_df(foto("zz", [rival(1)])), eventos).empty


# --- Gold y pipeline ---


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def base(tmp_path):
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(tmp_path, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    return tmp_path


def poner_360(base):
    destino = ruta_bronze(base, "frames360", FINAL)
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / f"frames360_{FINAL}.json", destino)


def contar(engine, tabla):
    with modelo.preparar_engine(engine).connect() as conexion:
        return conexion.execute(select(func.count()).select_from(tabla)).scalar()


def test_pipeline_calcula_y_carga_las_metricas_360(base, engine):
    poner_360(base)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    pipeline.cargar_metricas_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)  # repetir no duplica

    assert contar(engine, tablas.rivales_superados_jugador) == 1
    assert contar(engine, tablas.rivales_superados_seleccion) == 1
    assert contar(engine, tablas.presion_recibir_jugador) == 1
    assert contar(engine, tablas.linea_defensiva_tramo) == 0  # solo 2 defensas visibles
    with modelo.preparar_engine(engine).connect() as conexion:
        fila = conexion.execute(select(tablas.rivales_superados_seleccion)).one()
    assert (fila.partido_id, fila.pases, fila.rivales_superados) == (FINAL, 1, 0)


def test_un_partido_sin_360_no_tiene_filas_de_metricas_360(base, engine):
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    pipeline.cargar_metricas_silver(engine, base, FINAL)

    for tabla in (
        tablas.rivales_superados_jugador,
        tablas.rivales_superados_seleccion,
        tablas.presion_recibir_jugador,
        tablas.linea_defensiva_tramo,
    ):
        assert contar(engine, tabla) == 0


def test_cargar_vacio_borra_las_metricas_360_anteriores(base, engine):
    poner_360(base)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    eventos = pipeline.leer_eventos_silver(base, FINAL)

    cargar_metricas_360(engine, FINAL, *calcular_metricas_360(eventos, None))

    assert contar(engine, tablas.rivales_superados_jugador) == 0
    assert contar(engine, tablas.presion_recibir_jugador) == 0


# --- casos límite (cobertura del 100 % en métricas) ---


def test_rivales_superados_sin_siguiente_evento_del_receptor_o_en_otra_parte():
    yo = (True, 0, 0, True, False)
    pases = pd.DataFrame(
        [
            # El receptor no vuelve a tocar el balón: no se puede medir.
            evento("p1", 1, "A", "A1", "Pass", 40, pass_recipient="A9", pass_outcome=None),
            # El receptor toca el balón en la otra parte: no cuenta.
            evento("p2", 2, "A", "A2", "Pass", 40, pass_recipient="A1", pass_outcome=None),
            evento("r2", 3, "A", "A1", "Ball Receipt", 60, periodo=2),
        ]
    )
    fotos = fotos_df(foto("p1", [yo, rival(70)]), foto("p2", [yo, rival(70)]),
                     foto("r2", [yo]))

    assert rivales_superados(pases, fotos).empty


def test_presion_al_recibir_sin_recepciones_medibles_sale_vacia():
    recepciones = pd.DataFrame([evento("p", 1, "A", "A1", "Pass", 60)]).assign(
        ball_receipt_outcome=None
    )

    resultado = presion_al_recibir(recepciones, fotos_df(foto("p", [rival(61)])))

    assert resultado.empty


def test_altura_de_la_linea_defensiva_necesita_dos_selecciones():
    eventos = pd.DataFrame([evento("e1", 1, "A", "A1", "Pass", 60)])

    with pytest.raises(ValueError, match="2 selecciones"):
        altura_linea_defensiva(fotos_df(foto("e1", [rival(30)])), eventos)
