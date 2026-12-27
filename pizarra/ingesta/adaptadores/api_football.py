"""Adaptador de un partido de API-Football (v3) a eventos y alineaciones de StatsBomb.

La entrada es un elemento de `response` de `GET /fixtures?id=<fixture>` (ADR 0015). La
salida es lo que pide `silver_de_eventos`: la lista de eventos y la de alineaciones con
la forma de StatsBomb. Del pipeline en adelante no cambia nada.

Qué se conserva: goles (normales, de penalti, en propia puerta), penaltis fallados,
tarjetas, cambios y el once inicial con su formación. Lo demás (VAR, por ejemplo) se
descarta y se cuenta en `descartados`. **No hay coordenadas ni xG**: `location` no se
rellena y el xG de equipo de `statistics` no se reparte entre tiros (va a
`estadistica_directo`, ver T2803).

Lo que se ha comprobado en la respuesta grabada `fixture_1557527_FT.json`:

- `subst`: `player` es quien **sale** y `assist` quien **entra** (Gruev sale en el 62 y
  juega 62 minutos; Okafor entra y juega 28).
- `Own Goal`: `team` es el equipo **beneficiado** y `player` es del **otro** equipo. Por
  eso `Own Goal For` va al `team` del evento y `Own Goal Against` al rival, con el jugador.
- El descuento llega en `time.extra` (`90 + 2`): el minuto es `elapsed + extra`.
- `fixture.periods` puede venir a `null`: la parte no se saca de ahí.
- El nombre de un jugador es más corto en `lineups` (`"Z. Suzuki"`) que en `events`
  (`"Nicolas Jackson"`); se usa el de los eventos cuando existe, para que cada jugador
  tenga un solo nombre.

Decisiones menores: la parte sale del minuto base (`elapsed`): hasta 45 (45+x incluido)
la 1, hasta 90 la 2, hasta 105 la 3 y hasta 120 la 4; un penalti de la tanda
(`comments = "Penalty Shootout"`) va a la parte 5. La posición de cada titular se
aproxima por su puesto general (`G`, `D`, `M`, `F`) y el dorsal es el de la alineación.
"""

import hashlib
import logging
import re
from collections import Counter

# Los ids de equipo y de jugador de API-Football se desplazan a un rango propio, como los
# de Wyscout (ADR 0014): sin esto un id coincidiría con uno de StatsBomb. Cabe en 32 bits.
DESPLAZAMIENTO_IDS = 1_600_000_000

TIPOS = {
    "Starting XI": 35,
    "Substitution": 19,
    "Shot": 16,
    "Own Goal Against": 20,
    "Own Goal For": 25,
    "Bad Behaviour": 24,
}
PENALTI = {"id": 88, "name": "Penalty"}
GOL = {"id": 97, "name": "Goal"}
FALLADO = {"name": "Missed"}  # StatsBomb no lo tiene: el esquema de Silver lo admite
TARJETAS = {
    "Red Card": {"id": 5, "name": "Red Card"},
    "Second Yellow card": {"id": 6, "name": "Second Yellow"},
    "Yellow Card": {"id": 7, "name": "Yellow Card"},
}
CAMBIO = {"id": 103, "name": "Tactical"}
TANDA = "Penalty Shootout"
PERIODO_TANDA = 5

# `pos` de API-Football -> posición de StatsBomb más cercana.
POSICIONES = {
    "G": {"id": 1, "name": "Goalkeeper"},
    "D": {"id": 4, "name": "Center Back"},
    "M": {"id": 14, "name": "Center Midfield"},
    "F": {"id": 23, "name": "Striker"},
}

registro = logging.getLogger(__name__)


def _id(valor):
    return int(valor) + DESPLAZAMIENTO_IDS


def _formacion(texto):
    """`"4-2-3-1"` -> `4231`; `0` si no viene."""
    digitos = re.sub(r"\D", "", texto or "")
    return int(digitos) if digitos else 0


def _periodo(elapsed, tanda=False):
    if tanda:
        return PERIODO_TANDA
    return 1 if elapsed <= 45 else 2 if elapsed <= 90 else 3 if elapsed <= 105 else 4


def _jugador(id_, nombre, nombres):
    return {"id": _id(id_), "name": nombre or nombres.get(int(id_), f"Jugador {int(id_)}")}


def _nombres(respuesta):
    """`{id de jugador: nombre}`: el de la alineación y, si hay evento, el del evento."""
    nombres = {}
    for equipo in respuesta.get("lineups") or []:
        for lista in (equipo.get("startXI") or [], equipo.get("substitutes") or []):
            for entrada in lista:
                jugador = entrada.get("player") or {}
                if jugador.get("id") and jugador.get("name"):
                    nombres[int(jugador["id"])] = jugador["name"]
    for evento in respuesta.get("events") or []:
        for clave in ("player", "assist"):
            jugador = evento.get(clave) or {}
            if jugador.get("id") and jugador.get("name"):
                nombres[int(jugador["id"])] = jugador["name"]
    return nombres


def _equipos(respuesta):
    """`[(id, nombre) local, (id, nombre) visitante]`, con los ids de API-Football."""
    equipos = respuesta.get("teams") or {}
    try:
        return [(int(equipos[lado]["id"]), equipos[lado]["name"]) for lado in ("home", "away")]
    except (KeyError, TypeError) as error:
        raise ValueError("La respuesta no trae `teams.home` y `teams.away` con id y nombre.") from error


def _starting_xi(equipo, nombre, lineup, nombres):
    if not lineup.get("startXI"):
        raise ValueError(f"Falta la alineación (`lineups[...].startXI`) de {nombre}.")
    return {
        "type": {"id": TIPOS["Starting XI"], "name": "Starting XI"},
        "period": 1,
        "minute": 0,
        "second": 0,
        "team": {"id": _id(equipo), "name": nombre},
        "tactics": {
            "formation": _formacion(lineup.get("formation")),
            "lineup": [
                {
                    "player": _jugador(j["id"], None, nombres),
                    "position": dict(POSICIONES.get(j.get("pos"), POSICIONES["M"])),
                    "jersey_number": int(j.get("number") or 0),
                }
                for j in (entrada["player"] for entrada in lineup["startXI"])
            ],
        },
    }


def _alineacion(equipo, nombre, lineup, nombres):
    entradas = (lineup.get("startXI") or []) + (lineup.get("substitutes") or [])
    return {
        "team_id": _id(equipo),
        "team_name": nombre,
        "lineup": [
            {
                "player_id": _id(e["player"]["id"]),
                "player_name": nombres.get(int(e["player"]["id"]), f"Jugador {e['player']['id']}"),
                "jersey_number": int(e["player"].get("number") or 0),
            }
            for e in entradas
        ],
    }


def _clave_id(fixture, evento, tipo, vistos):
    """`af-<fixture>-<hash>`: determinista por minuto, tipo, detalle, equipo y jugador."""
    tiempo = evento.get("time") or {}
    partes = [
        tiempo.get("elapsed"),
        tiempo.get("extra"),
        tipo,
        evento.get("detail"),
        (evento.get("team") or {}).get("id"),
        (evento.get("player") or {}).get("id"),
    ]
    huella = hashlib.sha1("|".join(str(p) for p in partes).encode()).hexdigest()[:12]
    vistos[huella] += 1
    # Dos eventos idénticos (raro) se distinguen por su orden de aparición.
    return f"af-{fixture}-{huella}" + (f"-{vistos[huella]}" if vistos[huella] > 1 else "")


def _convertir(evento, rival):
    """`[(tipo de StatsBomb, evento sin id)]` de un evento de API-Football, o `[]`.

    `rival` es `(id, nombre)` del equipo contrario al del evento.
    """
    tipo, detalle = evento.get("type"), evento.get("detail")
    tiempo = evento.get("time") or {}
    elapsed = int(tiempo.get("elapsed") or 0)
    extra = int(tiempo.get("extra") or 0)
    tanda = evento.get("comments") == TANDA
    equipo = evento.get("team") or {}
    jugador = evento.get("player") or {}
    base = {"period": _periodo(elapsed, tanda), "minute": elapsed + extra, "second": 0}
    propio = {"id": _id(equipo["id"]), "name": equipo["name"]}

    def con_jugador(resultado, de_equipo):
        resultado["team"] = de_equipo
        if jugador.get("id"):
            resultado["player"] = {"id": _id(jugador["id"]), "name": jugador.get("name")}
        return resultado

    if tipo == "Goal" and detalle in ("Normal Goal", "Penalty", "Missed Penalty"):
        tiro = {"outcome": dict(FALLADO if detalle == "Missed Penalty" else GOL)}
        if detalle != "Normal Goal":
            tiro["type"] = dict(PENALTI)
        return [("Shot", con_jugador({**base, "shot": tiro}, propio))]
    if tipo == "Goal" and detalle == "Own Goal":
        # `team` es el beneficiado y `player` es del otro equipo.
        contra = con_jugador(base.copy(), {"id": _id(rival[0]), "name": rival[1]})
        return [
            ("Own Goal For", {**base, "team": propio}),
            ("Own Goal Against", contra),
        ]
    if tipo == "Card" and detalle in TARJETAS:
        return [
            (
                "Bad Behaviour",
                con_jugador({**base, "bad_behaviour": {"card": dict(TARJETAS[detalle])}}, propio),
            )
        ]
    if tipo == "subst" and (evento.get("assist") or {}).get("id"):
        entra = evento["assist"]
        cambio = {
            "outcome": dict(CAMBIO),
            "replacement": {"id": _id(entra["id"]), "name": entra.get("name")},
        }
        return [("Substitution", con_jugador({**base, "substitution": cambio}, propio))]
    return []


def adaptar_partido(respuesta):
    """Un partido de API-Football como `(eventos, alineaciones, descartados)` de StatsBomb.

    - `respuesta`: un elemento de `response` de `GET /fixtures?id=` (necesita `fixture.id`,
      `teams` y `lineups`; `events` puede estar vacío).

    Devuelve los eventos con la forma de StatsBomb (los dos `Starting XI` primero y luego
    los de la respuesta, en su orden), las alineaciones (titulares y suplentes) y un
    `Counter` con lo descartado por `type / detail`. Lanza `ValueError` si falta algún
    equipo o su alineación (antes del partido las alineaciones pueden no estar todavía).
    Ids de equipo y de jugador desplazados `DESPLAZAMIENTO_IDS`.
    """
    try:
        fixture = int(respuesta["fixture"]["id"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("La respuesta no trae `fixture.id`.") from error
    equipos = _equipos(respuesta)
    nombres = _nombres(respuesta)
    lineups = {int((l.get("team") or {}).get("id", 0)): l for l in respuesta.get("lineups") or []}
    resultado, alineaciones = [], []
    for equipo, nombre in equipos:
        if equipo not in lineups:
            raise ValueError(f"Falta la alineación (`lineups`) de {nombre}.")
        resultado.append(_starting_xi(equipo, nombre, lineups[equipo], nombres))
        alineaciones.append(_alineacion(equipo, nombre, lineups[equipo], nombres))
    for xi in resultado:
        xi["id"] = f"af-{fixture}-xi-{xi['team']['id'] - DESPLAZAMIENTO_IDS}"

    descartados = Counter()
    vistos = Counter()
    for evento in respuesta.get("events") or []:
        id_equipo = int((evento.get("team") or {}).get("id") or 0)
        rival = next((e for e in equipos if e[0] != id_equipo), None)
        if id_equipo not in {e[0] for e in equipos} or rival is None:
            descartados["sin equipo del partido"] += 1
            continue
        convertidos = _convertir(evento, rival)
        if not convertidos:
            descartados[f"{evento.get('type')} / {evento.get('detail')}"] += 1
            continue
        for tipo, adaptado in convertidos:
            adaptado["type"] = {"id": TIPOS[tipo], "name": tipo}
            adaptado["id"] = _clave_id(fixture, evento, tipo, vistos)
            resultado.append(adaptado)
    for indice, evento in enumerate(resultado, start=1):
        evento["index"] = indice

    registro.info(
        "API-Football %d: %d eventos adaptados, %d descartados%s",
        fixture,
        len(resultado) - len(equipos),
        sum(descartados.values()),
        (": " + ", ".join(f"{k} ({n})" for k, n in descartados.most_common()))
        if descartados
        else "",
    )
    return resultado, alineaciones, descartados
