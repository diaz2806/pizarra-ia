"""Herramientas del Analista y API de los datos 360 (T3203, ADR 0018).

La final de la Euro 2024 con el fixture 360 recortado (2 eventos con foto) y unas
métricas 360 inventadas de resultado conocido.
"""

import json
import shutil

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from pizarra import estatico
from pizarra.agentes.analista import Analista
from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.consultas import MAX_MINUTOS_FOTOS, SIN_DATOS_360, Consultas
from pizarra.gold import metricas, modelo
from pizarra.herramientas import ejecutar, validar
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from tests.test_analista import llamada, pide
from tests.test_consultas import FINAL, FIXTURES

URL = f"/api/partidos/{FINAL}"


@pytest.fixture(scope="module")
def consultas_sin_360(tmp_path_factory):
    """La final cargada sin fichero 360, como un partido subido."""
    base = tmp_path_factory.mktemp("sin360")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    yield Consultas(engine)
    engine.dispose()


@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
        ("frames360", FINAL, f"frames360_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    pipeline.transformar_partido(base, FINAL)
    return base


@pytest.fixture(scope="module")
def ids(datos):
    """Selecciones y jugadores de la final para sembrar las métricas."""
    return {}


@pytest.fixture(scope="module")
def consultas(datos, ids):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    modelo.crear_tablas(engine)
    pipeline.cargar_silver(engine, datos, FINAL)
    pipeline.cargar_metricas_silver(engine, datos, FINAL)
    gold = Consultas(engine)
    _sembrar(gold, ids)
    yield gold
    engine.dispose()


def _sembrar(gold, ids):
    """Sustituye las métricas 360 por unas de resultado conocido."""
    [partido] = gold._filas(select(modelo.partido).where(modelo.partido.c.id == FINAL))
    local, visitante = partido["local_id"], partido["visitante_id"]
    jugadores = {
        lado: [
            f["id"]
            for f in gold._filas(
                select(modelo.jugador.c.id)
                .where(modelo.jugador.c.seleccion_id == lado)
                .order_by(modelo.jugador.c.id)
            )
        ]
        for lado in (local, visitante)
    }
    j1, j2 = jugadores[local][:2]
    [j3] = jugadores[visitante][:1]
    ids.update(local=local, visitante=visitante, j1=j1, j2=j2, j3=j3)
    filas = {
        metricas.rivales_superados_jugador: [
            {"jugador_id": j1, "seleccion_id": local, "pases": 10, "rivales_superados": 30},
            {"jugador_id": j2, "seleccion_id": local, "pases": 4, "rivales_superados": 4},
            {"jugador_id": j3, "seleccion_id": visitante, "pases": 8, "rivales_superados": 8},
        ],
        metricas.rivales_superados_seleccion: [
            {"seleccion_id": local, "pases": 14, "rivales_superados": 34},
            {"seleccion_id": visitante, "pases": 8, "rivales_superados": 8},
        ],
        metricas.presion_recibir_jugador: [
            {"jugador_id": j1, "seleccion_id": local, "recepciones": 5, "presion_media": 2.0},
            {"jugador_id": j2, "seleccion_id": local, "recepciones": 15, "presion_media": 1.0},
            {"jugador_id": j3, "seleccion_id": visitante, "recepciones": 10, "presion_media": 3.0},
        ],
        metricas.linea_defensiva_tramo: [
            {"seleccion_id": local, "tramo": "15-30", "altura": 41.2, "eventos": 9},
            {"seleccion_id": local, "tramo": "0-15", "altura": 38.5, "eventos": 12},
            {"seleccion_id": visitante, "tramo": "0-15", "altura": 55.0, "eventos": 7},
        ],
    }
    with gold.engine.begin() as conexion:
        for tabla, rows in filas.items():
            conexion.execute(tabla.delete().where(tabla.c.partido_id == FINAL))
            conexion.execute(tabla.insert(), [{"partido_id": FINAL, **r} for r in rows])


@pytest.fixture(scope="module")
def foto(consultas):
    """El primer evento con foto del fixture."""
    [evento_id] = consultas._filas(
        select(modelo.area_visible_360.c.evento_id)
        .where(modelo.area_visible_360.c.partido_id == FINAL)
        .limit(1)
    )
    return evento_id["evento_id"]


# --- consultas: métricas ---


def test_rivales_superados_por_seleccion_y_jugador(consultas, ids):
    respuesta = consultas.rivales_superados(FINAL)

    selecciones = respuesta["datos"]["selecciones"]
    assert sorted(
        (s["seleccion_id"], s["pases"], s["rivales_superados"], s["por_pase"]) for s in selecciones
    ) == sorted([(ids["local"], 14, 34, 2.43), (ids["visitante"], 8, 8, 1.0)])
    jugadores = respuesta["datos"]["jugadores"]
    assert [j["jugador_id"] for j in jugadores] == [ids["j1"], ids["j3"], ids["j2"]]
    assert jugadores[0]["por_pase"] == 3.0
    assert respuesta["fuente"]["tabla"] == (
        "gold.rivales_superados_seleccion, gold.rivales_superados_jugador"
    )
    assert respuesta["fuente"]["truncado"] is False
    assert "aviso" not in respuesta
    json.dumps(respuesta)


def test_rivales_superados_filtra_por_seleccion_y_por_jugador(consultas, ids):
    de_la_local = consultas.rivales_superados(FINAL, seleccion=ids["local"], limite=1)
    assert [s["seleccion_id"] for s in de_la_local["datos"]["selecciones"]] == [ids["local"]]
    assert [j["jugador_id"] for j in de_la_local["datos"]["jugadores"]] == [ids["j1"]]
    assert de_la_local["fuente"]["truncado"] is True

    uno = consultas.rivales_superados(FINAL, jugador=ids["j3"])
    assert [j["jugador_id"] for j in uno["datos"]["jugadores"]] == [ids["j3"]]
    assert [s["seleccion_id"] for s in uno["datos"]["selecciones"]] == [ids["visitante"]]


def test_presion_media_ponderada_por_recepciones(consultas, ids):
    datos = consultas.presion(FINAL)["datos"]

    assert datos["partido"] == {"recepciones": 30, "presion_media": 1.83}
    assert sorted(
        (s["seleccion_id"], s["recepciones"], s["presion_media"]) for s in datos["selecciones"]
    ) == sorted([(ids["local"], 20, 1.25), (ids["visitante"], 10, 3.0)])
    assert [j["jugador_id"] for j in datos["jugadores"]] == [ids["j3"], ids["j1"], ids["j2"]]


def test_presion_de_un_jugador(consultas, ids):
    datos = consultas.presion(FINAL, jugador=ids["j2"])["datos"]

    assert [j["presion_media"] for j in datos["jugadores"]] == [1.0]
    assert datos["partido"] == {"recepciones": 15, "presion_media": 1.0}


def test_linea_defensiva_va_por_seleccion_y_tramo_en_orden(consultas, ids):
    filas = consultas.linea_defensiva(FINAL)["datos"]

    esperado = [
        (ids["local"], "0-15", 38.5, 12),
        (ids["local"], "15-30", 41.2, 9),
        (ids["visitante"], "0-15", 55.0, 7),
    ]
    # Por selección (por id) y, dentro de cada una, por tramo de juego, no por texto.
    assert [(f["seleccion_id"], f["tramo"], f["altura"], f["eventos"]) for f in filas] == sorted(
        esperado, key=lambda f: f[0]
    )
    solo = consultas.linea_defensiva(FINAL, seleccion=ids["visitante"])["datos"]
    assert [f["altura"] for f in solo] == [55.0]


@pytest.mark.parametrize(
    "funcion", ["rivales_superados", "presion", "linea_defensiva"]
)
def test_sin_datos_360_hay_aviso_y_ningun_cero(consultas_sin_360, funcion):  # noqa: F811
    respuesta = getattr(consultas_sin_360, funcion)(FINAL)

    assert respuesta["aviso"] == SIN_DATOS_360
    assert not any(respuesta["datos"].values()) if isinstance(respuesta["datos"], dict) else (
        respuesta["datos"] == []
    )


def test_un_partido_inexistente_es_un_error(consultas):
    for funcion in ("rivales_superados", "presion", "linea_defensiva"):
        with pytest.raises(ValueError):
            getattr(consultas, funcion)(1)
    with pytest.raises(ValueError):
        consultas.foto_360(1, "x")
    with pytest.raises(ValueError):
        consultas.fotos_360(1, 0, 1)


# --- consultas: fotos ---


def test_foto_360_trae_jugadores_y_area(consultas, foto):
    respuesta = consultas.foto_360(FINAL, foto)

    datos = respuesta["datos"]
    assert datos["evento_id"] == foto
    assert len(datos["jugadores"]) in (4, 5)
    assert sum(j["actor"] for j in datos["jugadores"]) == 1
    assert set(datos["jugadores"][0]) == {
        "companero", "actor", "portero", "x", "y", "seleccion", "nombre"
    }
    actor = next(j for j in datos["jugadores"] if j["actor"])
    assert actor["nombre"]  # quien hace la jugada, con nombre
    # Del resto solo se nombra al portero: StatsBomb no dice quién es cada punto.
    assert all(
        j["nombre"] is None for j in datos["jugadores"] if not j["actor"] and not j["portero"]
    )
    assert {j["seleccion"] for j in datos["jugadores"]} <= {"Spain", "England"}
    assert len(datos["area_visible"]) >= 3 and len(datos["area_visible"][0]) == 2
    assert respuesta["fuente"]["tabla"] == "gold.foto_360, gold.area_visible_360, gold.evento"
    json.dumps(respuesta)


def test_foto_360_de_un_evento_sin_foto_es_un_error(consultas):
    with pytest.raises(ValueError, match="No hay foto 360"):
        consultas.foto_360(FINAL, "no-existe")


def test_fotos_360_por_minutos(consultas, foto):
    evento = consultas.foto_360(FINAL, foto)["datos"]
    minuto = evento["minuto"]

    dentro = consultas.fotos_360(FINAL, minuto, minuto)
    assert foto in [e["evento_id"] for e in dentro["datos"]]
    assert all(e["minuto"] == minuto for e in dentro["datos"])
    assert dentro["fuente"]["filtros"] == {"partido_id": FINAL, "desde": minuto, "hasta": minuto}

    fuera = consultas.fotos_360(FINAL, minuto + 1, minuto + 2)
    assert foto not in [e["evento_id"] for e in fuera["datos"]]


def test_fotos_360_rechaza_rangos_que_no_valen(consultas):
    with pytest.raises(ValueError):
        consultas.fotos_360(FINAL, 10, 5)
    with pytest.raises(ValueError):
        consultas.fotos_360(FINAL, 0, MAX_MINUTOS_FOTOS + 1)


def test_fotos_360_sin_360_avisa(consultas_sin_360):  # noqa: F811
    respuesta = consultas_sin_360.fotos_360(FINAL, 0, 5)

    assert respuesta["datos"] == [] and respuesta["aviso"] == SIN_DATOS_360


# --- herramientas ---


def test_las_herramientas_360_validan_y_ejecutan(consultas, ids):
    argumentos = validar("presion", {"partido_id": str(FINAL), "seleccion": "Spain"})
    respuesta = ejecutar(consultas, "presion", argumentos)

    assert [s["seleccion_id"] for s in respuesta["datos"]["selecciones"]] == [ids["local"]]
    with pytest.raises(ValueError, match="Falta el argumento `partido_id`"):
        validar("linea_defensiva", {})
    with pytest.raises(ValueError, match="Sobra"):
        validar("rivales_superados", {"partido_id": FINAL, "tramo": "0-15"})


def test_el_critico_verifica_una_respuesta_con_rivales_superados(consultas):
    llm = LLMFalso(
        [
            pide(llamada("rivales_superados", partido_id=FINAL)),
            "España superó a 34 rivales con 14 pases medibles.",
        ]
    )

    respuesta = Analista(llm, consultas).responder("¿Cuántos rivales superó España?", FINAL)

    assert respuesta.verificada and respuesta.veredicto.ok
    assert respuesta.fuentes[0]["tabla"].startswith("gold.rivales_superados_seleccion")


def test_el_critico_rechaza_un_rivales_superados_inventado(consultas):
    llm = LLMFalso(
        [
            pide(llamada("rivales_superados", partido_id=FINAL)),
            "España superó a 77 rivales con sus pases.",
        ]
        + ["España superó a 77 rivales con sus pases."] * 3
    )

    respuesta = Analista(llm, consultas).responder("¿Cuántos rivales superó España?", FINAL)

    assert not respuesta.verificada


# --- API ---


@pytest.fixture
def cliente(consultas, datos, tmp_path):
    app = api.crear_app(
        consultas=consultas,
        datos=datos,
        llm=LLMFalso(),
        informes=tmp_path,
        dormir=lambda segundos: None,
        proactivo=False,
    )
    return TestClient(app)


def test_endpoint_foto_360(cliente, consultas, foto):
    respuesta = cliente.get(f"{URL}/foto-360/{foto}")

    assert respuesta.status_code == 200
    assert respuesta.json() == consultas.foto_360(FINAL, foto)


def test_endpoint_foto_360_sin_foto_o_sin_partido_es_404(cliente):
    assert cliente.get(f"{URL}/foto-360/no-existe").status_code == 404
    assert cliente.get("/api/partidos/1/foto-360/x").status_code == 404


def test_endpoint_fotos_360(cliente, consultas, foto):
    minuto = consultas.foto_360(FINAL, foto)["datos"]["minuto"]

    respuesta = cliente.get(f"{URL}/fotos-360", params={"desde": minuto, "hasta": minuto})

    assert respuesta.status_code == 200
    assert respuesta.json() == consultas.fotos_360(FINAL, minuto, minuto)
    assert foto in [e["evento_id"] for e in respuesta.json()["datos"]]


@pytest.mark.parametrize(
    "parametros",
    [
        {},
        {"desde": 5},
        {"desde": 10, "hasta": 5},
        {"desde": 0, "hasta": MAX_MINUTOS_FOTOS + 1},
        {"desde": -1, "hasta": 3},
    ],
)
def test_endpoint_fotos_360_valida_los_minutos(cliente, parametros):
    assert cliente.get(f"{URL}/fotos-360", params=parametros).status_code == 422


def test_endpoint_fotos_360_de_un_partido_inexistente_es_404(cliente):
    assert cliente.get("/api/partidos/1/fotos-360?desde=0&hasta=1").status_code == 404


def test_endpoint_rivales_superados_y_presion(cliente, consultas):
    rivales = cliente.get(f"{URL}/rivales-superados")
    presion = cliente.get(f"{URL}/presion-al-recibir")

    assert rivales.status_code == 200 and presion.status_code == 200
    assert rivales.json() == consultas.rivales_superados(FINAL, limite=100)
    assert presion.json() == consultas.presion(FINAL, limite=100)


def test_endpoints_de_metricas_360_de_un_partido_inexistente_son_404(cliente):
    assert cliente.get("/api/partidos/1/rivales-superados").status_code == 404
    assert cliente.get("/api/partidos/1/presion-al-recibir").status_code == 404


def test_el_replay_lleva_el_id_del_evento(cliente, consultas):
    respuesta = cliente.get(f"{URL}/replay", params={"velocidad": 1000})

    assert respuesta.status_code == 200
    assert '"evento_id":"' in respuesta.text.replace(": ", ":")


# --- exportación estática ---


def test_el_estatico_exporta_solo_las_fotos_de_momentos_y_alertas(
    consultas, datos, foto, tmp_path
):
    app = api.crear_app(
        consultas=consultas,
        datos=datos,
        llm=LLMFalso(),
        informes=tmp_path / "informes",
        dormir=lambda segundos: None,
        proactivo=False,
    )
    evento = consultas.foto_360(FINAL, foto)["datos"]
    momentos = tmp_path / "momentos"
    momentos.mkdir()
    (momentos / f"{FINAL}.json").write_text(
        json.dumps(
            {
                "momentos": [
                    {
                        "minuto": evento["minuto"],
                        "segundo": evento["segundo"],
                        "tipo": "gol",
                        "seleccion": evento["seleccion"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    destino = tmp_path / "demo"

    manifiesto = estatico.exportar(
        app, destino, [FINAL], informes=tmp_path / "informes", momentos=momentos
    )

    exportadas = sorted((destino / "api" / "partidos" / str(FINAL) / "foto-360").glob("*.json"))
    assert foto in [f.stem for f in exportadas]
    assert len(exportadas) <= 2  # el fixture solo tiene 2 fotos
    fichero = destino / "api" / "partidos" / str(FINAL) / "foto-360" / f"{foto}.json"
    assert fichero.read_bytes() == TestClient(app).get(f"{URL}/foto-360/{foto}").content
    assert not any("foto-360" in o["ruta"] for o in manifiesto["omitidos"])


def test_el_estatico_exporta_la_foto_de_un_evento_de_alerta(consultas, datos, foto, tmp_path):
    app = api.crear_app(
        consultas=consultas, datos=datos, llm=LLMFalso(), informes=tmp_path,
        dormir=lambda segundos: None, proactivo=False,
    )
    exportacion = estatico._Exportacion(app, tmp_path / "demo", tmp_path)

    exportacion.fotos_de_alertas(
        FINAL,
        [
            {"datos": {"evento_id": foto}},
            {"datos": {"evento_ids": ["sin-foto"]}},  # sin foto: no es un fallo
            {"datos": {}},
        ],
    )

    assert list(exportacion.ficheros) == [f"api/partidos/{FINAL}/foto-360/{foto}.json"]
    assert exportacion.omitidos == []


def test_el_portero_de_cada_momento():
    from pizarra.consultas import _portero_en

    sucesion = [(-1, 1), (500, 23)]  # el titular y el que entra por él en el evento 500
    assert _portero_en(sucesion, 10) == 1
    assert _portero_en(sucesion, 501) == 23
    assert _portero_en([], 10) is None
