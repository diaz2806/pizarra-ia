"""Fuentes de eventos: el puerto `FuenteEventos` y su adaptador de replay.

El resto del sistema solo debe depender de `FuenteEventos`: así el replay se podrá
cambiar por una fuente en directo sin tocar a quien consume los eventos.
"""

import time
from abc import ABC, abstractmethod

ORDEN = ["period", "minute", "second", "index"]


class FuenteEventos(ABC):
    """Flujo de eventos de un partido.

    Al iterarla entrega, en orden de juego, un diccionario por evento con las
    columnas de Silver como claves y `None` en los datos que el evento no tiene.
    """

    @abstractmethod
    def __iter__(self):
        """Va entregando los eventos a medida que ocurren."""


class ReplaySource(FuenteEventos):
    """Reproduce un partido ya jugado como si fuera en directo.

    - `eventos`: DataFrame Silver de un partido (`eventos_silver`).
    - `velocidad`: 1 es tiempo real; 10, diez veces más rápido.
    - `desde_minuto`: empieza en el primer evento de ese minuto del marcador y sigue
      hasta el final. El 45 incluye por tanto el descuento de la primera parte.
    - `dormir`: recibe los segundos que hay que esperar antes de cada evento.

    Entre una parte y la siguiente no se espera: el descanso no está en los datos.
    """

    def __init__(self, eventos, velocidad=10, desde_minuto=0, dormir=time.sleep):
        if velocidad <= 0:
            raise ValueError(f"La velocidad debe ser mayor que 0, no {velocidad}")
        ordenados = eventos.sort_values(ORDEN)
        ordenados = ordenados[(ordenados["minute"] >= desde_minuto).cummax()]
        self._eventos = _registros(ordenados)
        self._velocidad = velocidad
        self._dormir = dormir

    def __iter__(self):
        anterior = None
        for evento in self._eventos:
            if anterior is not None and evento["period"] == anterior["period"]:
                espera = _segundos(evento) - _segundos(anterior)
                if espera > 0:
                    self._dormir(espera / self._velocidad)
            anterior = evento
            # Copia: quien consume no debe alterar las siguientes reproducciones.
            yield dict(evento)


def _registros(eventos):
    """Una fila por evento, como diccionario y con `None` en los huecos."""
    # Sin `astype(object)` los huecos saldrían como NaN o pd.NA según la columna.
    return eventos.astype(object).where(eventos.notna(), None).to_dict("records")


ESTADOS_FINALES = ("FT", "AET", "PEN")  # ADR 0015: al llegar a uno, el directo acaba


# Segundos sin una lectura nueva tras los que se da el directo por parado.
SIN_NOTICIAS = 15 * 60
ESTADO_SIN_DATOS = "SIN_DATOS"


class FuenteDirecto(FuenteEventos):
    """Sigue un partido en directo releyendo lo que graba `scripts/directo.py` (ADR 0015).

    - `leer_eventos()`: DataFrame Silver del partido hasta ahora (vacío o `None` si aún
      no hay nada).
    - `leer_estado()`: `{"estado": "2H", "minuto": 63}`, el estado de API-Football.
    - `leer_estadisticas()`: la última instantánea de estadísticas
      (`Observador.procesar_estadisticas`) o `None` si no hay ninguna.
    - `cada`: segundos entre una lectura y la siguiente; `dormir` los espera.

    En cada vuelta lee el estado, los eventos y las estadísticas, entrega lo nuevo y,
    si el estado es final (`ESTADOS_FINALES`), termina. Se lee el estado antes que los
    eventos: así, cuando es final, ya están todos los eventos que va a haber.

    Al iterarla (puerto `FuenteEventos`) entrega solo los eventos, en orden de juego,
    sin repetir ninguno. `entregas()` entrega además el estado y las estadísticas.

    Si el estado trae `actualizado` (la hora de la última lectura) y no cambia en
    `sin_noticias` segundos, `scripts/directo.py` se ha parado (cupo, un fallo, Ctrl+C):
    se entrega el estado `SIN_DATOS` y se termina, en vez de esperar para siempre. En el
    descanso el script lee cada 5 minutos, así que el margen por defecto (15) sobra.
    """

    def __init__(
        self,
        leer_eventos,
        leer_estado,
        leer_estadisticas,
        cada=5,
        dormir=time.sleep,
        sin_noticias=SIN_NOTICIAS,
    ):
        if cada <= 0:
            raise ValueError(f"`cada` debe ser mayor que 0, no {cada}")
        self._sin_noticias = sin_noticias
        self._leer_eventos = leer_eventos
        self._leer_estado = leer_estado
        self._leer_estadisticas = leer_estadisticas
        self._cada = cada
        self._dormir = dormir

    def entregas(self):
        """Pares `(clase, dato)`: `evento` (uno por evento nuevo), `estadisticas` (solo
        si cambian) y `estado` (en cada vuelta, después de lo anterior)."""
        entregados = set()
        ultima = None
        actualizado, quieto = None, 0
        while True:
            estado = dict(self._leer_estado())
            if "actualizado" in estado:
                nuevo = estado.pop("actualizado")
                quieto = quieto + self._cada if nuevo == actualizado else 0
                actualizado = nuevo
            eventos = self._leer_eventos()
            if eventos is not None and len(eventos):
                for evento in _registros(eventos.sort_values(ORDEN)):
                    if evento["id"] not in entregados:
                        entregados.add(evento["id"])
                        yield "evento", evento
            instantanea = self._leer_estadisticas()
            if instantanea is not None and instantanea != ultima:
                ultima = instantanea
                yield "estadisticas", dict(instantanea)
            if quieto >= self._sin_noticias and estado["estado"] not in ESTADOS_FINALES:
                yield "estado", {**estado, "estado": ESTADO_SIN_DATOS}
                return
            yield "estado", dict(estado)
            if estado["estado"] in ESTADOS_FINALES:
                return
            self._dormir(self._cada)

    def __iter__(self):
        for clase, dato in self.entregas():
            if clase == "evento":
                yield dato


def _segundos(evento):
    """Segundo del marcador en que ocurre el evento."""
    return evento["minute"] * 60 + evento["second"]
