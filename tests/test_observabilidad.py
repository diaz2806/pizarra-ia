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
    assert observabilidad._cliente is None  # sin variables no se crea cliente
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


# --- Cliente creado desde el entorno, fallos de Langfuse y vaciar ---


class LangfuseFalso(ClienteSimulado):
    creados = 0

    def __init__(self):
        super().__init__()
        LangfuseFalso.creados += 1
        self.vaciado = 0

    def flush(self):
        self.vaciado += 1


def con_entorno(monkeypatch, clase=LangfuseFalso):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk")
    monkeypatch.setitem(__import__("sys").modules, "langfuse", SimpleNamespace(Langfuse=clase))
    LangfuseFalso.creados = 0


def test_activa_pide_las_dos_claves(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk")
    assert not observabilidad.activa()
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk")
    assert observabilidad.activa()


def test_usar_cliente_none_desactiva_aunque_haya_variables(monkeypatch):
    con_entorno(monkeypatch)
    observabilidad.usar_cliente(None)

    assert not observabilidad.activa()
    with observabilidad.trazar("x"):
        pass
    assert LangfuseFalso.creados == 0


def test_con_variables_crea_el_cliente_una_sola_vez(monkeypatch):
    con_entorno(monkeypatch)

    with observabilidad.trazar("a", "span", entrada={"k": 1}, modelo="m") as traza:
        traza.actualizar(output="hecho")
    with observabilidad.trazar("b"):
        pass

    assert LangfuseFalso.creados == 1
    cliente = observabilidad._cliente
    assert [t["name"] for t in cliente.trazas] == ["a", "b"]
    assert cliente.trazas[0]["input"] == {"k": 1}
    assert cliente.trazas[0]["metadata"] == {"modelo": "m"}
    assert cliente.trazas[0]["output"] == "hecho"
    assert cliente.trazas[1]["metadata"] is None


def test_si_la_sdk_falla_al_crear_el_cliente_no_rompe(monkeypatch):
    class Roto:
        def __init__(self):
            raise RuntimeError("mal configurado")

    con_entorno(monkeypatch, Roto)

    with observabilidad.trazar("x") as traza:
        traza.actualizar(output=1)
    assert observabilidad._cliente is None


def test_si_abrir_la_observacion_falla_el_bloque_se_ejecuta():
    class Falla:
        def start_as_current_observation(self, **_):
            raise RuntimeError("sin red")

    observabilidad.usar_cliente(Falla())
    ejecutado = []

    with observabilidad.trazar("x") as traza:
        traza.actualizar(output=1)  # sin observación: no hace nada
        ejecutado.append(True)

    assert ejecutado == [True]


def _update_que_falla(**_):
    raise RuntimeError("update")


class GestorQueFallaAlCerrar:
    def __init__(self):
        self.saliendo = []

    def __enter__(self):
        return SimpleNamespace(update=_update_que_falla)

    def __exit__(self, tipo, error, traza):
        self.saliendo.append(tipo)
        raise RuntimeError("al cerrar")


class ClienteConGestorRoto:
    def __init__(self):
        self.gestor = GestorQueFallaAlCerrar()

    def start_as_current_observation(self, **_):
        return self.gestor


def test_un_fallo_al_cerrar_o_al_actualizar_se_ignora():
    cliente = ClienteConGestorRoto()
    observabilidad.usar_cliente(cliente)

    with observabilidad.trazar("ok") as traza:
        traza.actualizar(output=1)  # `update` lanza: se ignora
    assert cliente.gestor.saliendo == [None]

    with pytest.raises(ValueError, match="mal"):  # el error original sigue su camino
        with observabilidad.trazar("error"):
            raise ValueError("mal")
    assert cliente.gestor.saliendo == [None, ValueError]


def test_vaciar_envia_lo_pendiente_y_tolera_fallos():
    cliente = LangfuseFalso()
    observabilidad.usar_cliente(cliente)
    observabilidad.vaciar()
    assert cliente.vaciado == 1

    class FlushRoto:
        def flush(self):
            raise RuntimeError("sin red")

    observabilidad.usar_cliente(FlushRoto())
    observabilidad.vaciar()  # no propaga

    observabilidad.usar_cliente(ClienteSimulado())  # sin `flush`
    observabilidad.vaciar()


def test_vaciar_con_variables_usa_el_cliente_creado(monkeypatch):
    con_entorno(monkeypatch)
    with observabilidad.trazar("x"):
        pass

    observabilidad.vaciar()

    assert observabilidad._cliente.vaciado == 1
