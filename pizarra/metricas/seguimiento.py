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
CUARTA_LINEA = 0.7  # el tercer hueco, frente al segundo, para partir en cuatro líneas
HUECO_MINIMO = 3.0  # unidades de StatsBomb (unos 2,6 m): un hueco menor no separa líneas
PRESION_FUERTE = 3  # rivales presionando a la vez para que cuente como presión destacada
JUNTAR_PRESION = 1.0  # s: fotogramas de presión más separados son presiones distintas
RECUPERA_EN = 5.0  # s: si en ese tiempo el balón es del que presiona, la presión lo recuperó
VENTANA_VELOCIDAD = 1.0  # s: la velocidad se mide en tramos de un segundo (quita el temblor)
MAX_HUECO = 0.5  # s: entre dos fotogramas más separados (cortes, cambios) no se suma recorrido
VELOCIDAD_IMPOSIBLE = 12.0  # m/s (43 km/h): más rápido es un salto del seguimiento, no se cuenta
SPRINT = 25.0 / 3.6  # m/s: a partir de 25 km/h es un sprint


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
    Devuelve `{"lado": "local" | "visitante", "dorsal", "rivales", "presionan"}` (los
    dorsales de los rivales que presionan, en orden) o `None` si nadie lleva el balón (o
    no se sabe dónde está).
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
    presionan = sorted(
        otro_dorsal
        for otro, otro_dorsal, punto in todos
        if otro != lado and _metros(punto, sitio) <= RADIO_PRESION
    )
    return {"lado": lado, "dorsal": dorsal, "rivales": len(presionan), "presionan": presionan}


def lineas(jugadores, porteros=frozenset()):
    """Las tres líneas de una selección (defensa, medio, ataque): sus jugadores de campo,
    ordenados por `x`, se parten por los dos huecos más grandes; cada línea, de banda a
    banda (por `y`). Lista de tres listas de dorsales, o `None` con menos de 3 de campo.
    """
    campo = sorted(_de_campo(jugadores, porteros), key=lambda j: j[1])
    if len(campo) < 3:
        return None
    huecos = sorted(range(1, len(campo)), key=lambda i: campo[i][1] - campo[i - 1][1])[-2:]
    a, b = sorted(huecos)
    partes = [campo[:a], campo[a:b], campo[b:]]
    return [[j[0] for j in sorted(parte, key=lambda j: j[2])] for parte in partes]


def dibujo(posiciones, porteros=frozenset()):
    """El dibujo («4-3-3») de unas posiciones medias `[dorsal, x, y]`.

    Los de campo, de atrás adelante, se parten en líneas por los huecos más grandes en `x`:
    tres líneas, o cuatro si el tercer hueco es casi tan grande como el segundo
    (`CUARTA_LINEA` veces y al menos `HUECO_MINIMO`), como en un 4-2-3-1. `None` con menos
    de tres jugadores de campo.
    """
    campo = sorted(_de_campo(posiciones, porteros), key=lambda j: j[1])
    if len(campo) < 3:
        return None
    huecos = sorted(range(1, len(campo)), key=lambda i: campo[i][1] - campo[i - 1][1], reverse=True)
    tamano = [campo[i][1] - campo[i - 1][1] for i in huecos]
    cortes = huecos[:2]
    if len(huecos) >= 3 and tamano[2] >= HUECO_MINIMO and tamano[2] >= CUARTA_LINEA * tamano[1]:
        cortes = huecos[:3]
    bordes = [0, *sorted(cortes), len(campo)]
    return "-".join(str(bordes[i + 1] - bordes[i]) for i in range(len(bordes) - 1))


def colocacion(fotogramas, porteros):
    """Dónde se coloca cada jugador con balón y sin él: su posición media.

    Un fotograma es «con balón» para la selección de quien lo lleva (`presion`) y «sin
    balón» para la otra; sin nadie con el balón, no cuenta. `porteros`: dorsales por lado.
    Devuelve, por lado (`local`, `visitante`) y fase (`con`, `sin`): `jugadores`
    (`[dorsal, x, y, fotogramas]`, en sus coordenadas, por dorsal), `dibujo` y `fotogramas`.
    """
    suma = {lado: {fase: {} for fase in ("con", "sin")} for lado in ("local", "visitante")}
    cuenta = {lado: {"con": 0, "sin": 0} for lado in ("local", "visitante")}
    for fotograma in fotogramas:
        quien = presion(fotograma["local"], fotograma["visitante"], fotograma["balon"])
        if quien is None:
            continue
        for lado in ("local", "visitante"):
            fase = "con" if lado == quien["lado"] else "sin"
            cuenta[lado][fase] += 1
            for dorsal, x, y in fotograma[lado]:
                acumulado = suma[lado][fase].setdefault(dorsal, [0.0, 0.0, 0])
                acumulado[0] += x
                acumulado[1] += y
                acumulado[2] += 1
    salida = {}
    for lado in ("local", "visitante"):
        salida[lado] = {}
        for fase in ("con", "sin"):
            medias = [
                [dorsal, round(sx / n, 2), round(sy / n, 2), n]
                for dorsal, (sx, sy, n) in sorted(suma[lado][fase].items())
            ]
            # Los que apenas salen (entraron al final o se ven poco), fuera: menos de un 20 %.
            minimo = 0.2 * cuenta[lado][fase]
            medias = [m for m in medias if m[3] >= minimo]
            salida[lado][fase] = {
                "jugadores": medias,
                "dibujo": dibujo([m[:3] for m in medias], porteros.get(lado, set())),
                "fotogramas": cuenta[lado][fase],
            }
    return salida


def presiones_destacadas(fotogramas):
    """Los momentos en que `PRESION_FUERTE` o más rivales presionan a quien lleva el
    balón, juntando los fotogramas a menos de `JUNTAR_PRESION` s. De cada uno:
    `presiona` (el lado que presiona), `periodo`, `desde`, `hasta` (s de juego),
    `jugadores` (el máximo a la vez, con sus dorsales en `dorsales`) y `recupera` (si en
    `RECUPERA_EN` s desde que empieza el balón pasa a ser del que presiona).
    `fotogramas`, en orden de periodo y tiempo.
    """
    lista = list(fotogramas)
    quien = [presion(f["local"], f["visitante"], f["balon"]) for f in lista]
    momentos = []
    for i, (fotograma, p) in enumerate(zip(lista, quien)):
        if p is None or p["rivales"] < PRESION_FUERTE:
            continue
        presiona = "visitante" if p["lado"] == "local" else "local"
        ultimo = momentos[-1] if momentos else None
        if (
            ultimo
            and ultimo["presiona"] == presiona
            and ultimo["periodo"] == fotograma["periodo"]
            and fotograma["t"] - ultimo["hasta"] <= JUNTAR_PRESION
        ):
            ultimo["hasta"] = fotograma["t"]
            if p["rivales"] > ultimo["jugadores"]:
                ultimo["jugadores"], ultimo["dorsales"] = p["rivales"], p["presionan"]
            continue
        momentos.append(
            {
                "presiona": presiona,
                "periodo": fotograma["periodo"],
                "desde": fotograma["t"],
                "hasta": fotograma["t"],
                "jugadores": p["rivales"],
                "dorsales": p["presionan"],
                "_i": i,
            }
        )
    for momento in momentos:
        momento["recupera"] = False
        for fotograma, p in zip(lista[momento["_i"] :], quien[momento["_i"] :]):
            if fotograma["periodo"] != momento["periodo"] or fotograma["t"] - momento["desde"] > RECUPERA_EN:
                break
            if p is not None and p["lado"] == momento["presiona"]:
                momento["recupera"] = True
                break
        del momento["_i"]
    return momentos


def fisico(fotogramas):
    """Lo que corrió cada jugador: `distancia` (km), `punta` (km/h) y `sprints`.

    `fotogramas`, en orden de periodo y tiempo. La distancia suma lo recorrido entre
    fotogramas seguidos del mismo periodo (a menos de `MAX_HUECO` s); la velocidad, el
    desplazamiento en tramos de `VENTANA_VELOCIDAD` s. Un tramo a más de
    `VELOCIDAD_IMPOSIBLE` es un salto del seguimiento y no cuenta (ni para la distancia).
    Un sprint es una racha de tramos seguidos a `SPRINT` o más (como poco, un segundo).
    Devuelve, por lado, `{dorsal: {"distancia", "punta", "sprints"}}`.
    """
    salida = {"local": {}, "visitante": {}}
    for lado in ("local", "visitante"):
        recorridos = {}  # dorsal -> [(periodo, t, x_m, y_m)]
        for f in fotogramas:
            for dorsal, x, y in f[lado]:
                recorridos.setdefault(dorsal, []).append((f["periodo"], f["t"], x * METROS_X, y * METROS_Y))
        for dorsal, puntos in recorridos.items():
            distancia, punta, sprints = 0.0, 0.0, 0
            # Tramos de un segundo: de cada punto al primero que está a un segundo o más.
            velocidades = []
            j = 0
            for i, (periodo, t, x, y) in enumerate(puntos):
                j = max(j, i + 1)
                while j < len(puntos) and puntos[j][0] == periodo and puntos[j][1] - t < VENTANA_VELOCIDAD:
                    j += 1
                if j < len(puntos) and puntos[j][0] == periodo and puntos[j][1] - t <= VENTANA_VELOCIDAD + MAX_HUECO:
                    dt = puntos[j][1] - t
                    v = math.hypot(puntos[j][2] - x, puntos[j][3] - y) / dt
                    velocidades.append((periodo, t, v if v <= VELOCIDAD_IMPOSIBLE else None))
                if i + 1 < len(puntos):
                    p2, t2, x2, y2 = puntos[i + 1]
                    dt = t2 - t
                    if p2 == periodo and 0 < dt <= MAX_HUECO:
                        paso = math.hypot(x2 - x, y2 - y)
                        if paso / dt <= VELOCIDAD_IMPOSIBLE:
                            distancia += paso
            # Sprints: rachas de tramos seguidos (sin cortes ni saltos) a `SPRINT` o más. Cada
            # tramo mide ya un segundo, así que una racha dura como poco `SPRINT_MINIMO`.
            anterior = None
            for periodo, t, v in velocidades:
                if v is not None:
                    punta = max(punta, v)
                rapido = v is not None and v >= SPRINT
                seguido = (
                    anterior is not None
                    and anterior[2]
                    and anterior[0] == periodo
                    and t - anterior[1] <= MAX_HUECO
                )
                if rapido and not seguido:
                    sprints += 1
                anterior = (periodo, t, rapido)
            salida[lado][dorsal] = {
                "distancia": round(distancia / 1000, 3),
                "punta": round(punta * 3.6, 1),
                "sprints": sprints,
            }
    return salida


def calor(fotogramas, lado, dorsal, columnas=24, filas=16):
    """Por dónde anduvo un jugador: el % de sus fotogramas en cada celda de una rejilla de
    `columnas` × `filas` sobre el campo (en sus coordenadas, atacando hacia x = 120).
    Devuelve `{"fotogramas": n, "celdas": [[columna, fila, %], ...]}` solo con las celdas
    en las que estuvo, de más a menos.
    """
    cuenta, total = {}, 0
    for f in fotogramas:
        for d, x, y in f[lado]:
            if d != dorsal:
                continue
            columna = min(max(int(x / (120 / columnas)), 0), columnas - 1)
            fila = min(max(int(y / (80 / filas)), 0), filas - 1)
            cuenta[(columna, fila)] = cuenta.get((columna, fila), 0) + 1
            total += 1
    celdas = sorted(
        ([c, f, round(100 * n / total, 2)] for (c, f), n in cuenta.items()),
        key=lambda celda: -celda[2],
    )
    return {"fotogramas": total, "celdas": celdas}
