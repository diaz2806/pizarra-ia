"""Consultas sobre Gold con la final de la Euro 2024 (SQLite, sin red)."""

import json
import shutil
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event

from pizarra.consultas import MAX_JUGADORES, Consultas
from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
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
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def consultas(engine):
    return Consultas(engine)


@pytest.mark.parametrize(
    "funcion, argumentos, tabla",
    [
        ("listar_partidos", (), "gold.partido"),
        ("partido", (FINAL,), "gold.partido"),
        ("metricas_partido", (FINAL,), "gold.metrica_partido"),
        ("metricas_tramos", (FINAL,), "gold.metrica_tramo"),
        ("eventos", (FINAL,), "gold.evento"),
        ("buscar_jugador", ("Oyarzabal",), "gold.jugador"),
        (
            "red_pases",
            (FINAL, "Spain"),
            "gold.red_pases_nodo, gold.red_pases_arista",
        ),
    ],
)
def test_cada_funcion_devuelve_datos_y_fuente(consultas, funcion, argumentos, tabla):
    respuesta = getattr(consultas, funcion)(*argumentos)

    assert set(respuesta) == {"datos", "fuente"}
    assert respuesta["datos"]
    assert respuesta["fuente"]["tabla"] == tabla
    assert isinstance(respuesta["fuente"]["filtros"], dict)
    json.dumps(respuesta)  # el servidor MCP y los agentes lo envían como JSON


def test_partidos(consultas):
    final = consultas.partido(FINAL)["datos"]

    assert (final["local"], final["visitante"]) == ("Spain", "England")
    assert (final["goles_local"], final["goles_visitante"]) == (2, 1)
    assert consultas.listar_partidos(fase="final")["datos"] == [final]
    assert consultas.listar_partidos(fase="Group Stage")["datos"] == []
    assert consultas.partido(1)["datos"] is None


def test_la_seleccion_se_pide_por_nombre_o_por_id(consultas):
    por_nombre = consultas.metricas_partido(FINAL, "spain")
    [fila] = por_nombre["datos"]
    seleccion_id = fila["seleccion_id"]

    assert fila["seleccion"] == "Spain"
    assert por_nombre["fuente"]["filtros"] == {
        "partido_id": FINAL,
        "seleccion_id": seleccion_id,
    }
    assert consultas.metricas_partido(FINAL, seleccion_id) == por_nombre
    assert consultas.metricas_partido(FINAL, str(seleccion_id)) == por_nombre


def test_seleccion_desconocida(consultas):
    with pytest.raises(ValueError, match="No existe la selección"):
        consultas.metricas_partido(FINAL, "Narnia")
    with pytest.raises(ValueError):
        consultas.red_pases(FINAL, None)


def test_red_de_pases_con_dorsales(consultas):
    sin = consultas.red_pases(FINAL, "Spain")
    con = consultas.red_pases(FINAL, "Spain", dorsales=True)

    assert all("dorsal" not in nodo for nodo in sin["datos"]["nodos"])
    assert len(con["datos"]["nodos"]) == len(sin["datos"]["nodos"])
    assert con["datos"]["aristas"] == sin["datos"]["aristas"]
    assert all(isinstance(nodo["dorsal"], int) for nodo in con["datos"]["nodos"])
    assert con["fuente"]["tabla"].endswith("gold.alineacion")


def test_tramos_en_orden_de_juego(consultas):
    datos = consultas.metricas_tramos(FINAL, "Spain")["datos"]

    assert [fila["tramo"] for fila in datos] == [
        "0-15",
        "15-30",
        "30-45+",
        "45-60",
        "60-75",
        "75-90+",
    ]
    assert sum(fila["tiros"] for fila in datos) == 16


def test_tiros_de_la_final(consultas):
    respuesta = consultas.eventos(FINAL, tipo="Shot")

    assert len(respuesta["datos"]) == 25
    assert {fila["tipo"] for fila in respuesta["datos"]} == {"Shot"}
    assert respuesta["fuente"]["truncado"] is False


@pytest.mark.parametrize("limite, filas", [(10, 10), (0, 0), (-1, 0)])
def test_eventos_no_supera_el_limite(consultas, limite, filas):
    respuesta = consultas.eventos(FINAL, limite=limite)

    assert len(respuesta["datos"]) == filas
    assert respuesta["fuente"]["truncado"] is True


def test_eventos_filtra_por_minutos(consultas):
    datos = consultas.eventos(
        FINAL, minuto_desde=46, minuto_hasta=46, tipo="Shot"
    )["datos"]

    assert datos
    assert all(fila["minuto"] == 46 for fila in datos)


def test_buscar_jugador(consultas):
    [jugador] = consultas.buscar_jugador("Oyarzabal")["datos"]

    assert "Oyarzabal" in jugador["nombre"]
    assert jugador["seleccion"] == "Spain"
    assert consultas.buscar_jugador("OYARZÁBAL")["datos"] == [jugador]
    assert consultas.buscar_jugador("  ")["datos"] == []


def test_buscar_jugador_recorta_las_listas_largas(consultas):
    respuesta = consultas.buscar_jugador("a")

    assert len(respuesta["datos"]) == MAX_JUGADORES
    assert respuesta["fuente"]["truncado"] is True


def test_el_texto_malicioso_es_solo_un_valor(consultas):
    ataque = "x'; DROP TABLE partido; --"

    assert consultas.listar_partidos(fase=ataque)["datos"] == []
    assert consultas.eventos(FINAL, tipo=ataque)["datos"] == []
    assert consultas.buscar_jugador(ataque)["datos"] == []
    with pytest.raises(ValueError):
        consultas.red_pases(FINAL, ataque)
    assert consultas.partido(FINAL)["datos"]


def test_solo_hace_select(engine, consultas):
    sentencias = []

    def apuntar(conexion, cursor, sentencia, *resto):
        sentencias.append(sentencia)

    event.listen(engine, "before_cursor_execute", apuntar)
    try:
        consultas.listar_partidos()
        consultas.partido(FINAL)
        consultas.metricas_partido(FINAL, "Spain")
        consultas.metricas_tramos(FINAL)
        consultas.eventos(FINAL)
        consultas.buscar_jugador("Kane")
        consultas.red_pases(FINAL, "England")
    finally:
        event.remove(engine, "before_cursor_execute", apuntar)

    assert sentencias
    assert all(s.lstrip().upper().startswith("SELECT") for s in sentencias)
