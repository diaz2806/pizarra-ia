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
        # Sin esto los huecos saldrían como NaN o pd.NA según la columna.
        sin_huecos = ordenados.astype(object).where(ordenados.notna(), None)
        self._eventos = sin_huecos.to_dict("records")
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


def _segundos(evento):
    """Segundo del marcador en que ocurre el evento."""
    return evento["minute"] * 60 + evento["second"]
