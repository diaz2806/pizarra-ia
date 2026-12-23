"""Pasos del pipeline con el fixture de la final (SQLite en memoria, sin red)."""

import json
import shutil
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """Carpeta de datos con la final ya en Bronze y transformada a Silver."""
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    pipeline.transformar_partido(base, FINAL)
    return base


@pytest.fixture
def engine(base):
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.cargar_silver(engine, base, FINAL)
    yield engine
    engine.dispose()


def ejecutar(engine, sentencia):
    with modelo.preparar_engine(engine).begin() as conexion:
        resultado = conexion.execute(sentencia)
        return resultado.fetchall() if resultado.returns_rows else None


def test_la_final_llega_a_gold(engine):
    total = select(func.count()).select_from(modelo.evento)

    assert ejecutar(engine, total)[0][0] == 3304
    pipeline.comprobar_calidad(engine, partidos_esperados=1)


def test_un_partido_que_no_esta_en_la_lista_falla(base):
    destino = ruta_bronze(base, "eventos", 1)
    destino.write_text(json.dumps([]), encoding="utf-8")

    with pytest.raises(ValueError, match="no está en la lista"):
        pipeline.transformar_partido(base, 1)


def test_calidad_exige_los_51_partidos(engine):
    with pytest.raises(ValueError, match="hay 1 partidos y deben ser 51"):
        pipeline.comprobar_calidad(engine)


def test_calidad_detecta_un_once_incompleto(engine):
    columna = modelo.alineacion.c.jugador_id
    jugador = ejecutar(engine, select(columna).limit(1))[0][0]
    ejecutar(engine, modelo.alineacion.delete().where(columna == jugador))

    with pytest.raises(ValueError, match="no tiene 2 onces"):
        pipeline.comprobar_calidad(engine, partidos_esperados=1)


def test_calidad_detecta_un_partido_sin_eventos(engine):
    ejecutar(engine, modelo.cambio_tactico.delete())
    ejecutar(engine, modelo.evento.delete())

    with pytest.raises(ValueError, match="no tiene eventos"):
        pipeline.comprobar_calidad(engine, partidos_esperados=1)


def test_las_metricas_usan_la_rejilla_de_gold(engine, base):
    from pizarra.gold import metricas as tablas
    from pizarra.metricas.calcular import cargar_rejilla
    from pizarra.metricas.xt import COLUMNAS, FILAS

    xt_total = select(func.sum(tablas.xt_seleccion.c.xt))
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    assert ejecutar(engine, xt_total)[0][0] > 0

    import numpy as np

    cargar_rejilla(engine, np.zeros((COLUMNAS, FILAS)), "prueba")
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    assert ejecutar(engine, xt_total)[0][0] == 0
