"""Observabilidad opcional con Langfuse: una traza por llamada al LLM y por herramienta.

Sin ``LANGFUSE_PUBLIC_KEY`` y ``LANGFUSE_SECRET_KEY`` no hace nada (no-op) y ni siquiera
importa ``langfuse``. Con ambas definidas se crea el cliente (``LANGFUSE_HOST`` o
``LANGFUSE_BASE_URL`` eligen el servidor; sin ellas, Langfuse Cloud). Las credenciales
solo van en variables de entorno, nunca en el código.

Es complementaria a los logs locales del Analista (``logs/analista``), que no se tocan.
Un fallo de Langfuse nunca rompe una petición: se ignora.

El cliente es cualquier objeto con ``start_as_current_observation(name=, as_type=,
input=)`` que devuelva un gestor de contexto con ``update(**campos)``, como el de la SDK
v3 de Langfuse (basada en OpenTelemetry). Los tests pasan un cliente simulado con
`usar_cliente`.
"""

import os
from contextlib import contextmanager

_cliente = None
_forzado = False  # `usar_cliente` fija el cliente y desactiva la lectura del entorno


def usar_cliente(cliente, forzar=True):
    """Fija el cliente (o `None` para desactivar). Pensado para los tests."""
    global _cliente, _forzado
    _cliente = cliente
    _forzado = forzar


def activa():
    """`True` si hay credenciales de Langfuse en el entorno o un cliente fijado."""
    if _forzado:
        return _cliente is not None
    return bool(
        os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")
    )


def _obtener_cliente():
    global _cliente
    if _forzado:
        return _cliente
    if _cliente is None and activa():
        try:
            from langfuse import Langfuse

            _cliente = Langfuse()  # lee LANGFUSE_* del entorno
        except Exception:  # sin la SDK instalada o mal configurada: no-op
            return None
    return _cliente


class Traza:
    """Lo que se anota en una traza; sin cliente no hace nada."""

    def __init__(self, observacion=None):
        self._observacion = observacion

    def actualizar(self, **campos):
        if self._observacion is None:
            return
        try:
            self._observacion.update(**campos)
        except Exception:
            pass


@contextmanager
def trazar(nombre, tipo="span", entrada=None, **metadatos):
    """Traza el bloque. `tipo`: ``generation`` (LLM), ``tool`` (herramienta) o ``span``.

    Si el bloque lanza una excepción queda anotada y se propaga igual.
    """
    cliente = _obtener_cliente() if activa() else None
    gestor = None
    traza = Traza()
    if cliente is not None:
        try:
            gestor = cliente.start_as_current_observation(
                name=nombre, as_type=tipo, input=entrada, metadata=metadatos or None
            )
            traza = Traza(gestor.__enter__())
        except Exception:
            gestor = None
    try:
        yield traza
    except BaseException as error:
        traza.actualizar(level="ERROR", status_message=str(error))
        if gestor is not None:
            try:
                gestor.__exit__(type(error), error, error.__traceback__)
            except Exception:
                pass
        raise
    else:
        if gestor is not None:
            try:
                gestor.__exit__(None, None, None)
            except Exception:
                pass


def vaciar():
    """Envía lo pendiente a Langfuse (útil al acabar un proceso corto)."""
    cliente = _cliente if (_forzado or activa()) else None
    flush = getattr(cliente, "flush", None)
    if callable(flush):
        try:
            flush()
        except Exception:
            pass
