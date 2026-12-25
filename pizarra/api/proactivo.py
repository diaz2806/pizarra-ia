"""El Analista explica solo las alertas del Observador, sin esperar a que se lo pidan.

Cuando el replay emite una alerta, se pone en cola y un único hilo la explica en
segundo plano (de una en una: el modelo local no da para más). Las explicaciones
verificadas se guardan (`pizarra.api.respuestas`), así que cada alerta se explica una
vez; `scripts/precalentar.py --alertas` las deja hechas de antemano.

El replay va preguntando qué explicaciones están listas y las manda a la app como
mensajes `explicacion`. Desactivar con `PIZARRA_PROACTIVO=0`.
"""

import logging
import queue
import threading

registro = logging.getLogger(__name__)


def clave_alerta(alerta):
    """Identifica una alerta dentro de su partido (lo mismo que `AlertaPedida`).

    Con `periodo`, la clave lo lleva: el 45:30 de la primera parte y el de la segunda son
    alertas distintas (como `claveDeAlerta` en la app desde #247).
    """
    vieja = _clave_sin_parte(alerta)
    periodo = getattr(alerta, "periodo", None)
    return f"{vieja} p{periodo}" if periodo else vieja


def claves_alerta(alerta):
    """Las claves con las que buscar una explicación guardada: la de ahora y, para las
    guardadas antes del 25/12 (sin parte), la vieja."""
    return list(dict.fromkeys([clave_alerta(alerta), _clave_sin_parte(alerta)]))


def _clave_sin_parte(alerta):
    return f"alerta {alerta.minuto}-{alerta.segundo} {alerta.tipo} {alerta.seleccion}"


def buscar_explicacion(explicadas, partido_id, alerta, modelo):
    """La explicación guardada de `alerta` con cualquiera de sus claves, o `None`."""
    for clave in claves_alerta(alerta):
        guardada = explicadas.buscar(partido_id, clave, modelo)
        if guardada is not None:
            return guardada
    return None


def alerta_pedida(alerta):
    """Qué alerta explica un mensaje `explicacion`; con `periodo`, para que la app no
    mezcle el mismo minuto de dos partes (#247)."""
    campos = ("minuto", "segundo", "tipo", "seleccion", "periodo")
    return {campo: getattr(alerta, campo, None) for campo in campos}


class Explicador:
    """Cola de alertas por explicar y explicaciones listas, por partido.

    `explicar(partido_id, alerta)` devuelve la respuesta como dict (o `None` si no hay
    que mostrarla). Con `en_hilo=False` explica en el momento: sirve en los tests.
    """

    def __init__(self, explicar, en_hilo=True):
        self._explicar = explicar
        self._en_hilo = en_hilo
        self._cola = queue.Queue()
        self._pedidas = set()
        self._listas = {}  # (partido_id, clave) -> respuesta
        self._cerrojo = threading.Lock()
        self._hilo = None

    def pedir(self, partido_id, alerta):
        """Pone `alerta` en cola si no está ya pedida o explicada."""
        clave = (partido_id, clave_alerta(alerta))
        with self._cerrojo:
            if clave in self._pedidas:
                return
            self._pedidas.add(clave)
        if not self._en_hilo:
            self._trabajar(partido_id, alerta)
            return
        self._cola.put((partido_id, alerta))
        with self._cerrojo:
            if self._hilo is None or not self._hilo.is_alive():
                self._hilo = threading.Thread(target=self._bucle, daemon=True)
                self._hilo.start()

    def lista(self, partido_id, alerta):
        """La explicación de `alerta` si ya está, o `None`."""
        with self._cerrojo:
            return self._listas.get((partido_id, clave_alerta(alerta)))

    def _bucle(self):
        while True:
            partido_id, alerta = self._cola.get()
            self._trabajar(partido_id, alerta)

    def _trabajar(self, partido_id, alerta):
        clave = (partido_id, clave_alerta(alerta))
        try:
            respuesta = self._explicar(partido_id, alerta)
        except Exception:  # noqa: BLE001  (una alerta sin explicar no para las demás)
            registro.exception("No se ha podido explicar la alerta %s", clave)
            respuesta = None
        with self._cerrojo:
            if respuesta is not None:
                self._listas[clave] = respuesta
            else:
                self._pedidas.discard(clave)  # se puede volver a pedir


def precalentar_alertas(partido_id, analista, explicadas, alertas, escribir=print):
    """Explica y guarda cada alerta que falte. Devuelve cuántas quedan verificadas."""
    from dataclasses import asdict

    verificadas = 0
    for numero, alerta in enumerate(alertas, 1):
        clave = clave_alerta(alerta)
        if buscar_explicacion(explicadas, partido_id, alerta, analista.modelo) is not None:
            escribir(f"[{numero}/{len(alertas)}] ya explicada: {clave}")
            verificadas += 1
            continue
        respuesta = asdict(analista.explicar(alerta, partido_id))
        explicadas.guardar(partido_id, clave, respuesta)
        verificadas += respuesta["verificada"]
        estado = "verificada" if respuesta["verificada"] else "sin verificar, no se guarda"
        escribir(f"[{numero}/{len(alertas)}] {estado}: {clave}")
    return verificadas
