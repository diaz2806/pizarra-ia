"""Observador: alertas por reglas sobre el flujo de eventos de un partido. Sin LLM.

Las ventanas de tiempo se miden en tiempo de juego: el descanso no cuenta y el
descuento de una parte no se solapa con los primeros minutos de la siguiente.
La tanda de penaltis (`period` 5) no forma parte del juego y se ignora.

El porqué de cada regla y umbral está en `docs/adr/0003-reglas-del-observador.md`.
"""

from collections import deque
from dataclasses import dataclass

import pandas as pd

from pizarra.metricas.dominio import TRAMOS, X_ULTIMO_TERCIO
from pizarra.metricas.formaciones import _presentar as presentar_formacion
from pizarra.metricas.xt import _con_xt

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

# `amenaza_sostenida` (ADR 0008): ventana en segundos y suma de xT de una selección
# en ella que hay que superar. Avisa como mucho una vez por ventana y selección.
SEGUNDOS_AMENAZA = 5 * 60
XT_AMENAZA = 0.30

# `asedio_directo` (ADR 0015): córners y tiros a puerta que un equipo debe sumar en
# `SEGUNDOS_ASEDIO` de juego. Avisa como mucho una vez por ventana y equipo.
CORNERS_ASEDIO = 3
TIROS_PUERTA_ASEDIO = 2
SEGUNDOS_ASEDIO = 10 * 60


@dataclass
class Alerta:
    """Algo relevante del partido, con las cifras que lo justifican."""

    minuto: int
    segundo: int
    tipo: str
    seleccion: str
    descripcion: str
    datos: dict
    # La parte (1-4): sin ella, el 46' de la primera y el de la segunda no se distinguen.
    periodo: int | None = None


class Observador:
    """Sigue un partido evento a evento. Hace falta uno nuevo para cada partido.

    Los eventos son los de una `FuenteEventos` y deben llegar en orden de juego.
    """

    def __init__(self, rejilla=None, xt_por_evento=None):
        """`rejilla` es la de `gold.xt_rejilla` (array COLUMNAS x FILAS).

        `amenaza_sostenida` necesita el xT de cada acción. Sale de `xt_por_evento`
        (id de evento -> xT, ver `xt_de_eventos`) o, si no está, de `rejilla`. Sin
        ninguna de las dos la regla no avisa: una rejilla no se puede entrenar con
        un flujo parcial.
        """
        self._rejilla = rejilla
        self._xt_por_evento = xt_por_evento or {}
        self._amenazas = deque()  # (reloj, selección, xt, minuto) de la ventana
        self._aviso_amenaza = {}  # selección -> reloj de su última alerta
        self._vistos = set()
        self._reloj = 0  # segundos jugados desde el primer evento recibido
        self._anterior = None  # (period, segundo del marcador)
        self._tiros = deque(maxlen=TIROS_RACHA)  # (reloj, selección, id)
        self._pases = deque()  # (reloj, selección) de las dos últimas ventanas
        self._aviso_dominio = {}  # selección -> reloj de su última alerta
        self._formaciones = {}  # selección -> última formación conocida
        # Estado de `procesar_estadisticas`, con su propio reloj: las lecturas y los
        # eventos de un directo no llegan al mismo ritmo.
        self._reloj_estadisticas = 0
        self._anterior_estadisticas = None  # (periodo, segundo del marcador)
        self._totales_tiros = {}  # selección -> total de tiros de la lectura anterior
        self._tiros_directo = deque(maxlen=TIROS_RACHA)  # (reloj, selección, total)
        self._lecturas = deque()  # (reloj, {selección: estadísticas}) de la ventana
        self._aviso_asedio = {}  # selección -> reloj de su última alerta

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
        if (
            evento["tipo"] == "Pass"
            and evento.get("pass_outcome") is None
            and evento["x"] >= X_ULTIMO_TERCIO
        ):
            self._pases.append((self._reloj, evento["team"]))
        if evento["tipo"] in ("Pass", "Carry"):
            self._anotar_amenaza(evento)
        # Las ventanas se mueven con el reloj, así que se mira en cada evento.
        alertas += self._cambio_dominio(evento)
        alertas += self._amenaza(evento)
        return alertas

    def procesar_estadisticas(self, instantanea):
        """Devuelve las alertas que provoca una lectura de estadísticas del directo.

        `instantanea` es `{"minuto", "segundo", "periodo", "por_seleccion": {nombre:
        {clave: valor}}}` con los totales acumulados (`tiros`, `tiros_a_puerta`,
        `corners`). La primera lectura solo fija la base: un directo que se sigue
        desde mitad de partido no avisa de lo ya jugado.

        Reglas (ADR 0015):
        - `racha_tiros_directo`: `TIROS_RACHA` tiros seguidos de un equipo en
          `SEGUNDOS_RACHA`, contando la subida del total de tiros entre lecturas.
          Como `racha_tiros`, un tiro solo forma parte de una racha. Un tiro rival
          en medio la corta. Todos los tiros de una lectura comparten su reloj.
        - `asedio_directo`: al menos `CORNERS_ASEDIO` córners y `TIROS_PUERTA_ASEDIO`
          tiros a puerta de un equipo en `SEGUNDOS_ASEDIO` de juego (se compara con
          la lectura más antigua de la ventana). No repite hasta que acaba la ventana.

        No existen en directo `cambio_dominio` (necesita la posición de cada pase,
        para el field tilt) ni `amenaza_sostenida` (necesita el xT, que sale de las
        coordenadas): la API no las da.
        """
        if instantanea["periodo"] not in TRAMOS:
            return []
        segundo = instantanea["minuto"] * 60 + instantanea["segundo"]
        periodo = instantanea["periodo"]
        if self._anterior_estadisticas is not None and self._anterior_estadisticas[0] == periodo:
            self._reloj_estadisticas += max(0, segundo - self._anterior_estadisticas[1])
        self._anterior_estadisticas = (periodo, segundo)

        por_seleccion = instantanea["por_seleccion"]
        primera = not self._totales_tiros and not self._lecturas
        while (
            self._lecturas
            and self._reloj_estadisticas - self._lecturas[0][0] > SEGUNDOS_ASEDIO
        ):
            self._lecturas.popleft()
        alertas = []
        if not primera:
            alertas += self._racha_tiros_directo(instantanea, por_seleccion)
            alertas += self._asedio_directo(instantanea, por_seleccion)
        for seleccion, estadisticas in por_seleccion.items():
            if estadisticas.get("tiros") is not None:
                self._totales_tiros[seleccion] = estadisticas["tiros"]
        self._lecturas.append((self._reloj_estadisticas, por_seleccion))
        return alertas

    def _racha_tiros_directo(self, instantanea, por_seleccion):
        alertas = []
        for seleccion in sorted(por_seleccion):
            total = por_seleccion[seleccion].get("tiros")
            anterior = self._totales_tiros.get(seleccion)
            if total is None or anterior is None:
                continue
            for n in range(int(anterior) + 1, int(total) + 1):
                self._tiros_directo.append((self._reloj_estadisticas, seleccion, n))
                if len(self._tiros_directo) < TIROS_RACHA:
                    continue
                primero = self._tiros_directo[0]
                segundos = self._reloj_estadisticas - primero[0]
                if segundos > SEGUNDOS_RACHA or any(
                    t[1] != seleccion for t in self._tiros_directo
                ):
                    continue
                self._tiros_directo.clear()
                alertas.append(
                    _alerta_lectura(
                        instantanea,
                        "racha_tiros_directo",
                        seleccion,
                        f"{TIROS_RACHA} tiros seguidos de {seleccion}",
                        {
                            "tiros": TIROS_RACHA,
                            "tiros_inicio": primero[2] - 1,
                            "tiros_fin": n,
                            "segundos": segundos,
                        },
                    )
                )
        return alertas

    def _asedio_directo(self, instantanea, por_seleccion):
        if not self._lecturas:
            return []
        base = self._lecturas[0][1]
        alertas = []
        for seleccion in sorted(por_seleccion):
            ultima = self._aviso_asedio.get(seleccion)
            if ultima is not None and self._reloj_estadisticas - ultima < SEGUNDOS_ASEDIO:
                continue
            ahora, antes = por_seleccion[seleccion], base.get(seleccion)
            if antes is None:
                continue
            claves = ("corners", "tiros_a_puerta", "tiros")
            if any(ahora.get(c) is None or antes.get(c) is None for c in claves):
                continue
            corners = ahora["corners"] - antes["corners"]
            a_puerta = ahora["tiros_a_puerta"] - antes["tiros_a_puerta"]
            if corners < CORNERS_ASEDIO or a_puerta < TIROS_PUERTA_ASEDIO:
                continue
            self._aviso_asedio[seleccion] = self._reloj_estadisticas
            alertas.append(
                _alerta_lectura(
                    instantanea,
                    "asedio_directo",
                    seleccion,
                    f"{seleccion} asedia: {corners} córners y {a_puerta} tiros a puerta "
                    "en los últimos minutos",
                    {
                        "corners": corners,
                        "corners_inicio": antes["corners"],
                        "corners_fin": ahora["corners"],
                        "tiros_a_puerta": a_puerta,
                        "tiros_a_puerta_inicio": antes["tiros_a_puerta"],
                        "tiros_a_puerta_fin": ahora["tiros_a_puerta"],
                        "tiros_inicio": antes["tiros"],
                        "tiros_fin": ahora["tiros"],
                    },
                )
            )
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

    def _xt(self, evento):
        """xT de un pase o conducción, o `None` si no se puede calcular."""
        if evento["id"] in self._xt_por_evento:
            return self._xt_por_evento[evento["id"]]
        if self._rejilla is None:
            return None
        return _xt_de_evento(evento, self._rejilla)

    def _anotar_amenaza(self, evento):
        xt = self._xt(evento)
        if xt is not None and xt > 0:
            self._amenazas.append((self._reloj, evento["team"], xt, evento["minute"]))

    def _amenaza(self, evento):
        """Avisa si una selección suma más de `XT_AMENAZA` en `SEGUNDOS_AMENAZA`.

        `acciones` son las que suman xT (> 0) dentro de la ventana.
        """
        inicio = self._reloj - SEGUNDOS_AMENAZA
        while self._amenazas and self._amenazas[0][0] <= inicio:
            self._amenazas.popleft()

        alertas = []
        for seleccion in sorted({a[1] for a in self._amenazas}):
            ultima = self._aviso_amenaza.get(seleccion)
            if ultima is not None and self._reloj - ultima < SEGUNDOS_AMENAZA:
                continue
            propias = [a for a in self._amenazas if a[1] == seleccion]
            xt = sum(a[2] for a in propias)
            if xt <= XT_AMENAZA:
                continue
            self._aviso_amenaza[seleccion] = self._reloj
            desde, hasta = propias[0][3], propias[-1][3]
            alertas.append(
                _alerta(
                    evento,
                    "amenaza_sostenida",
                    seleccion,
                    f"{seleccion} mantiene la amenaza: xT {xt:.2f} en "
                    f"{len(propias)} acciones entre los minutos {desde} y {hasta}",
                    {
                        "xt": round(xt, 3),
                        "desde_minuto": desde,
                        "hasta_minuto": hasta,
                        "acciones": len(propias),
                    },
                )
            )
        return alertas


def _xt_de_evento(evento, rejilla):
    """xT de un solo evento con `rejilla`; 0 si no es un movimiento completo."""
    return float(_con_xt(pd.DataFrame([evento]), rejilla)["xt"].sum())


def xt_de_eventos(eventos, rejilla=None):
    """Diccionario id de evento -> xT de cada pase y conducción de `eventos`.

    `eventos` es el DataFrame Silver del partido. Sin `rejilla`, se entrena con él
    (solo compara dentro de ese partido, ver `pizarra.metricas.xt`).
    """
    mov = _con_xt(eventos, rejilla)
    return dict(zip(eventos.loc[mov.index, "id"], mov["xt"]))


def tarjeta_de_expulsion(evento):
    """La roja o segunda amarilla de `evento`, o `None` si no expulsa a nadie."""
    for columna in ("foul_committed_card", "bad_behaviour_card"):
        # `get`: sin ninguna tarjeta de ese origen, la columna no existe.
        tarjeta = evento.get(columna)
        if tarjeta in TARJETAS_EXPULSION:
            return tarjeta
    return None


def _alerta_lectura(instantanea, tipo, seleccion, descripcion, datos):
    """Alerta fechada en el minuto y segundo de la lectura de estadísticas."""
    return Alerta(
        instantanea["minuto"], instantanea["segundo"], tipo, seleccion, descripcion,
        datos, instantanea["periodo"]
    )


def _alerta(evento, tipo, seleccion, descripcion, datos):
    """Alerta fechada en el minuto y segundo del evento que la dispara."""
    return Alerta(
        evento["minute"], evento["second"], tipo, seleccion, descripcion, datos,
        evento.get("period")
    )
