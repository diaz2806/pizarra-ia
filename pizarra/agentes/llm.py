"""Modelos de lenguaje detrás de una interfaz común, para cambiar sin tocar el resto.

El proveedor se elige con ``PIZARRA_LLM``:

- ``openai`` (por defecto): cualquier API compatible con OpenAI. Sin más variables,
  Ollama en local. Usa ``PIZARRA_LLM_URL``, ``PIZARRA_LLM_MODELO`` y, si el servidor
  la pide, ``PIZARRA_LLM_CLAVE``. ``PIZARRA_OLLAMA_NUM_CTX`` (8192) se envía como
  ``options.num_ctx``, pero la API compatible con OpenAI de Ollama lo ignora: el contexto
  se fija en el propio Ollama con la variable ``OLLAMA_CONTEXT_LENGTH`` (16384), porque
  su valor por defecto (4096) no da ni para el prompt del Analista.
- ``anthropic``: la API de Anthropic; el SDK lee ``ANTHROPIC_API_KEY``. El modelo
  también se cambia con ``PIZARRA_LLM_MODELO``.
- ``falso``: respuestas guionizadas, para los tests y para probar sin modelo.

Parámetros comunes, con su valor por defecto: ``PIZARRA_LLM_TEMPERATURA`` (0,2),
``PIZARRA_LLM_TIMEOUT`` (300 s) y ``PIZARRA_LLM_MAX_TOKENS`` (16000).

Los mensajes de una conversación son diccionarios:

- ``{"rol": "usuario", "texto": str}``
- ``{"rol": "asistente", "texto": str, "llamadas": [LlamadaHerramienta], "crudo": ...}``
- ``{"rol": "herramienta", "id": str, "contenido": str}``

Las herramientas son ``{"nombre": str, "descripcion": str, "parametros": JSON Schema}``.
Los SDK se importan al usarlos: los tests no los necesitan.
"""

import functools
import json
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from pizarra import observabilidad

URL_OLLAMA = "http://localhost:11434/v1"
MODELO_OLLAMA = "qwen3:4b-instruct-2507-q4_K_M"
MODELO_ANTHROPIC = "claude-opus-5-5"
MAX_TOKENS = 16000
TEMPERATURA = 0.2
# En CPU, con 16k de contexto, una vuelta del modelo local puede pasar de 2 minutos.
TIMEOUT = 300.0
NUM_CTX = 8192

# Algunos modelos locales (qwen3) mezclan su razonamiento con la respuesta.
RAZONAMIENTO = re.compile(r"<think>.*?</think>", re.DOTALL)


def _numero(variable, defecto, tipo):
    """`variable` de entorno como `tipo`; el valor por defecto si falta o no es válida."""
    try:
        return tipo(os.environ[variable])
    except (KeyError, ValueError):
        return defecto


def temperatura():
    return _numero("PIZARRA_LLM_TEMPERATURA", TEMPERATURA, float)


def timeout():
    return _numero("PIZARRA_LLM_TIMEOUT", TIMEOUT, float)


_timeout_del_entorno = timeout  # `conversar` tiene un parámetro `timeout` que lo tapa


def max_tokens():
    return _numero("PIZARRA_LLM_MAX_TOKENS", MAX_TOKENS, int)


def num_ctx():
    return _numero("PIZARRA_OLLAMA_NUM_CTX", NUM_CTX, int)


class TiempoAgotado(Exception):
    """La llamada al modelo ha superado su `timeout`."""


def _es_timeout(error):
    """Si `error` es un timeout del SDK (sin importarlo) o del sistema."""
    return isinstance(error, TimeoutError) or type(error).__name__ == "APITimeoutError"


@dataclass
class LlamadaHerramienta:
    id: str
    nombre: str
    argumentos: dict | None  # `None` si el modelo no ha escrito un JSON válido


@dataclass
class RespuestaLLM:
    texto: str = ""
    llamadas: list = field(default_factory=list)  # de LlamadaHerramienta
    # Contenido original del proveedor, para devolvérselo tal cual en el turno siguiente.
    crudo: object = None
    # Tokens que cuenta el proveedor; `None` si no los da.
    tokens_entrada: int | None = None
    tokens_salida: int | None = None


def _con_traza(conversar):
    """Envuelve `conversar` para anotar una traza de Langfuse (no-op si está apagado)."""

    @functools.wraps(conversar)
    def envuelto(
        self, sistema, mensajes, herramientas, usar_herramientas=True, timeout=None
    ):
        if not observabilidad.activa():
            return conversar(
                self, sistema, mensajes, herramientas, usar_herramientas, timeout
            )
        entrada = {"sistema": sistema, "mensajes": _resumir(mensajes)}
        with observabilidad.trazar(
            f"llm.{type(self).__name__}",
            "generation",
            entrada,
            modelo=self.modelo,
            temperatura=temperatura(),
            usar_herramientas=usar_herramientas,
        ) as traza:
            respuesta = conversar(
                self, sistema, mensajes, herramientas, usar_herramientas, timeout
            )
            traza.actualizar(
                output={
                    "texto": respuesta.texto,
                    "llamadas": [l.nombre for l in respuesta.llamadas],
                },
                model=self.modelo,
                usage_details={
                    "input": respuesta.tokens_entrada,
                    "output": respuesta.tokens_salida,
                },
            )
            return respuesta

    return envuelto


def _resumir(mensajes):
    """Los mensajes sin el contenido crudo del proveedor."""
    return [
        {k: v for k, v in m.items() if k not in ("crudo", "llamadas")}
        for m in mensajes
    ]


class LLM(ABC):
    modelo = "desconocido"

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "conversar" in cls.__dict__:
            cls.conversar = _con_traza(cls.__dict__["conversar"])

    @abstractmethod
    def conversar(
        self, sistema, mensajes, herramientas, usar_herramientas=True, timeout=None
    ):
        """Siguiente turno del modelo, como `RespuestaLLM`.

        Con `usar_herramientas=False` se le pide que responda sin llamarlas. Siguen
        declaradas porque la conversación puede contener llamadas anteriores.

        `timeout` (segundos) sustituye al de ``PIZARRA_LLM_TIMEOUT`` en esta llamada.
        Si se agota, lanza `TiempoAgotado`.
        """


class LLMFalso(LLM):
    """Devuelve en orden las `respuestas` dadas (`RespuestaLLM` o texto).

    Sin guion responde siempre lo mismo, sin cifras. `peticiones` guarda lo recibido.
    """

    TEXTO_SIN_GUION = "Respuesta del modelo falso: no hay lectura táctica."
    modelo = "falso"

    def __init__(self, respuestas=None):
        self._respuestas = None if respuestas is None else list(respuestas)
        self.peticiones = []

    def conversar(
        self, sistema, mensajes, herramientas, usar_herramientas=True, timeout=None
    ):
        self.peticiones.append(
            {
                "sistema": sistema,
                "mensajes": list(mensajes),
                "herramientas": herramientas,
                "usar_herramientas": usar_herramientas,
                "timeout": timeout,
            }
        )
        if self._respuestas is None:
            return RespuestaLLM(self.TEXTO_SIN_GUION)
        if not self._respuestas:
            raise AssertionError("LLMFalso: se ha agotado el guion")
        respuesta = self._respuestas.pop(0)
        if isinstance(respuesta, str):
            return RespuestaLLM(respuesta)
        return respuesta


class LLMCompatibleOpenAI(LLM):
    def __init__(self, url=None, modelo=None, cliente=None):
        self.modelo = modelo or os.environ.get("PIZARRA_LLM_MODELO") or MODELO_OLLAMA
        if cliente is None:
            from openai import OpenAI

            cliente = OpenAI(
                base_url=url or os.environ.get("PIZARRA_LLM_URL") or URL_OLLAMA,
                # Ollama no la comprueba, pero el SDK exige alguna.
                api_key=os.environ.get("PIZARRA_LLM_CLAVE") or "ollama",
                # Sin reintentos ocultos: cada llamada dura como mucho su timeout.
                max_retries=0,
            )
        self._cliente = cliente

    def conversar(
        self, sistema, mensajes, herramientas, usar_herramientas=True, timeout=None
    ):
        try:
            respuesta = self._pedir(
                sistema, mensajes, herramientas, usar_herramientas, timeout
            )
        except Exception as error:
            if _es_timeout(error):
                raise TiempoAgotado(str(error)) from error
            raise
        return self._respuesta(respuesta)

    def _pedir(self, sistema, mensajes, herramientas, usar_herramientas, timeout):
        return self._cliente.chat.completions.create(
            model=self.modelo,
            messages=[{"role": "system", "content": sistema}]
            + [self._mensaje(m) for m in mensajes],
            tools=[
                {
                    "type": "function",
                    "function": {
                        "name": h["nombre"],
                        "description": h["descripcion"],
                        "parameters": h["parametros"],
                    },
                }
                for h in herramientas
            ],
            tool_choice="auto" if usar_herramientas else "none",
            temperature=temperatura(),
            timeout=_timeout_del_entorno() if timeout is None else timeout,
            max_tokens=max_tokens(),
            # Sin esto Ollama usa un contexto pequeño y corta el prompt sin avisar.
            extra_body={"options": {"num_ctx": num_ctx()}},
        )

    @staticmethod
    def _respuesta(respuesta):
        mensaje = respuesta.choices[0].message
        uso = getattr(respuesta, "usage", None)
        return RespuestaLLM(
            RAZONAMIENTO.sub("", mensaje.content or "").strip(),
            [
                LlamadaHerramienta(
                    llamada.id,
                    llamada.function.name,
                    _argumentos(llamada.function.arguments),
                )
                for llamada in mensaje.tool_calls or []
            ],
            tokens_entrada=getattr(uso, "prompt_tokens", None),
            tokens_salida=getattr(uso, "completion_tokens", None),
        )

    @staticmethod
    def _mensaje(mensaje):
        if mensaje["rol"] == "usuario":
            return {"role": "user", "content": mensaje["texto"]}
        if mensaje["rol"] == "herramienta":
            return {
                "role": "tool",
                "tool_call_id": mensaje["id"],
                "content": mensaje["contenido"],
            }
        salida = {"role": "assistant", "content": mensaje["texto"]}
        if mensaje.get("llamadas"):
            salida["tool_calls"] = [
                {
                    "id": llamada.id,
                    "type": "function",
                    "function": {
                        "name": llamada.nombre,
                        "arguments": json.dumps(llamada.argumentos or {}),
                    },
                }
                for llamada in mensaje["llamadas"]
            ]
        return salida


class LLMAnthropic(LLM):
    def __init__(self, modelo=None, cliente=None):
        self.modelo = modelo or os.environ.get("PIZARRA_LLM_MODELO") or MODELO_ANTHROPIC
        if cliente is None:
            from anthropic import Anthropic

            cliente = Anthropic()
        self._cliente = cliente

    def conversar(
        self, sistema, mensajes, herramientas, usar_herramientas=True, timeout=None
    ):
        try:
            respuesta = self._pedir(
                sistema, mensajes, herramientas, usar_herramientas, timeout
            )
        except Exception as error:
            if _es_timeout(error):
                raise TiempoAgotado(str(error)) from error
            raise
        return self._respuesta(respuesta)

    def _pedir(self, sistema, mensajes, herramientas, usar_herramientas, timeout):
        return self._cliente.messages.create(
            model=self.modelo,
            max_tokens=max_tokens(),
            temperature=temperatura(),
            timeout=_timeout_del_entorno() if timeout is None else timeout,
            system=sistema,
            messages=self._mensajes(mensajes),
            tools=[
                {
                    "name": h["nombre"],
                    "description": h["descripcion"],
                    "input_schema": h["parametros"],
                }
                for h in herramientas
            ],
            tool_choice={"type": "auto" if usar_herramientas else "none"},
        )

    @staticmethod
    def _respuesta(respuesta):
        bloques = respuesta.content
        uso = getattr(respuesta, "usage", None)
        return RespuestaLLM(
            "".join(b.text for b in bloques if b.type == "text").strip(),
            [
                LlamadaHerramienta(b.id, b.name, b.input)
                for b in bloques
                if b.type == "tool_use"
            ],
            crudo=bloques,
            tokens_entrada=getattr(uso, "input_tokens", None),
            tokens_salida=getattr(uso, "output_tokens", None),
        )

    @staticmethod
    def _mensajes(mensajes):
        """Los resultados de herramientas y el texto seguido van en un mismo turno."""
        salida = []
        for mensaje in mensajes:
            if mensaje["rol"] == "asistente":
                # `crudo` conserva los bloques de razonamiento que la API exige.
                contenido = mensaje.get("crudo") or mensaje["texto"]
                salida.append({"role": "assistant", "content": contenido})
                continue
            if mensaje["rol"] == "herramienta":
                bloque = {
                    "type": "tool_result",
                    "tool_use_id": mensaje["id"],
                    "content": mensaje["contenido"],
                }
            else:
                bloque = {"type": "text", "text": mensaje["texto"]}
            if salida and salida[-1]["role"] == "user":
                salida[-1]["content"].append(bloque)
            else:
                salida.append({"role": "user", "content": [bloque]})
        return salida


PROVEEDORES = {
    "falso": LLMFalso,
    "openai": LLMCompatibleOpenAI,
    "anthropic": LLMAnthropic,
}


def crear_llm(proveedor=None, modelo=None):
    """El `LLM` de `proveedor` o, si no se indica, el de ``PIZARRA_LLM``.

    Con `modelo` usa ese modelo en lugar del de ``PIZARRA_LLM_MODELO``.
    """
    proveedor = proveedor or os.environ.get("PIZARRA_LLM") or "openai"
    if proveedor not in PROVEEDORES:
        raise ValueError(
            f"PIZARRA_LLM={proveedor!r} no existe; usa {', '.join(PROVEEDORES)}"
        )
    if modelo is None:
        return PROVEEDORES[proveedor]()
    if proveedor == "falso":
        llm = LLMFalso()
        llm.modelo = modelo
        return llm
    return PROVEEDORES[proveedor](modelo=modelo)


def _argumentos(texto):
    try:
        argumentos = json.loads(texto or "{}")
    except json.JSONDecodeError:
        return None
    return argumentos if isinstance(argumentos, dict) else None
