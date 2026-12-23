"""Aviso claro si la base de datos no está al día (columnas del modelo que faltan)."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.consultas import Consultas
from pizarra.gold import modelo

RAIZ = Path(__file__).resolve().parents[1]


def _engine_antiguo():
    """Una base anterior al ADR 0010: sin `partido.origen`."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    modelo.crear_tablas(engine)
    with engine.begin() as conexion:
        conexion.execute(text("ALTER TABLE partido DROP COLUMN origen"))
    return engine


@pytest.fixture
def antigua():
    engine = _engine_antiguo()
    yield engine
    engine.dispose()


def test_una_base_al_dia_no_tiene_columnas_que_falten():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    assert modelo.columnas_que_faltan(engine) == []


def test_detecta_partido_origen(antigua):
    assert modelo.columnas_que_faltan(antigua) == ["partido.origen"]


def test_detecta_una_tabla_entera_que_falta():
    engine = create_engine("sqlite://")
    assert "partido.origen" in modelo.columnas_que_faltan(engine)
    assert "evento.id" in modelo.columnas_que_faltan(engine)


def test_crear_tablas_arregla_la_base(antigua):
    modelo.crear_tablas(antigua)
    assert modelo.columnas_que_faltan(antigua) == []


def test_el_aviso_dice_que_falta_y_que_hacer():
    aviso = modelo.aviso_base_desactualizada(["partido.origen"])
    assert "partido.origen" in aviso
    assert "pizarra_ingesta" in aviso
    assert "docker compose exec airflow python -c" in aviso
    assert "crear_tablas(" in aviso
    assert "..." not in aviso  # el comando está completo


def test_el_comando_construye_un_engine_que_funciona():
    # El comando usa la conexión de Airflow (`postgresql://`) cambiando el driver.
    url = "postgresql://pizarra:clave@postgres:5432/pizarra"
    assert "replace('postgresql://', 'postgresql+psycopg2://', 1)" in modelo.COMANDO_CREAR_TABLAS
    assert url.replace("postgresql://", "postgresql+psycopg2://", 1).startswith(
        "postgresql+psycopg2://"
    )


def test_la_api_da_503_salvo_en_salud(antigua, tmp_path):
    cliente = TestClient(
        api.crear_app(
            consultas=Consultas(antigua),
            llm=LLMFalso(),
            informes=tmp_path,
            proactivo=False,
        )
    )
    salud = cliente.get("/api/salud")
    assert salud.status_code == 200
    assert salud.json()["estado"] == "aviso"
    assert "partido.origen" in salud.json()["aviso"]
    for ruta in ("/api/partidos", "/api/partidos/1", "/api/torneo/ranking"):
        respuesta = cliente.get(ruta)
        assert respuesta.status_code == 503
        assert "partido.origen" in respuesta.json()["detail"]
    # Tras arreglar la base, la API vuelve a responder sin reiniciar.
    modelo.crear_tablas(antigua)
    assert cliente.get("/api/salud").json() == {"estado": "ok"}
    assert cliente.get("/api/partidos").status_code == 200


def test_la_api_al_dia_responde_ok(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    modelo.crear_tablas(engine)
    cliente = TestClient(
        api.crear_app(
            consultas=Consultas(engine), llm=LLMFalso(), informes=tmp_path, proactivo=False
        )
    )
    assert cliente.get("/api/salud").json() == {"estado": "ok"}


def _script(nombre):
    ruta = RAIZ / "scripts" / f"{nombre}.py"
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.mark.parametrize("nombre", ["evaluar", "precalentar"])
def test_los_scripts_salen_con_el_aviso(nombre, antigua, monkeypatch):
    script = _script(nombre)
    monkeypatch.setenv("PIZARRA_DB_URL", "sqlite://")
    monkeypatch.setattr(script, "Consultas", lambda url: Consultas(antigua))
    monkeypatch.setattr(script, "crear_llm", LLMFalso)
    argumentos = ["--partido", "3943043"]
    with pytest.raises(SystemExit) as salida:
        script.main(argumentos)
    mensaje = str(salida.value)
    assert "partido.origen" in mensaje
    assert "pizarra_ingesta" in mensaje
    assert "docker compose exec airflow python -c" in mensaje
