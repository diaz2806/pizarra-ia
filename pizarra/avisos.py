"""Avisos por Telegram de un directo (ADR 0015).

`Avisos` manda cada alerta del Observador a un chat con `sendMessage` de la Bot API y,
si más tarde llega la explicación del Analista **verificada por el Crítico**, la manda como
respuesta al mismo mensaje. Es opcional: sin `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`,
`desde_entorno` devuelve `None` y el directo funciona igual.

- El texto que viene de los datos (nombres, descripciones, explicaciones) es contenido, no
  instrucciones: se limpia de caracteres de control y se manda como texto plano, sin
  `parse_mode`, así que Telegram no interpreta ningún formato ni enlace en él.
- Si Telegram falla, se registra (sin el token) y el directo sigue.
"""

import logging
import os
import time
import unicodedata

import httpx

from pizarra.api.proactivo import clave_alerta

registro = logging.getLogger(__name__)

URL_TELEGRAM = "https://api.telegram.org"
MAX_TEXTO = 4096  # límite de `sendMessage`
TIEMPO_ESPERA = 10  # segundos


def limpiar(texto):
    """Texto plano de una sola pieza: sin caracteres de control y con un máximo de longitud."""
    texto = "".join(
        c if c in "\n " or unicodedata.category(c)[0] != "C" else " " for c in str(texto)
    )
    texto = "\n".join(linea.strip() for linea in texto.splitlines()).strip()
    return texto if len(texto) <= MAX_TEXTO else texto[: MAX_TEXTO - 1] + "…"


def texto_alerta(alerta, marcador=None):
    """Marcador, minuto y descripción de la alerta. `marcador` es un texto ya hecho."""
    cabecera = f"{limpiar(marcador)} · " if marcador else ""
    return limpiar(f"{cabecera}min {alerta.minuto}\n{alerta.descripcion}")


def texto_explicacion(respuesta):
    """El `texto` de la respuesta del Analista (un `asdict` de `Respuesta`)."""
    return limpiar(respuesta.get("texto") or "")


class Avisos:
    """Cliente mínimo de Telegram. `cliente` debe tener `post(url, json=, timeout=)` como httpx."""

    def __init__(self, token, chat_id, cliente=None):
        self._token = token
        self._chat_id = chat_id
        self._cliente = cliente or httpx.Client()
        self._mensajes = {}  # clave de la alerta -> message_id

    def mandar(self, texto, responder_a=None):
        """Manda `texto`; devuelve el `message_id` o `None` si falla (queda registrado)."""
        carga = {"chat_id": self._chat_id, "text": limpiar(texto)}
        if responder_a is not None:
            carga["reply_to_message_id"] = responder_a
        try:
            respuesta = self._cliente.post(
                f"{URL_TELEGRAM}/bot{self._token}/sendMessage", json=carga, timeout=TIEMPO_ESPERA
            )
            respuesta.raise_for_status()
            return respuesta.json()["result"]["message_id"]
        except Exception as error:  # noqa: BLE001  (Telegram no puede parar el directo)
            # Solo el tipo: el texto de un error de httpx lleva la URL, y en ella el token.
            registro.warning("No se ha podido avisar por Telegram (%s)", type(error).__name__)
            return None

    def alerta(self, alerta, marcador=None):
        """Avisa de `alerta`; se acuerda del mensaje para responderle con la explicación."""
        identificador = self.mandar(texto_alerta(alerta, marcador))
        if identificador is not None:
            self._mensajes[clave_alerta(alerta)] = identificador
        return identificador

    def explicacion(self, alerta, respuesta):
        """Responde al aviso de `alerta` con su explicación, solo si el Crítico la verificó."""
        if not respuesta.get("verificada"):
            return None
        texto = texto_explicacion(respuesta)
        if not texto:
            return None
        # Sin aviso previo (falló o no existe) se manda suelta: la explicación sigue valiendo.
        return self.mandar(texto, self._mensajes.get(clave_alerta(alerta)))


def desde_entorno(leer=os.environ.get, cliente=None):
    """`Avisos` si existen `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`; si no, `None`."""
    token, chat = leer("TELEGRAM_BOT_TOKEN"), leer("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return None
    return Avisos(token, chat, cliente)


def vigilar(entregas, observador, avisos, partido_id, marcador=None, explicador=None,
            dormir=time.sleep, espera_final=0, cada=5):
    """Pasa las `entregas` de una `FuenteDirecto` por el Observador y manda los avisos.

    `marcador()` devuelve el texto del marcador (p. ej. «España 1-0 Italia»). Con
    `explicador` (como el de la API), pide explicar cada alerta y manda las que llegan
    verificadas; al terminar el partido espera hasta `espera_final` segundos por las que
    falten. Devuelve cuántas alertas ha visto.
    """
    pendientes = []
    vistas = 0

    def revisar():
        for alerta in list(pendientes):
            respuesta = explicador.lista(partido_id, alerta)
            if respuesta is not None:
                pendientes.remove(alerta)
                avisos.explicacion(alerta, respuesta)

    for clase, dato in entregas:
        if clase == "evento":
            alertas = observador.procesar(dato)
        elif clase == "estadisticas":
            alertas = observador.procesar_estadisticas(dato)
        else:
            alertas = []
        for alerta in alertas:
            vistas += 1
            avisos.alerta(alerta, marcador() if marcador else None)
            if explicador is not None:
                explicador.pedir(partido_id, alerta)
                pendientes.append(alerta)
        if explicador is not None:
            revisar()
    esperado = 0
    while explicador is not None and pendientes and esperado < espera_final:
        dormir(cada)
        esperado += cada
        revisar()
    return vistas


__all__ = ["Avisos", "desde_entorno", "limpiar", "texto_alerta", "vigilar"]
