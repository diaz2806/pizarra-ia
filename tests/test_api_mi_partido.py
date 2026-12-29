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
from pizarra.ingesta import subida


@pytest.fixture(autouse=True)
def _sin_modelo_xg(monkeypatch):
    # Hermético: no depende de si hay un modelo de xG entrenado en `modelos/`.
    monkeypatch.setattr(subida, "hay_modelo_xg", lambda: False)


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


class _ModeloFijo:
    """Un modelo de xG de mentira: 0,2 en cada tiro."""

    def predecir(self, variables):
        return [0.2] * len(variables)


def test_un_partido_de_wyscout_con_modelo_tiene_xg_propio(cliente, monkeypatch):
    monkeypatch.setattr("pizarra.metricas.xg.cargar_modelo", lambda *a, **k: _ModeloFijo())
    partido_id = _subir(cliente).json()["partido_id"]
    resumen = cliente.get(f"/api/partidos/{partido_id}/metricas").json()["resumen"]["datos"]
    assert all(fila["fuente_xg"] == "propio" for fila in resumen)
    assert all(fila["xg"] == pytest.approx(0.2 * fila["tiros"], abs=0.01) for fila in resumen)
    tiros = cliente.get(f"/api/partidos/{partido_id}/tiros").json()["datos"]
    assert tiros and all(t["xg"] is None and t["xg_propio"] == 0.2 for t in tiros)
    assert all(t["fuente_xg"] == "propio" for t in tiros)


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


# --- POST /api/mi-partido/comprobar (T2102) ---

FIXTURES = Path(__file__).parent / "fixtures"


def _comprobar(cliente, ficheros):
    return cliente.post("/api/mi-partido/comprobar", files=ficheros)


def _por_metrica(cuerpo):
    return {m["metrica"]: m for m in cuerpo["metricas"]}


def test_comprobar_wyscout_dice_formato_equipos_eventos_y_sin_xg(cliente):
    respuesta = _comprobar(cliente, _ficheros())
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["formato"] == "wyscout"
    assert len(cuerpo["equipos"]) == 2
    assert cuerpo["eventos"] > 0
    xg = _por_metrica(cuerpo)["xG"]
    assert xg["calculable"] is False
    assert xg["motivo"] == "sin xG"


def test_comprobar_statsbomb_con_la_fixture_calcula_xg(cliente):
    ficheros = {
        "eventos": ("e.json", (FIXTURES / "eventos_3943043.json").read_bytes()),
        "alineaciones": ("a.json", (FIXTURES / "alineaciones_3943043.json").read_bytes()),
    }
    respuesta = _comprobar(cliente, ficheros)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["formato"] == "statsbomb"
    assert len(cuerpo["equipos"]) == 2
    assert _por_metrica(cuerpo)["xG"]["calculable"] is True


def test_comprobar_no_guarda_nada(cliente, tmp_path):
    assert _comprobar(cliente, _ficheros()).status_code == 200
    assert cliente.get("/api/mi-partido").json()["datos"] == []
    assert not (tmp_path / "datos").exists() or not any((tmp_path / "datos").rglob("*.pkl"))


def test_comprobar_un_json_invalido_da_un_422_claro(cliente):
    respuesta = _comprobar(cliente, {"eventos": ("e.json", b"esto no es json")})
    assert respuesta.status_code == 422
    assert "JSON" in respuesta.json()["detail"]


def test_comprobar_un_json_que_no_es_de_ningun_formato_da_un_422(cliente):
    respuesta = _comprobar(cliente, {"eventos": ("e.json", json.dumps([{"hola": 1}]).encode())})
    assert respuesta.status_code == 422
    assert "ningún formato" in respuesta.json()["detail"]


def test_comprobar_wyscout_sin_el_fichero_de_jugadores_dice_cual_falta(cliente):
    respuesta = _comprobar(cliente, _ficheros(jugadores=None))
    assert respuesta.status_code == 422
    assert "jugadores" in respuesta.json()["detail"]


def test_comprobar_un_duelo_mal_formado_no_da_un_500(cliente):
    # Revisión del 25/12: `duel.type: null` rompía con un AttributeError.
    eventos = json.loads((FIXTURES / "eventos_3943043.json").read_text(encoding="utf-8"))
    duelo = next(e for e in eventos if e["type"]["name"] == "Duel")
    duelo["duel"] = {"type": None}
    ficheros = {
        "eventos": ("e.json", json.dumps(eventos).encode()),
        "alineaciones": ("a.json", (FIXTURES / "alineaciones_3943043.json").read_bytes()),
    }

    assert _comprobar(cliente, ficheros).status_code == 200


# Revisión del 25/12: CSRF y tamaño antes de parsear
def test_una_subida_desde_otro_origen_se_rechaza(cliente):
    respuesta = cliente.post(
        "/api/mi-partido",
        data={"formato": "wyscout", **FORMULARIO},
        files=_ficheros(),
        headers={"Origin": "https://malicioso.example"},
    )

    assert respuesta.status_code == 403
    assert cliente.get("/api/mi-partido").json()["datos"] == []


def test_una_subida_desde_la_app_pasa(cliente):
    respuesta = cliente.post(
        "/api/mi-partido",
        data={"formato": "wyscout", **FORMULARIO},
        files=_ficheros(),
        headers={"Origin": api.ORIGEN_FRONTEND},
    )

    assert respuesta.status_code == 200, respuesta.text


def test_una_subida_demasiado_grande_se_corta_antes_de_leerla(cliente):
    respuesta = cliente.post(
        "/api/mi-partido",
        content=b"x",
        headers={
            "Content-Type": "multipart/form-data; boundary=x",
            "Content-Length": str(api.MAX_CUERPO_SUBIDA + 1),
        },
    )

    assert respuesta.status_code == 413


def test_comprobar_wyscout_con_modelo_dice_xg_propio(cliente, monkeypatch):
    monkeypatch.setattr(subida, "hay_modelo_xg", lambda: True)
    cuerpo = _comprobar(cliente, _ficheros()).json()
    assert _por_metrica(cuerpo)["xG propio"] == {"metrica": "xG propio", "calculable": True, "motivo": None}
    assert "xG" not in _por_metrica(cuerpo)
