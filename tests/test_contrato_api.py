"""Contrato de la API: toda ruta GET responde 200 y toda cifra lleva su fuente (T2302).

Recorre las rutas GET de la app con la fixture de la final y SQLite en memoria. Una
ruta nueva que no esté en `EXENTAS` debe devolver `fuente` con tablas del modelo
(`gold.*`); si no, el test falla.
"""

import re
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.gold import metricas, modelo
from tests.test_api import (  # noqa: F401  (fixtures compartidas)
    _autor_del_primer_gol,
    consultas,
    datos,
)
from tests.test_consultas import FINAL

# Rutas GET sin cifras con fuente propia, y por qué.
EXENTAS = {
    # Estado del servicio: `{"estado": "ok"}`, ninguna cifra.
    "/api/salud",
    # La lista de torneos (`pizarra/torneos.py`): configuración, no cifras de Gold.
    # `partidos_esperados` es el número que debe haber, no uno contado.
    "/api/torneos",
    # Flujo SSE de eventos en bruto y alertas: las cifras de las alertas se
    # explican y verifican por `/explicar`; el flujo no es una respuesta con tablas.
    "/api/partidos/{partido_id}/replay",
    # Flujo SSE de un directo: lo mismo que el replay, más estado y estadísticas.
    "/api/directo/{partido_id}/flujo",
    # Markdown generado con cifras de Gold, pero es texto sin estructura: su versión
    # con `fuente` por sección es `/api/partidos/{partido_id}/informe/datos`.
    "/api/partidos/{partido_id}/informe",
    "/api/selecciones/{seleccion}/informe",
    "/api/selecciones/{seleccion}/rival",
}

# «gold.partido», «gold.metrica_partido»… (las métricas comparten esquema y `MetaData`).
TABLAS_VALIDAS = set(modelo.metadata.tables)


def _rutas_get(app):
    return sorted(
        {
            ruta.path
            for ruta in app.routes
            if "GET" in (getattr(ruta, "methods", None) or ())
            and ruta.path.startswith("/api/")
        }
    )


@pytest.fixture(scope="module")
def cliente(consultas, datos, tmp_path_factory):  # noqa: F811
    app = api.crear_app(
        consultas=consultas,
        datos=datos,
        llm=LLMFalso(),
        informes=tmp_path_factory.mktemp("informes"),
        dormir=lambda segundos: None,
        proactivo=False,
    )
    # Para que `/estilo` tenga datos: se retira al acabar.
    ids = {f["nombre"]: f["id"] for f in consultas._filas(modelo.seleccion.select())}
    rasgos = {"partidos": 1, "ppda": 8.0, "altura_recuperacion": 50.0,
              "field_tilt": 55.0, "grupo": 0, "etiqueta": "Presión"}
    tabla = metricas.estilo_seleccion
    with consultas._engine.begin() as conexion:
        conexion.execute(
            tabla.insert(),
            [{"seleccion_id": ids[n], "pases": 400.0, **rasgos} for n in ("Spain", "England")],
        )
    # Una foto 360 de un evento del partido, para `/foto-360/{evento_id}` y `/fotos-360`.
    [primero] = consultas._filas(
        select(modelo.evento.c.id, modelo.evento.c.minuto)
        .where(modelo.evento.c.partido_id == FINAL)
        .order_by(modelo.evento.c.indice)
        .limit(1)
    )
    VALORES_RUTA["evento_id"] = primero["id"]
    # La final como un directo ya terminado, para `/api/directo/{partido_id}/flujo`.
    with consultas._engine.begin() as conexion:
        conexion.execute(
            modelo.partido_directo.insert(),
            [{"partido_id": FINAL, "fixture_id": 1, "estado": "FT", "minuto": 90,
              "actualizado": datetime(2026, 12, 27)}],
        )
    with consultas._engine.begin() as conexion:
        conexion.execute(
            modelo.foto_360.insert(),
            [{"evento_id": primero["id"], "orden": 0, "partido_id": FINAL, "companero": True,
              "actor": True, "portero": False, "x": 60.0, "y": 40.0}],
        )
        conexion.execute(
            modelo.area_visible_360.insert(),
            [{"evento_id": primero["id"], "partido_id": FINAL,
              "poligono": [[0, 0], [60, 0], [60, 80]]}],
        )
    yield TestClient(app), app
    with consultas._engine.begin() as conexion:
        conexion.execute(tabla.delete())
        conexion.execute(modelo.partido_directo.delete())
        conexion.execute(modelo.area_visible_360.delete())
        conexion.execute(modelo.foto_360.delete())


def _fuentes(cuerpo):
    """Todos los `fuente` de una respuesta JSON, a cualquier profundidad."""
    if isinstance(cuerpo, dict):
        for clave, valor in cuerpo.items():
            if clave == "fuente" and isinstance(valor, dict):
                yield valor
            else:
                yield from _fuentes(valor)
    elif isinstance(cuerpo, list):
        for valor in cuerpo:
            yield from _fuentes(valor)


VALORES_RUTA = {}  # `evento_id`, que pone la fixture `cliente`
# Parámetros de consulta obligatorios de algunas rutas.
CONSULTA_RUTA = {"/api/partidos/{partido_id}/fotos-360": "?desde=0&hasta=1"}


def _url(ruta, jugador_id):
    valores = {
        "partido_id": FINAL,
        "jugador_id": jugador_id,
        "seleccion": "Spain",
        **VALORES_RUTA,
    }
    url = re.sub(r"\{(\w+)\}", lambda m: str(valores[m.group(1)]), ruta)
    return url + CONSULTA_RUTA.get(ruta, "")


def test_las_exentas_existen(cliente):
    _, app = cliente
    assert EXENTAS <= set(_rutas_get(app)), "una ruta exenta ya no existe: quítala de la lista"


def test_toda_ruta_get_responde_200_con_fuente(cliente, consultas):  # noqa: F811
    web, app = cliente
    jugador_id = _autor_del_primer_gol(consultas)
    rutas = _rutas_get(app)
    assert len(rutas) > len(EXENTAS)
    for ruta in rutas:
        respuesta = web.get(_url(ruta, jugador_id))
        assert respuesta.status_code == 200, (ruta, respuesta.text[:200])
        if ruta in EXENTAS:
            continue
        fuentes = list(_fuentes(respuesta.json()))
        assert fuentes, f"{ruta} devuelve cifras sin `fuente`: añádesela o exímela con motivo"
        for fuente in fuentes:
            assert fuente.get("tabla"), (ruta, fuente)
            for tabla in fuente["tabla"].split(", "):
                assert tabla in TABLAS_VALIDAS, f"{ruta}: la tabla {tabla} no está en el modelo"
