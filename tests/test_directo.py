"""Modo directo (ADR 0015): grabar lecturas de un partido en Bronze, Silver y Gold."""

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import modelo
from pizarra.ingesta import directo
from pizarra.ingesta.pipeline import leer_eventos_silver

GRABADA = Path(__file__).parent / "fixtures" / "api_football" / "fixture_1557527_FT.json"
FIXTURE = 1557527
INICIO = datetime(2026, 12, 26, 12, 30)


@pytest.fixture(scope="module")
def completa():
    return json.loads(GRABADA.read_text(encoding="utf-8"))["response"][0]


@pytest.fixture
def engine():
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def lectura(completa, hasta, estado):
    """La respuesta recortada: solo los eventos hasta el minuto `hasta`."""
    respuesta = copy.deepcopy(completa)
    respuesta["events"] = [e for e in completa["events"] if e["time"]["elapsed"] <= hasta]
    respuesta["fixture"]["status"] = {"short": estado, "elapsed": min(hasta, 90), "extra": None}
    return respuesta


def contar(engine, tabla, **filtros):
    consulta = select(func.count()).select_from(tabla)
    for columna, valor in filtros.items():
        consulta = consulta.where(tabla.c[columna] == valor)
    with engine.connect() as conexion:
        return conexion.execute(consulta).scalar()


def fila_partido(engine):
    with engine.connect() as conexion:
        return conexion.execute(
            select(modelo.partido).where(modelo.partido.c.id == directo.partido_id_de(FIXTURE))
        ).one()


def test_tres_lecturas_seguidas(engine, tmp_path, completa):
    lecturas = [(20, "1H"), (60, "2H"), (90, "FT")]
    resumenes = []
    for n, (minuto, estado) in enumerate(lecturas):
        resumenes.append(
            directo.grabar_lectura(
                engine, tmp_path, lectura(completa, minuto, estado), INICIO + timedelta(minutes=n)
            )
        )
    partido_id = directo.partido_id_de(FIXTURE)
    assert partido_id == 2_100_000_000 + FIXTURE

    # Los eventos crecen con el partido; el último coincide con la grabada completa.
    eventos = [r.eventos for r in resumenes]
    assert eventos == sorted(eventos) and eventos[0] < eventos[-1]
    assert contar(engine, modelo.evento, partido_id=partido_id) == eventos[-1]
    assert [r.estado for r in resumenes] == ["1H", "2H", "FT"]

    # Un solo partido y una sola fila de estado, con el último.
    assert contar(engine, modelo.partido) == 1
    assert contar(engine, modelo.partido_directo) == 1
    with engine.connect() as conexion:
        estado = conexion.execute(select(modelo.partido_directo)).one()
    assert (estado.estado, estado.minuto, estado.fixture_id) == ("FT", 90, FIXTURE)

    # Marcador de la grabada: 2-0 y el origen es el directo.
    partido = fila_partido(engine)
    assert (partido.goles_local, partido.goles_visitante) == (2, 0)
    assert partido.origen == modelo.ORIGEN_DIRECTO
    assert partido.fase == "Regular Season - 17"
    assert str(partido.fecha) == "2026-12-26"
    assert resumenes[0].goles_local <= resumenes[-1].goles_local

    # Las estadísticas se acumulan: una tanda por lectura. «55%» sale como 55.0 y sin valor no se guarda.
    por_lectura = resumenes[0].estadisticas
    assert por_lectura > 0
    assert contar(engine, modelo.estadistica_directo) == por_lectura * 3
    with engine.connect() as conexion:
        posesion = conexion.execute(
            select(modelo.estadistica_directo.c.valor).where(
                modelo.estadistica_directo.c.clave == "posesion",
                modelo.estadistica_directo.c.instante == INICIO,
            )
        ).scalars().all()
    assert sorted(posesion) == [43.0, 57.0]

    # Bronze: una respuesta por lectura; Silver donde lo busca la API.
    assert [f.name for f in sorted((tmp_path / "directo" / str(FIXTURE)).glob("*.json"))] == [
        "1.json",
        "2.json",
        "3.json",
    ]
    assert len(leer_eventos_silver(tmp_path, partido_id)) == eventos[-1]


def test_grabar_dos_veces_lo_mismo_deja_gold_igual(engine, tmp_path, completa):
    respuesta = lectura(completa, 90, "FT")
    directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    antes = {
        tabla.name: contar(engine, tabla)
        for tabla in (modelo.partido, modelo.evento, modelo.alineacion, modelo.partido_directo)
    }
    directo.grabar_lectura(engine, tmp_path, respuesta, INICIO + timedelta(minutes=1))
    despues = {nombre: contar(engine, modelo.metadata.tables[f"gold.{nombre}"]) for nombre in antes}
    assert despues == antes
    # Solo las estadísticas crecen, porque llevan `instante`.
    assert contar(engine, modelo.estadistica_directo) > 0


def test_estadistica_sin_valor_no_se_guarda(engine, tmp_path, completa):
    respuesta = lectura(completa, 20, "1H")
    respuesta["statistics"][0]["statistics"] = [
        {"type": "Ball Possession", "value": None},
        {"type": "Fouls", "value": 4},
    ]
    respuesta["statistics"][1]["statistics"] = []
    resumen = directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    assert resumen.estadisticas == 1
    with engine.connect() as conexion:
        claves = conexion.execute(select(modelo.estadistica_directo.c.clave)).scalars().all()
    assert claves == ["faltas"]


def test_una_respuesta_sin_alineaciones_no_deja_nada_en_gold(engine, tmp_path, completa):
    respuesta = lectura(completa, 0, "NS")
    respuesta["lineups"] = []
    with pytest.raises(ValueError):
        directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    assert contar(engine, modelo.partido) == 0
    assert contar(engine, modelo.partido_directo) == 0
