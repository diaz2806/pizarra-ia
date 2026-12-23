"""Respuestas guardadas del Analista y preguntas propuestas de la app."""

import json

from types import SimpleNamespace

from pizarra.api import respuestas
from pizarra.api.respuestas import Respuestas, clave, precalentar, propuestas

VERIFICADA = {"texto": "España ganó 2-1.", "verificada": True, "modelo": "m"}


def test_la_clave_ignora_mayusculas_tildes_y_signos():
    assert clave("¿Cómo presionó cada selección?") == clave("  como PRESIONO cada seleccion ")
    assert clave("¿Quién ganó?") != clave("¿Quién perdió?")


def test_guarda_solo_lo_verificado_y_del_mismo_modelo(tmp_path):
    guardadas = Respuestas(tmp_path)

    guardadas.guardar(7, "¿Quién ganó?", VERIFICADA)
    guardadas.guardar(7, "¿Tiros?", {**VERIFICADA, "verificada": False})

    assert guardadas.buscar(7, "quien gano", "m") == VERIFICADA
    assert guardadas.buscar(7, "¿Tiros?", "m") is None
    assert guardadas.buscar(7, "¿Quién ganó?", "otro") is None
    assert guardadas.buscar(8, "¿Quién ganó?", "m") is None


def test_un_fichero_roto_no_tumba_nada(tmp_path):
    (tmp_path / "7.json").write_text("{roto", encoding="utf-8")
    guardadas = Respuestas(tmp_path)

    assert guardadas.buscar(7, "¿Quién ganó?", "m") is None
    guardadas.guardar(7, "¿Quién ganó?", VERIFICADA)
    assert json.loads((tmp_path / "7.json").read_text(encoding="utf-8"))


def test_las_propuestas_son_cuatro_preguntas():
    preguntas = propuestas()

    assert len(preguntas) == 4
    assert all(isinstance(p, str) and p.endswith("?") for p in preguntas)


class AnalistaFalso:
    modelo = "m"

    def __init__(self):
        self.preguntas = []

    def responder(self, pregunta, partido_id):
        self.preguntas.append(pregunta)
        return SimpleNamespace(**{**VERIFICADA, "texto": pregunta, "verificada": "?" in pregunta})


def test_precalentar_no_repite_lo_guardado(tmp_path, monkeypatch):
    monkeypatch.setattr(respuestas, "asdict", vars)
    guardadas = Respuestas(tmp_path)
    analista = AnalistaFalso()

    assert precalentar(7, analista, guardadas, ["¿Una?", "Dos"], escribir=lambda _: None) == 1
    assert precalentar(7, analista, guardadas, ["¿Una?", "Dos"], escribir=lambda _: None) == 1
    assert analista.preguntas == ["¿Una?", "Dos", "Dos"]


def test_precalentar_alertas_no_repite_lo_guardado(tmp_path, monkeypatch):
    from pizarra.api import proactivo

    monkeypatch.setattr("dataclasses.asdict", vars)
    alerta = SimpleNamespace(minuto=46, segundo=9, tipo="gol", seleccion="Spain")

    class Analista:
        modelo = "m"
        veces = 0

        def explicar(self, alerta, partido_id):
            Analista.veces += 1
            return SimpleNamespace(texto="Gol de España.", verificada=True, modelo="m")

    explicadas = Respuestas(tmp_path)
    for _ in range(2):
        hechas = proactivo.precalentar_alertas(7, Analista(), explicadas, [alerta], lambda _: None)
        assert hechas == 1
    assert Analista.veces == 1
