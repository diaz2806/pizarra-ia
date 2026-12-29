"""Adaptador de un partido de Wyscout (v2) a eventos y alineaciones de StatsBomb.

La entrada es lo que trae el dataset de Pappalardo et al. (ver `pizarra.ingesta.wyscout`):
la lista de eventos del partido, su entrada de `matches` (con `teamsData`) y `players`.
La salida es lo que pide `ingerir_subido`: la lista de eventos y la de alineaciones con
la forma de StatsBomb. Del pipeline en adelante no cambia nada.

Qué se conserva (la tabla completa, en `docs/formato-mi-partido.md`): pases, tiros,
duelos defensivos ganados, intercepciones, despejes, faltas, saques de esquina, de banda,
de puerta y de falta. El resto se descarta y se cuenta (`descartados` y un mensaje en el
log). Las coordenadas (0-100) pasan al campo de 120 x 80, como en `wyscout.py`.

Lo que Wyscout no da y aquí se aproxima:

- El receptor del pase: el jugador del siguiente evento del mismo equipo si cae en los
  `VENTANA_RECEPTOR` segundos siguientes, el pase fue preciso y no es el propio pasador.
- `shot.statsbomb_xg` no se rellena: los tiros salen sin xG.
- La formación se deduce de los puestos (`role`) de los diez jugadores de campo
  titulares (4 defensas, 4 medios y 2 delanteros dan 442); el puesto de cada jugador es
  el general (`Defender`, `Midfielder`, `Forward`), no el del partido.
- El dorsal no viene en el dataset: va a 0.
"""

import logging
import re
from collections import Counter

from pizarra.ingesta.wyscout import TAG_GOL, TAG_PRECISO, _en_campo, _punto

TAG_IMPRECISO = 1802
TAG_BLOQUEADO = 2101
TAG_INTERCEPCION = 1401
TAG_DUELO_GANADO = 703
TAG_ROJA, TAG_AMARILLA, TAG_SEGUNDA_AMARILLA = 1701, 1702, 1703
VENTANA_RECEPTOR = 5  # segundos

# `matchPeriod` -> (`period` de StatsBomb, minuto en el que empieza).
PERIODOS = {"1H": (1, 0), "2H": (2, 45), "E1": (3, 90), "E2": (4, 105), "P": (5, 120)}
PERIODOS_INICIO = {periodo: inicio for periodo, inicio in PERIODOS.values()}

# Identificadores de tipo de StatsBomb.
TIPOS = {
    "Starting XI": 35,
    "Substitution": 19,
    "Pass": 30,
    "Shot": 16,
    "Duel": 4,
    "Interception": 10,
    "Clearance": 9,
    "Foul Committed": 22,
    "Own Goal Against": 20,
    "Own Goal For": 25,
}

TAG_PROPIA_PUERTA = 102

# Los ids de equipo y de jugador de Wyscout se desplazan a un rango propio: sin esto un
# `wyId` que coincide con un id de StatsBomb heredaría el nombre y la selección de la
# Euro al cargar en Gold (`ON CONFLICT DO NOTHING`). Cabe en un entero de 32 bits.
DESPLAZAMIENTO_IDS = 1_000_000_000

# `subEventName` de un `Free Kick` de Wyscout -> (id, nombre) del tipo de jugada.
JUGADAS_PASE = {
    "Corner": (61, "Corner"),
    "Free kick": (62, "Free Kick"),
    "Free kick cross": (62, "Free Kick"),
    "Goal kick": (63, "Goal Kick"),
    "Throw in": (67, "Throw-in"),
}
JUGADAS_TIRO = {"Free kick shot": (62, "Free Kick"), "Penalty": (88, "Penalty")}
JUEGO_ABIERTO = (87, "Open Play")
# Tipo de jugada -> `play_pattern` del evento.
PATRONES = {
    "Corner": (2, "From Corner"),
    "Free Kick": (3, "From Free Kick"),
    "Throw-in": (4, "From Throw In"),
    "Goal Kick": (7, "From Goal Kick"),
}
REGULAR = (1, "Regular Play")

# Resultado del tiro según las etiquetas de Wyscout (el gol, el primero).
RESULTADOS_TIRO = (
    (TAG_GOL, (97, "Goal")),
    (TAG_PRECISO, (100, "Saved")),
    (TAG_BLOQUEADO, (96, "Blocked")),
)
FUERA = (98, "Off T")
INCOMPLETO = (9, "Incomplete")
TARJETAS = {
    TAG_ROJA: (5, "Red Card"),
    TAG_SEGUNDA_AMARILLA: (6, "Second Yellow"),
    TAG_AMARILLA: (7, "Yellow Card"),
}

# Puesto general de Wyscout (`role.code2`) -> posición de StatsBomb más cercana.
POSICIONES = {
    "GK": (1, "Goalkeeper"),
    "DF": (4, "Center Back"),
    "MD": (14, "Center Midfield"),
    "FW": (23, "Striker"),
}
LINEAS = ("DF", "MD", "FW")

registro = logging.getLogger(__name__)


def _etiquetas(evento):
    return {tag.get("id") for tag in evento.get("tags") or []}


def _clasificar(evento, etiquetas):
    """`(tipo de StatsBomb, jugada)` de un evento de Wyscout, o `None` si se descarta.

    `jugada` es `(id, nombre)` del tipo de jugada en pases y tiros, y `None` en el resto.
    """
    nombre, sub = evento.get("eventName"), evento.get("subEventName")
    if nombre == "Pass":
        return "Pass", None
    if nombre == "Shot":
        return "Shot", JUEGO_ABIERTO
    if nombre == "Free Kick":
        if sub in JUGADAS_PASE:
            return "Pass", JUGADAS_PASE[sub]
        if sub in JUGADAS_TIRO:
            return "Shot", JUGADAS_TIRO[sub]
        return None
    if nombre == "Foul":
        return "Foul Committed", None
    if nombre == "Duel":
        gana = sub == "Ground defending duel" and TAG_DUELO_GANADO in etiquetas
        return ("Duel", None) if gana else None
    if sub == "Clearance":
        return "Clearance", None
    if nombre == "Interception" or TAG_INTERCEPCION in etiquetas:
        return "Interception", None
    return None


def _segundos(evento):
    return float(evento.get("eventSec") or 0)


def _texto(valor):
    """El dataset público trae los nombres con los escapes sin resolver («Peri\\u0161i\\u0107»)."""
    if not valor or "\\u" not in valor:
        return valor
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), valor)


def _nombres(jugadores):
    nombres, puestos = {}, {}
    for jugador in jugadores:
        id_ = int(jugador["wyId"])
        completo = f"{jugador.get('firstName', '')} {jugador.get('lastName', '')}".strip()
        nombres[id_] = _texto(completo or jugador.get("shortName")) or f"Jugador {id_}"
        puestos[id_] = (jugador.get("role") or {}).get("code2")
    return nombres, puestos


def _equipos(partido, nombres_equipo):
    """`[(id, nombre, datos)]` con el local primero. Los nombres, de `nombres_equipo`
    (id -> nombre) o, si no, de la etiqueta del partido (`"Local - Visitante, 4 - 2"`)."""
    datos = partido.get("teamsData") or {}
    equipos = [(int(d.get("teamId", clave)), d) for clave, d in datos.items()]
    if len(equipos) != 2:
        raise ValueError(f"El partido de Wyscout debe tener dos equipos y trae {len(equipos)}.")
    equipos.sort(key=lambda par: par[1].get("side") != "home")
    nombres = {int(k): v for k, v in (nombres_equipo or {}).items()}
    # El dataset público escribe «France - Croatia, 4 - 2»: el marcador con espacios.
    etiqueta = re.match(r"^(.+?) - (.+), \d+ ?- ?\d+$", _texto(partido.get("label")) or "")
    de_etiqueta = {}
    if etiqueta:
        de_etiqueta = {equipos[0][0]: etiqueta.group(1), equipos[1][0]: etiqueta.group(2)}
    return [
        (id_, nombres.get(id_) or de_etiqueta.get(id_) or f"Equipo {id_}", d)
        for id_, d in equipos
    ]


def _formacion(titulares, puestos):
    """4-4-2 -> 442, con los puestos generales de los jugadores de campo."""
    cuentas = Counter(puestos.get(id_) for id_ in titulares)
    digitos = "".join(str(cuentas[linea]) for linea in LINEAS if cuentas[linea])
    return int(digitos) if digitos else 0


def _receptores(ordenados):
    """`{id del evento: id del jugador}` de los pases precisos con receptor deducido."""
    receptores = {}
    for i, evento in enumerate(ordenados):
        if TAG_PRECISO not in _etiquetas(evento) or evento.get("eventName") not in (
            "Pass",
            "Free Kick",
        ):
            continue
        for siguiente in ordenados[i + 1 :]:
            mismo_periodo = siguiente["matchPeriod"] == evento["matchPeriod"]
            if not mismo_periodo or _segundos(siguiente) - _segundos(evento) > VENTANA_RECEPTOR:
                break
            if siguiente.get("teamId") != evento.get("teamId") or not siguiente.get("playerId"):
                continue
            if siguiente["playerId"] != evento.get("playerId"):
                receptores[id(evento)] = siguiente["playerId"]
            break
    return receptores


def _tiempo(evento):
    periodo, inicio = PERIODOS[evento["matchPeriod"]]
    segundos = _segundos(evento)
    return periodo, inicio + int(segundos // 60), int(segundos % 60)


def _jugador(id_, nombres):
    return {"id": int(id_), "name": nombres.get(int(id_), f"Jugador {int(id_)}")}


def _evento(evento, tipo, jugada, receptor, equipos, nombres):
    """El evento de StatsBomb, o `None` si le falta una posición válida."""
    posiciones = evento.get("positions") or []
    usadas = posiciones[:2] if tipo == "Pass" else posiciones[:1]
    if not usadas or (tipo == "Pass" and len(usadas) < 2):
        return None
    if not all(_en_campo(posicion) for posicion in usadas):
        return None
    etiquetas = _etiquetas(evento)
    periodo, minuto, segundo = _tiempo(evento)
    resultado = {
        "type": {"id": TIPOS[tipo], "name": tipo},
        "period": periodo,
        "minute": minuto,
        "second": segundo,
        "team": {"id": int(evento["teamId"]), "name": equipos[int(evento["teamId"])]},
        "location": [round(c, 2) for c in _punto(posiciones[0])],
    }
    if evento.get("playerId"):
        resultado["player"] = _jugador(evento["playerId"], nombres)
    if tipo == "Pass":
        detalle = {"end_location": [round(c, 2) for c in _punto(posiciones[1])]}
        if TAG_IMPRECISO in etiquetas:
            detalle["outcome"] = {"id": INCOMPLETO[0], "name": INCOMPLETO[1]}
        if receptor is not None:
            detalle["recipient"] = _jugador(receptor, nombres)
        if jugada:
            detalle["type"] = {"id": jugada[0], "name": jugada[1]}
            if jugada[1] in PATRONES:
                resultado["play_pattern"] = dict(zip(("id", "name"), PATRONES[jugada[1]]))
        resultado["pass"] = detalle
    elif tipo == "Shot":
        salida = next((r for tag, r in RESULTADOS_TIRO if tag in etiquetas), FUERA)
        resultado["shot"] = {
            "outcome": {"id": salida[0], "name": salida[1]},
            "type": {"id": jugada[0], "name": jugada[1]},
        }
        if jugada[1] in PATRONES:
            resultado["play_pattern"] = dict(zip(("id", "name"), PATRONES[jugada[1]]))
    elif tipo == "Duel":
        resultado["duel"] = {
            "type": {"id": 11, "name": "Tackle"},
            "outcome": {"id": 4, "name": "Won"},
        }
    elif tipo == "Foul Committed":
        tarjeta = next((TARJETAS[tag] for tag in TARJETAS if tag in etiquetas), None)
        if tarjeta:
            resultado["foul_committed"] = {"card": {"id": tarjeta[0], "name": tarjeta[1]}}
    return resultado


def _titulares(datos):
    formacion = datos.get("formation") or {}
    once = [int(jugador["playerId"]) for jugador in formacion.get("lineup") or []]
    if not once:
        raise ValueError("Falta la alineación (`teamsData[...].formation.lineup`) del partido.")
    return once, formacion


def _starting_xi(equipo_id, nombre, datos, nombres, puestos):
    once, _ = _titulares(datos)
    campo = [id_ for id_ in once if puestos.get(id_) != "GK"]
    return {
        "type": {"id": TIPOS["Starting XI"], "name": "Starting XI"},
        "period": 1,
        "minute": 0,
        "second": 0,
        "team": {"id": equipo_id, "name": nombre},
        "tactics": {
            "formation": _formacion(campo, puestos),
            "lineup": [
                {
                    "player": _jugador(id_, nombres),
                    "position": dict(
                        zip(("id", "name"), POSICIONES.get(puestos.get(id_), POSICIONES["MD"]))
                    ),
                    "jersey_number": 0,
                }
                for id_ in once
            ],
        },
    }


def _cambio(equipo_id, nombre, cambio, nombres):
    minuto = int(cambio["minute"])
    # Un cambio al descanso (minuto 45) ya cuenta en la segunda parte.
    periodo = 1 if minuto < 45 else 2 if minuto < 90 else 3 if minuto < 105 else 4
    inicio = PERIODOS_INICIO[periodo]
    return (
        periodo,
        (minuto - inicio) * 60.0,
        {
            "type": {"id": TIPOS["Substitution"], "name": "Substitution"},
            "period": periodo,
            "minute": minuto,
            "second": 0,
            "team": {"id": equipo_id, "name": nombre},
            "player": _jugador(cambio["playerOut"], nombres),
            "substitution": {
                "outcome": {"id": 103, "name": "Tactical"},
                "replacement": _jugador(cambio["playerIn"], nombres),
            },
        },
    )


def _alineaciones(equipos, nombres):
    resultado = []
    for equipo_id, nombre, datos in equipos:
        once, formacion = _titulares(datos)
        banquillo = [int(j["playerId"]) for j in formacion.get("bench") or []]
        resultado.append(
            {
                "team_id": equipo_id,
                "team_name": nombre,
                "lineup": [
                    {
                        "player_id": id_,
                        "player_name": nombres.get(id_, f"Jugador {id_}"),
                        "jersey_number": 0,
                    }
                    for id_ in once + banquillo
                ],
            }
        )
    return resultado


def adaptar_partido(eventos, partido, jugadores, equipos=None):
    """Un partido de Wyscout como `(eventos, alineaciones, descartados)` de StatsBomb.

    - `eventos`: la lista de eventos del partido (`events_<liga>.json` ya filtrada por
      `matchId`).
    - `partido`: su entrada de `matches` (necesita `teamsData` con `side` y
      `formation.lineup`; `formation.substitutions` y `bench` son opcionales).
    - `jugadores`: la lista de `players` (al menos los del partido).
    - `equipos`: `{id de equipo: nombre}`; si falta, el nombre sale de `partido["label"]`.

    Devuelve los eventos con la forma de StatsBomb (con los dos `Starting XI`, los
    `Substitution` y el resto, en orden de juego), las alineaciones y un `Counter` con lo
    descartado (por `eventName / subEventName` o por el motivo). Lanza `ValueError` si
    falta la alineación o el partido no tiene dos equipos.
    """
    nombres, puestos = _nombres(jugadores)
    lista = _equipos(partido, equipos)
    nombre_de = {equipo_id: nombre for equipo_id, nombre, _ in lista}
    descartados = Counter()

    validos = []
    for evento in eventos:
        if evento.get("matchPeriod") not in PERIODOS or evento.get("teamId") not in nombre_de:
            descartados["sin periodo o equipo del partido"] += 1
        else:
            validos.append(evento)
    ordenados = sorted(validos, key=lambda e: (PERIODOS[e["matchPeriod"]][0], _segundos(e)))
    receptores = _receptores(ordenados)

    # (periodo, segundo dentro del periodo, 0 cambio / 1 evento, orden) -> evento.
    salida = []
    for orden, evento in enumerate(ordenados):
        if TAG_PROPIA_PUERTA in _etiquetas(evento):
            for adaptado in _propia_puerta(evento, nombre_de, nombres):
                adaptado["id"] = f"wyscout-{evento.get('id', orden)}-{adaptado['type']['id']}"
                periodo = PERIODOS[evento["matchPeriod"]][0]
                salida.append(((periodo, _segundos(evento), 1, orden), adaptado))
            continue
        clase = _clasificar(evento, _etiquetas(evento))
        if clase is None:
            descartados[f"{evento.get('eventName')} / {evento.get('subEventName')}"] += 1
            continue
        tipo, jugada = clase
        adaptado = _evento(
            evento, tipo, jugada, receptores.get(id(evento)), nombre_de, nombres
        )
        if adaptado is None:
            descartados[f"{tipo}: posición ausente o fuera del campo"] += 1
            continue
        adaptado["id"] = f"wyscout-{evento.get('id', orden)}"
        periodo = PERIODOS[evento["matchPeriod"]][0]
        salida.append(((periodo, _segundos(evento), 1, orden), adaptado))
    for equipo_id, nombre, datos in lista:
        cambios = (datos.get("formation") or {}).get("substitutions") or []
        for orden, cambio in enumerate(cambios):
            periodo, segundos, adaptado = _cambio(equipo_id, nombre, cambio, nombres)
            adaptado["id"] = f"wyscout-cambio-{equipo_id}-{cambio['playerIn']}"
            salida.append(((periodo, segundos, 0, orden), adaptado))
    salida.sort(key=lambda par: par[0])

    inicial = [_starting_xi(i, n, d, nombres, puestos) for i, n, d in lista]
    for titular in inicial:
        titular["id"] = f"wyscout-xi-{titular['team']['id']}"
    resultado = inicial + [adaptado for _, adaptado in salida]
    for indice, evento in enumerate(resultado, start=1):
        evento["index"] = indice

    registro.info(
        "Wyscout: %d eventos adaptados, %d descartados%s",
        sum(1 for _, e in salida if e["type"]["name"] != "Substitution"),
        sum(descartados.values()),
        (": " + ", ".join(f"{k} ({n})" for k, n in descartados.most_common()))
        if descartados
        else "",
    )
    alineaciones = _alineaciones(lista, nombres)
    _desplazar_ids(resultado, alineaciones)
    return resultado, alineaciones, descartados


def _propia_puerta(evento, equipos, nombres):
    """Un gol en propia puerta de Wyscout (etiqueta 102) como el par de StatsBomb:
    `Own Goal Against` del equipo que lo mete y `Own Goal For` del rival."""
    periodo, minuto, segundo = _tiempo(evento)
    posiciones = evento.get("positions") or []
    lugar = _punto(posiciones[0]) if posiciones and _en_campo(posiciones[0]) else (6.0, 40.0)
    propio = int(evento["teamId"])
    rival = next(id_ for id_ in equipos if id_ != propio)
    comun = {"period": periodo, "minute": minuto, "second": segundo}
    contra = {
        **comun,
        "type": {"id": TIPOS["Own Goal Against"], "name": "Own Goal Against"},
        "team": {"id": propio, "name": equipos[propio]},
        "location": [round(c, 2) for c in lugar],
    }
    if evento.get("playerId"):
        contra["player"] = _jugador(evento["playerId"], nombres)
    a_favor = {
        **comun,
        "type": {"id": TIPOS["Own Goal For"], "name": "Own Goal For"},
        "team": {"id": rival, "name": equipos[rival]},
        "location": [round(120 - lugar[0], 2), round(80 - lugar[1], 2)],
    }
    return [contra, a_favor]


def _desplazar_ids(eventos, alineaciones):
    """Suma `DESPLAZAMIENTO_IDS` a los ids de equipo y de jugador (ver la constante)."""

    def mover(objeto):
        if isinstance(objeto, dict) and isinstance(objeto.get("id"), int):
            objeto["id"] += DESPLAZAMIENTO_IDS

    for evento in eventos:
        mover(evento.get("team"))
        mover(evento.get("player"))
        mover((evento.get("pass") or {}).get("recipient"))
        mover((evento.get("substitution") or {}).get("replacement"))
        for jugador in (evento.get("tactics") or {}).get("lineup") or []:
            mover(jugador.get("player"))
    for equipo in alineaciones:
        equipo["team_id"] += DESPLAZAMIENTO_IDS
        for jugador in equipo["lineup"]:
            jugador["player_id"] += DESPLAZAMIENTO_IDS
