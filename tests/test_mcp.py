"""Servidor MCP `pizarra-mcp` con la final de la Euro 2024 (SQLite, sin red)."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from mcp import Client
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from pizarra.agentes.analista import Analista
from pizarra.agentes.llm import LLMFalso
from pizarra.consultas import Consultas
from pizarra.gold import modelo
from pizarra.herramientas import MAX_EVENTOS, TIPOS_EVENTO
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.mcp import servidor as modulo
from tests.embebedor_falso import EmbebedorFalso

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043

LLAMADAS = {
    "listar_partidos": {},
    "ranking_torneo": {"seleccion": "Spain"},
    "partido": {"partido_id": FINAL},
    "resumen_partido": {"partido_id": FINAL, "periodo": 2},
    "metricas_partido": {"partido_id": FINAL},
    "metricas_tramos": {"partido_id": FINAL, "seleccion": "Spain"},
    "eventos": {"partido_id": FINAL, "tipo": "Shot"},
    "buscar_jugador": {"nombre": "Oyarzabal"},
    "red_pases": {"partido_id": FINAL, "seleccion": "Spain"},
    "cambios_tacticos": {"partido_id": FINAL},
    "alineaciones": {"partido_id": FINAL, "seleccion": "England"},
    "xt_jugadores": {"partido_id": FINAL, "seleccion": "Spain"},
    "xt_selecciones": {"partido_id": FINAL},
    "goles_y_ocasiones": {"partido_id": FINAL},
    "estadisticas_jugadores": {"partido_id": FINAL, "jugador": "Laporte"},
    "buscar_en_informes": {"pregunta": "¿Quién presionó más?", "seleccion": "Spain"},
}
# Sin datos con una sola partida en Gold: los estilos agrupan varias selecciones. Las
# herramientas 360 (T3203) responden con un `aviso`: la fixture no carga el fichero 360.
HERRAMIENTAS_360 = {
    "rivales_superados": {"partido_id": FINAL},
    "presion": {"partido_id": FINAL, "seleccion": "Spain"},
    "linea_defensiva": {"partido_id": FINAL},
}
# El seguimiento (ADR 0020) no está en la fixture de la final: «fisico» y «presiones» dan `aviso`.
SIN_DATOS_EN_LA_FIXTURE = {"estilo_juego", "fisico", "presiones"} | set(HERRAMIENTAS_360)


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
    embebedor = EmbebedorFalso()  # el RAG, sin Ollama
    pipeline.indexar_rag_gold(engine, embebedor=embebedor)
    yield modulo.crear_servidor(Consultas(engine, embebedor=embebedor))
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

    assert {h.name for h in herramientas} == set(LLAMADAS) | SIN_DATOS_EN_LA_FIXTURE
    assert all(h.description for h in herramientas)


def test_mismo_catalogo_que_el_analista(servidor):
    llm = LLMFalso(["No lo sé."])
    Analista(llm, None).responder("¿Qué pasó?", FINAL)
    en_analista = llm.peticiones[0]["herramientas"]

    en_mcp = _con_cliente(servidor, lambda c: c.list_tools()).tools

    assert [(h.name, h.description, h.input_schema) for h in en_mcp] == [
        (h["nombre"], h["descripcion"], h["parametros"]) for h in en_analista
    ]


def test_cada_parametro_esta_descrito(servidor):
    for herramienta in _con_cliente(servidor, lambda c: c.list_tools()).tools:
        esquema = herramienta.input_schema
        assert esquema["additionalProperties"] is False
        for nombre, parametro in esquema["properties"].items():
            assert parametro["description"], (herramienta.name, nombre)
            if nombre in ("partido_id", "limite"):
                assert parametro["minimum"] == 1
            if nombre in ("fase", "tipo"):
                assert parametro["enum"]


def test_el_enum_cubre_los_tipos_de_gold(servidor):
    ruta = FIXTURES / f"eventos_{FINAL}.json"
    crudo = json.loads(ruta.read_text(encoding="utf-8"))

    assert {e["type"]["name"].removesuffix("*") for e in crudo} <= set(TIPOS_EVENTO)


def test_todas_las_herramientas_son_de_solo_lectura(servidor):
    for herramienta in _con_cliente(servidor, lambda c: c.list_tools()).tools:
        assert herramienta.annotations.read_only_hint is True
        assert herramienta.annotations.open_world_hint is False


@pytest.mark.parametrize("nombre", LLAMADAS)
def test_cada_herramienta_devuelve_datos_y_fuente(servidor, nombre):
    respuesta = _llamar(servidor, nombre, LLAMADAS[nombre])

    # `lectura`, solo en las métricas que traen su interpretación calculada.
    assert {"datos", "fuente"} <= set(respuesta) <= {"datos", "fuente", "lectura"}
    assert respuesta["datos"]
    assert respuesta["fuente"]["tabla"].startswith("gold.")


@pytest.mark.parametrize("nombre", HERRAMIENTAS_360)
def test_sin_360_las_herramientas_avisan_en_vez_de_dar_ceros(servidor, nombre):
    respuesta = _llamar(servidor, nombre, HERRAMIENTAS_360[nombre])

    assert "Sin datos 360" in respuesta["aviso"]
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


def _error(servidor, nombre, argumentos):
    resultado = _con_cliente(servidor, lambda c: c.call_tool(nombre, argumentos))
    assert resultado.is_error
    return resultado.content[0].text


@pytest.mark.parametrize(
    "nombre, argumentos, mensaje",
    [
        ("partido", {"partido_id": FINAL, "equipo": "Spain"}, "Sobra el argumento"),
        ("partido", {"partido_id": "la final"}, "`partido_id` debe ser un número"),
        ("partido", {"partido_id": True}, "`partido_id` debe ser un número"),
        ("partido", {}, "Falta el argumento `partido_id`"),
        ("partido", {"partido_id": 123}, "No existe el partido 123"),
        ("eventos", {"partido_id": 123}, "No existe el partido 123"),
        ("eventos", {"partido_id": FINAL, "seleccion": "Narnia"}, "No existe la sel"),
        ("eventos", {"partido_id": FINAL, "limite": 0}, "`limite` debe ser 1 o más"),
        ("listar_partidos", {"fase": "Cuartos"}, "`fase` no admite 'Cuartos'"),
        ("buscar_jugador", {"nombre": True}, "`nombre` debe ser un texto"),
        ("borrar_tabla", {}, "No existe la herramienta `borrar_tabla`"),
    ],
)
def test_los_errores_se_explican(servidor, nombre, argumentos, mensaje):
    assert mensaje in _error(servidor, nombre, argumentos)


def test_una_llamada_sin_argumentos_vale_si_no_hay_obligatorios(servidor):
    resultado = _con_cliente(servidor, lambda c: c.call_tool("listar_partidos"))

    assert not resultado.is_error


def test_un_fallo_inesperado_no_filtra_su_texto():
    class Rota:
        def partido(self, partido_id):
            raise RuntimeError("detalle interno de la conexion")

    texto = _error(modulo.crear_servidor(Rota()), "partido", {"partido_id": FINAL})

    assert "detalle interno" not in texto


@pytest.mark.parametrize("limite", [{}, {"limite": 5000}])
def test_eventos_tiene_el_mismo_tope_que_el_analista(servidor, limite):
    respuesta = _llamar(servidor, "eventos", {"partido_id": FINAL, **limite})

    assert respuesta["fuente"]["filtros"]["limite"] == MAX_EVENTOS
    assert len(respuesta["datos"]) == MAX_EVENTOS


def test_sin_url_no_arranca(monkeypatch):
    monkeypatch.delenv(modulo.VARIABLE_URL, raising=False)

    with pytest.raises(SystemExit, match=modulo.VARIABLE_URL):
        modulo.main()
