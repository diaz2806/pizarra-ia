"""Servidor MCP `pizarra-mcp` con la final de la Euro 2024 (SQLite, sin red)."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from mcp import Client
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from pizarra.agentes.analista import HERRAMIENTAS
from pizarra.consultas import Consultas
from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.mcp import servidor as modulo

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043

LLAMADAS = {
    "listar_partidos": {},
    "partido": {"partido_id": FINAL},
    "resumen_partido": {"partido_id": FINAL, "periodo": 2},
    "metricas_partido": {"partido_id": FINAL},
    "metricas_tramos": {"partido_id": FINAL, "seleccion": "Spain"},
    "eventos": {"partido_id": FINAL, "tipo": "Shot"},
    "buscar_jugador": {"nombre": "Oyarzabal"},
    "red_pases": {"partido_id": FINAL, "seleccion": "Spain"},
    "cambios_tacticos": {"partido_id": FINAL},
    "alineaciones": {"partido_id": FINAL, "seleccion": "England"},
}


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    # El servidor ejecuta las herramientas en otro hilo: todos deben ver la misma
    # base de datos en memoria.
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    yield modulo.crear_servidor(Consultas(engine))
    engine.dispose()


def _con_cliente(servidor, accion):
    """Ejecuta `accion(cliente)` con un cliente MCP en memoria."""

    async def ejecutar():
        async with Client(servidor) as cliente:
            return await accion(cliente)

    return asyncio.run(ejecutar())


def _llamar(servidor, nombre, argumentos):
    resultado = _con_cliente(servidor, lambda c: c.call_tool(nombre, argumentos))
    assert not resultado.is_error, resultado.content
    return json.loads(resultado.content[0].text)


def test_registra_las_herramientas_esperadas(servidor):
    herramientas = _con_cliente(servidor, lambda c: c.list_tools()).tools

    assert {h.name for h in herramientas} == set(LLAMADAS)
    assert all(h.description for h in herramientas)


@pytest.mark.parametrize(
    "nombre", ["resumen_partido", "cambios_tacticos", "alineaciones"]
)
def test_misma_descripcion_que_en_el_analista(servidor, nombre):
    herramientas = _con_cliente(servidor, lambda c: c.list_tools()).tools
    [en_mcp] = [h for h in herramientas if h.name == nombre]
    [en_analista] = [h for h in HERRAMIENTAS if h["nombre"] == nombre]

    assert en_mcp.description == en_analista["descripcion"]


@pytest.mark.parametrize("nombre", LLAMADAS)
def test_cada_herramienta_devuelve_datos_y_fuente(servidor, nombre):
    respuesta = _llamar(servidor, nombre, LLAMADAS[nombre])

    assert set(respuesta) == {"datos", "fuente"}
    assert respuesta["datos"]
    assert respuesta["fuente"]["tabla"].startswith("gold.")


def test_los_argumentos_llegan_a_la_consulta(servidor):
    respuesta = _llamar(
        servidor,
        "eventos",
        {"partido_id": FINAL, "minuto_desde": 46, "minuto_hasta": 50, "limite": 3},
    )

    assert respuesta["fuente"]["filtros"] == {
        "partido_id": FINAL,
        "minuto_desde": 46,
        "minuto_hasta": 50,
        "limite": 3,
    }
    assert len(respuesta["datos"]) == 3


@pytest.mark.parametrize(
    "nombre",
    [
        "resumen_partido",
        "metricas_partido",
        "metricas_tramos",
        "red_pases",
        "cambios_tacticos",
        "alineaciones",
    ],
)
def test_una_seleccion_desconocida_es_un_error_que_se_explica(servidor, nombre):
    argumentos = {"partido_id": FINAL, "seleccion": "Narnia"}

    resultado = _con_cliente(servidor, lambda c: c.call_tool(nombre, argumentos))

    assert resultado.is_error
    assert "No existe la selección 'Narnia'" in resultado.content[0].text


def test_sin_url_no_arranca(monkeypatch):
    monkeypatch.delenv(modulo.VARIABLE_URL, raising=False)

    with pytest.raises(SystemExit, match=modulo.VARIABLE_URL):
        modulo.main()
