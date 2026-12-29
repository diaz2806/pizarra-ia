"""Métricas de un fotograma de seguimiento (ADR 0020): forma de cada selección y presión.

Un fotograma trae, por selección, `[dorsal, x, y]` de sus jugadores en sus coordenadas de
StatsBomb (120 × 80, ataca hacia x = 120) y el balón en las del local. Las distancias y
longitudes se dan en metros (105 × 68).
"""

import math

METROS_X, METROS_Y = 105.0 / 120.0, 68.0 / 80.0
DEFENSAS_LINEA = 4  # la línea defensiva: la x media de los cuatro de campo más retrasados
RADIO_POSESION = 2.0  # m: quien está a menos del balón lo lleva
RADIO_PRESION = 5.0  # m: rivales a menos de quien lleva el balón lo presionan


def _de_campo(jugadores, porteros):
    """Sin el portero: el de `porteros` (dorsales) o, si no se sabe, el más retrasado."""
    campo = [j for j in jugadores if j[0] not in porteros]
    if len(campo) == len(jugadores) and jugadores:
        campo = sorted(jugadores, key=lambda j: j[1])[1:]
    return campo


def forma(jugadores, porteros=frozenset()):
    """Bloque de una selección: `largo` y `ancho` (m) entre sus jugadores de campo más
    alejados, `linea` (m desde su portería: la x media de los `DEFENSAS_LINEA` más
    retrasados) y `x_min`, `x_max`, `y_min`, `y_max` en coordenadas de StatsBomb.
    `None` con menos de `DEFENSAS_LINEA` jugadores de campo.
    """
    campo = _de_campo(jugadores, porteros)
    if len(campo) < DEFENSAS_LINEA:
        return None
    xs = sorted(j[1] for j in campo)
    ys = [j[2] for j in campo]
    return {
        "largo": round((xs[-1] - xs[0]) * METROS_X, 1),
        "ancho": round((max(ys) - min(ys)) * METROS_Y, 1),
        "linea": round(sum(xs[:DEFENSAS_LINEA]) / DEFENSAS_LINEA * METROS_X, 1),
        "x_min": xs[0],
        "x_max": xs[-1],
        "y_min": min(ys),
        "y_max": max(ys),
    }


def _metros(a, b):
    return math.hypot((a[0] - b[0]) * METROS_X, (a[1] - b[1]) * METROS_Y)


def presion(local, visitante, balon):
    """Quién lleva el balón y cuántos rivales lo presionan.

    Lleva el balón el jugador más cerca de él si está a menos de `RADIO_POSESION`; lo
    presionan los rivales a menos de `RADIO_PRESION` de ese jugador. Todo en las
    coordenadas del local (las del visitante se invierten: 120 - x, 80 - y).
    Devuelve `{"lado": "local" | "visitante", "dorsal", "rivales"}` o `None` si nadie
    lleva el balón (o no se sabe dónde está).
    """
    if balon is None or balon[0] is None:
        return None
    todos = [("local", j[0], (j[1], j[2])) for j in local] + [
        ("visitante", j[0], (120 - j[1], 80 - j[2])) for j in visitante
    ]
    if not todos:
        return None
    lado, dorsal, sitio = min(todos, key=lambda j: _metros(j[2], balon))
    if _metros(sitio, balon) > RADIO_POSESION:
        return None
    rivales = sum(
        1 for otro, _, punto in todos if otro != lado and _metros(punto, sitio) <= RADIO_PRESION
    )
    return {"lado": lado, "dorsal": dorsal, "rivales": rivales}
