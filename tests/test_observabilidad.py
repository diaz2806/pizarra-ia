"""Langfuse opcional: no-op sin variables y una traza por llamada al LLM y herramienta."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from pizarra import observabilidad
from pizarra.agentes.analista import Analista
from pizarra.agentes.llm import LLMCompatibleOpenAI, LLMFalso, RespuestaLLM
from tests.test_analista import llamada, pide
from tests.test_consultas import FINAL, consultas, engine  # noqa: F401  (fixtures)


class ClienteSimulado:
    def __init__(self):
        self.trazas = []

    @contextmanager
    def start_as_current_observation(self, name, as_type, input=None, metadata=None):
        traza = {"name": name, "as_type": as_type, "input": input, "metadata": metadata}
        self.trazas.append(traza)
        yield SimpleNamespace(update=lambda **campos: traza.update(campos))


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    observabilidad.usar_cliente(None, forzar=False)
    yield
    observabilidad.usar_cliente(None, forzar=False)


def test_sin_variables_es_un_no_op(consultas):
    assert not observabilidad.activa()
    llm = LLMFalso([pide(llamada()), "El PPDA de España fue 5,7."])

    respuesta = Analista(llm, consultas).responder("¿Quién presionó más?", FINAL)

    assert respuesta.texto == "El PPDA de España fue 5,7."
    with observabilidad.trazar("x") as traza:
        traza.actualizar(output=1)
    observabilidad.vaciar()


def test_con_variables_pero_sin_sdk_no_rompe(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk")
    monkeypatch.setitem(__import__("sys").modules, "langfuse", None)  # import falla

    with observabilidad.trazar("x") as traza:
        traza.actualizar(output=1)


def test_cada_llamada_al_llm_y_cada_herramienta_dejan_traza(consultas):
    cliente = ClienteSimulado()
    observabilidad.usar_cliente(cliente)
    llm = LLMFalso([pide(llamada()), "El PPDA de España fue 5,7."])

    Analista(llm, consultas).responder("¿Quién presionó más?", FINAL)

    tipos = [(t["as_type"], t["name"]) for t in cliente.trazas]
    assert tipos.count(("generation", "llm.LLMFalso")) == 2
    assert ("tool", "herramienta.metricas_partido") in tipos
    herramienta = next(t for t in cliente.trazas if t["as_type"] == "tool")
    assert herramienta["input"] == {"partido_id": FINAL}
    generacion = next(t for t in cliente.trazas if t["as_type"] == "generation")
    assert generacion["metadata"]["modelo"] == "falso"
    assert generacion["output"]["llamadas"] == ["metricas_partido"]


def test_el_llm_openai_anota_tokens_y_modelo():
    cliente = ClienteSimulado()
    observabilidad.usar_cliente(cliente)
    mensaje = SimpleNamespace(content="Hola", tool_calls=None)
    respuesta = SimpleNamespace(
        choices=[SimpleNamespace(message=mensaje)],
        usage=SimpleNamespace(prompt_tokens=7, completion_tokens=3),
    )
    falso = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **_: respuesta))
    )

    resultado = LLMCompatibleOpenAI(modelo="m", cliente=falso).conversar("s", [], [])

    assert isinstance(resultado, RespuestaLLM) and resultado.texto == "Hola"
    [traza] = cliente.trazas
    assert traza["model"] == "m"
    assert traza["usage_details"] == {"input": 7, "output": 3}


def test_un_error_queda_anotado_y_se_propaga():
    cliente = ClienteSimulado()
    observabilidad.usar_cliente(cliente)

    with pytest.raises(ValueError):
        with observabilidad.trazar("herramienta.x", "tool"):
            raise ValueError("mal")

    assert cliente.trazas[0]["level"] == "ERROR"
