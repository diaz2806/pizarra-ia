"""POST /api/mi-partido con `formato` (T1402): StatsBomb por defecto o Wyscout."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.consultas import Consultas
from pizarra.gold import modelo

WYSCOUT = Path(__file__).parent / "fixtures" / "wyscout_partido"
FORMULARIO = {"local": "Alfa", "visitante": "Beta", "fecha": "2018-03-18"}


@pytest.fixture
def cliente(tmp_path):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    modelo.crear_tablas(engine)
    yield TestClient(
        api.crear_app(
            consultas=Consultas(engine),
            datos=tmp_path / "datos",
            llm=LLMFalso(),
            informes=tmp_path / "informes",
            dormir=lambda segundos: None,
            proactivo=False,
        )
    )
    engine.dispose()


def _ficheros(**cambios):
    ficheros = {
        "eventos": ("eventos.json", (WYSCOUT / "eventos.json").read_bytes()),
        "partido": ("partido.json", (WYSCOUT / "partido.json").read_bytes()),
        "jugadores": ("jugadores.json", (WYSCOUT / "jugadores.json").read_bytes()),
    }
    for nombre, contenido in cambios.items():
        if contenido is None:
            del ficheros[nombre]
        else:
            ficheros[nombre] = (f"{nombre}.json", contenido)
    return ficheros


def _subir(cliente, ficheros=None, **formulario):
    return cliente.post(
        "/api/mi-partido",
        data={"formato": "wyscout", **FORMULARIO, **formulario},
        files=_ficheros() if ficheros is None else ficheros,
    )


def test_subir_un_partido_de_wyscout_lo_ingiere_y_se_lista(cliente):
    respuesta = _subir(cliente)
    assert respuesta.status_code == 200, respuesta.text
    partido_id = respuesta.json()["partido_id"]
    subidos = cliente.get("/api/mi-partido").json()["datos"]
    assert [p["id"] for p in subidos] == [partido_id]
    assert (subidos[0]["local"], subidos[0]["visitante"]) == ("Alfa", "Beta")


def test_un_partido_de_wyscout_no_trae_xg_y_la_api_lo_manda_como_null(cliente):
    partido_id = _subir(cliente).json()["partido_id"]
    resumen = cliente.get(f"/api/partidos/{partido_id}/metricas").json()["resumen"]["datos"]
    assert resumen and all(fila["tiros"] > 0 for fila in resumen)
    assert all(fila["xg"] is None for fila in resumen)
    assert all("tiros_con_xg" not in fila for fila in resumen)


def test_sin_formato_sigue_siendo_statsbomb(cliente):
    # Los ficheros de Wyscout no valen como StatsBomb: lo rechaza el validador, en español.
    respuesta = cliente.post(
        "/api/mi-partido",
        data=FORMULARIO,
        files={
            "eventos": _ficheros()["eventos"],
            "alineaciones": _ficheros()["partido"],
        },
    )
    assert respuesta.status_code == 422
    assert cliente.get("/api/mi-partido").json()["datos"] == []


def test_un_formato_desconocido_da_un_422(cliente):
    respuesta = _subir(cliente, formato="opta")
    assert respuesta.status_code == 422
    assert "statsbomb" in respuesta.json()["detail"]


def test_wyscout_sin_alguno_de_sus_ficheros_da_un_422_que_dice_cual(cliente):
    respuesta = cliente.post(
        "/api/mi-partido",
        data={"formato": "wyscout", **FORMULARIO},
        files=_ficheros(jugadores=None),
    )
    assert respuesta.status_code == 422
    assert "jugadores" in respuesta.json()["detail"]


def test_wyscout_con_un_fichero_que_no_es_de_wyscout_da_un_422(cliente):
    respuesta = _subir(cliente, _ficheros(partido=json.dumps({"hola": 1}).encode()))
    assert respuesta.status_code == 422
    assert "Wyscout" in respuesta.json()["detail"]
    assert cliente.get("/api/mi-partido").json()["datos"] == []


def test_wyscout_con_el_partido_en_una_lista_de_uno_tambien_vale(cliente):
    partido = json.loads((WYSCOUT / "partido.json").read_text(encoding="utf-8"))
    respuesta = _subir(cliente, _ficheros(partido=json.dumps([partido]).encode()))
    assert respuesta.status_code == 200, respuesta.text
