"""Observador: alertas por reglas sobre el flujo de eventos de un partido. Sin LLM.

Las ventanas de tiempo se miden en tiempo de juego: el descanso no cuenta y el
descuento de una parte no se solapa con los primeros minutos de la siguiente.
La tanda de penaltis (`period` 5) no forma parte del juego y se ignora.

El porqué de cada regla y umbral está en `docs/adr/0003-reglas-del-observador.md`.
"""

from collections import deque
from dataclasses import dataclass

from pizarra.metricas.dominio import TRAMOS, X_ULTIMO_TERCIO
from pizarra.metricas.formaciones import _presentar as presentar_formacion

# `ocasion`: xG mínimo de un tiro que no es gol.
XG_OCASION = 0.3

# `expulsion`: tarjetas que echan a un jugador.
TARJETAS_EXPULSION = ("Red Card", "Second Yellow")

# `racha_tiros`: tiros seguidos de una selección y segundos en que deben caber.
TIROS_RACHA = 3
SEGUNDOS_RACHA = 6 * 60

# `cambio_dominio`: ventana en segundos, subida de field tilt (en puntos) y
# mínimo de pases en el último tercio, de ambas selecciones, en la ventana.
SEGUNDOS_VENTANA = 10 * 60
SUBIDA_FIELD_TILT = 25
PASES_MINIMOS = 15


@dataclass
class Alerta:
    """Algo relevante del partido, con las cifras que lo justifican."""

    minuto: int
    segundo: int
    tipo: str
    seleccion: str
    descripcion: str
    datos: dict


class Observador:
    """Sigue un partido evento a evento. Hace falta uno nuevo para cada partido.

    Los eventos son los de una `FuenteEventos` y deben llegar en orden de juego.
    """

    def __init__(self):
        self._vistos = set()
        self._reloj = 0  # segundos jugados desde el primer evento recibido
        self._anterior = None  # (period, segundo del marcador)
        self._tiros = deque(maxlen=TIROS_RACHA)  # (reloj, selección, id)
        self._pases = deque()  # (reloj, selección) de las dos últimas ventanas
        self._aviso_dominio = {}  # selección -> reloj de su última alerta
        self._formaciones = {}  # selección -> última formación conocida

    def procesar(self, evento):
        """Devuelve las alertas que provoca `evento` (normalmente ninguna).

        Un evento ya procesado no cuenta ni avisa otra vez.
        """
        if evento["period"] not in TRAMOS or evento["id"] in self._vistos:
            return []
        self._vistos.add(evento["id"])
        self._avanzar_reloj(evento)

        alertas = []
        if evento["tipo"] == "Shot":
            alertas += self._gol(evento)
            alertas += self._penalti(evento)
            alertas += self._ocasion(evento)
            alertas += self._racha_tiros(evento)
        elif evento["tipo"] == "Own Goal For":
            alertas += self._autogol(evento)
        elif evento["tipo"] in ("Foul Committed", "Bad Behaviour"):
            alertas += self._expulsion(evento)
        elif evento["tipo"] in ("Starting XI", "Tactical Shift"):
            alertas += self._cambio_sistema(evento)
        # `get`: un flujo sin ningún pase fallado no trae `pass_outcome`.
        elif (
            evento["tipo"] == "Pass"
            and evento.get("pass_outcome") is None
            and evento["x"] >= X_ULTIMO_TERCIO
        ):
            self._pases.append((self._reloj, evento["team"]))
        # Las ventanas se mueven con el reloj, así que se mira en cada evento.
        alertas += self._cambio_dominio(evento)
        return alertas

    def _avanzar_reloj(self, evento):
        period = evento["period"]
        segundo = evento["minute"] * 60 + evento["second"]
        if self._anterior is not None and self._anterior[0] == period:
            self._reloj += segundo - self._anterior[1]
        self._anterior = (period, segundo)

    def _gol(self, evento):
        if evento.get("shot_outcome") != "Goal":
            return []
        return [
            _alerta(
                evento,
                "gol",
                evento["team"],
                f"Gol de {evento['team']}",
                {
                    "evento_id": evento["id"],
                    "jugador": evento.get("player"),
                    "xg": evento.get("shot_statsbomb_xg"),
                },
            )
        ]

    def _autogol(self, evento):
        # `Own Goal For` es de la selección que suma el gol y no trae tiro ni xG.
        return [
            _alerta(
                evento,
                "gol",
                evento["team"],
                f"Gol de {evento['team']} en propia puerta del rival",
                {
                    "evento_id": evento["id"],
                    "jugador": evento.get("player"),
                    "xg": None,
                    "autogol": True,
                },
            )
        ]

    def _penalti(self, evento):
        if evento.get("shot_type") != "Penalty":
            return []
        return [
            _alerta(
                evento,
                "penalti",
                evento["team"],
                f"Penalti de {evento['team']}",
                {
                    "evento_id": evento["id"],
                    "jugador": evento.get("player"),
                    "xg": evento.get("shot_statsbomb_xg"),
                    "resultado": evento.get("shot_outcome"),
                },
            )
        ]

    def _ocasion(self, evento):
        xg = evento.get("shot_statsbomb_xg")
        if evento.get("shot_outcome") == "Goal" or xg is None or xg < XG_OCASION:
            return []
        return [
            _alerta(
                evento,
                "ocasion",
                evento["team"],
                f"Ocasión de {evento['team']} (xG {xg:.2f})",
                {
                    "evento_id": evento["id"],
                    "jugador": evento.get("player"),
                    "xg": xg,
                    "resultado": evento.get("shot_outcome"),
                },
            )
        ]

    def _expulsion(self, evento):
        tarjeta = tarjeta_de_expulsion(evento)
        if tarjeta is None:
            return []
        return [
            _alerta(
                evento,
                "expulsion",
                evento["team"],
                f"Expulsión en {evento['team']}",
                {
                    "evento_id": evento["id"],
                    "jugador": evento.get("player"),
                    "tarjeta": tarjeta,
                },
            )
        ]

    def _cambio_sistema(self, evento):
        """Avisa si la formación de un `Tactical Shift` difiere de la anterior.

        El `Starting XI` solo la anota. Sin formación anterior no hay cambio que
        afirmar.
        """
        formacion = evento.get("tactics_formation")
        if formacion is None:
            return []
        seleccion = evento["team"]
        anterior = self._formaciones.get(seleccion)
        self._formaciones[seleccion] = formacion
        if (
            evento["tipo"] != "Tactical Shift"
            or anterior is None
            or anterior == formacion
        ):
            return []
        return [
            _alerta(
                evento,
                "cambio_sistema",
                seleccion,
                f"{seleccion} cambia de sistema",
                {
                    "evento_id": evento["id"],
                    "formacion": presentar_formacion(formacion),
                    "formacion_anterior": presentar_formacion(anterior),
                },
            )
        ]

    def _racha_tiros(self, evento):
        seleccion = evento["team"]
        self._tiros.append((self._reloj, seleccion, evento["id"]))
        if len(self._tiros) < TIROS_RACHA:
            return []
        segundos = self._reloj - self._tiros[0][0]
        if segundos > SEGUNDOS_RACHA or any(t[1] != seleccion for t in self._tiros):
            return []
        ids = [t[2] for t in self._tiros]
        # Un tiro solo puede formar parte de una racha.
        self._tiros.clear()
        return [
            _alerta(
                evento,
                "racha_tiros",
                seleccion,
                f"{TIROS_RACHA} tiros seguidos de {seleccion}",
                {"tiros": TIROS_RACHA, "segundos": segundos, "evento_ids": ids},
            )
        ]

    def _cambio_dominio(self, evento):
        inicio_actual = self._reloj - SEGUNDOS_VENTANA
        inicio_anterior = inicio_actual - SEGUNDOS_VENTANA
        while self._pases and self._pases[0][0] <= inicio_anterior:
            self._pases.popleft()
        # Hasta que no se han jugado dos ventanas no hay con qué comparar.
        if inicio_anterior < 0:
            return []

        actual = [sel for reloj, sel in self._pases if reloj > inicio_actual]
        anterior = [sel for reloj, sel in self._pases if reloj <= inicio_actual]
        if len(actual) < PASES_MINIMOS or not anterior:
            return []

        alertas = []
        # Solo puede haber subido quien tiene pases en la ventana actual.
        for seleccion in sorted(set(actual)):
            ultima = self._aviso_dominio.get(seleccion)
            if ultima is not None and self._reloj - ultima < SEGUNDOS_VENTANA:
                continue
            tilt = 100 * actual.count(seleccion) / len(actual)
            tilt_anterior = 100 * anterior.count(seleccion) / len(anterior)
            if tilt - tilt_anterior < SUBIDA_FIELD_TILT:
                continue
            self._aviso_dominio[seleccion] = self._reloj
            alertas.append(
                _alerta(
                    evento,
                    "cambio_dominio",
                    seleccion,
                    f"{seleccion} gana dominio: field tilt del "
                    f"{tilt_anterior:.0f}% al {tilt:.0f}%",
                    {
                        "field_tilt": tilt,
                        "field_tilt_anterior": tilt_anterior,
                        "pases_ultimo_tercio": actual.count(seleccion),
                        "pases_ultimo_tercio_total": len(actual),
                        "pases_ultimo_tercio_anterior": anterior.count(seleccion),
                        "pases_ultimo_tercio_total_anterior": len(anterior),
                    },
                )
            )
        return alertas


def tarjeta_de_expulsion(evento):
    """La roja o segunda amarilla de `evento`, o `None` si no expulsa a nadie."""
    for columna in ("foul_committed_card", "bad_behaviour_card"):
        # `get`: sin ninguna tarjeta de ese origen, la columna no existe.
        tarjeta = evento.get(columna)
        if tarjeta in TARJETAS_EXPULSION:
            return tarjeta
    return None


def _alerta(evento, tipo, seleccion, descripcion, datos):
    """Alerta fechada en el minuto y segundo del evento que la dispara."""
    return Alerta(
        evento["minute"], evento["second"], tipo, seleccion, descripcion, datos
    )
