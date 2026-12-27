"""Capa Silver: aplana el JSON de eventos de StatsBomb y lo valida.

La entrada es el JSON de Bronze: la lista original de StatsBomb o el
diccionario por id que devuelve `statsbombpy` con `fmt="dict"`.

Los nombres de columna siguen los de `statsbombpy`: `type`, `team`, `team_id`,
`player`, `pass_outcome`, `duel_type`…
"""

import pandas as pd

from pizarra.ingesta.esquemas import (
    ESQUEMA_AREA_360,
    ESQUEMA_EVENTOS,
    ESQUEMA_FOTO_360,
    ESQUEMA_PARTIDO,
    ESQUEMA_TACTICA,
)

# Columna de lista -> columnas en las que se reparte.
COORDENADAS = {
    "location": ("x", "y"),
    "pass_end_location": ("fin_x", "fin_y"),
    "carry_end_location": ("fin_x", "fin_y"),
    "shot_end_location": ("fin_x", "fin_y", "fin_z"),
}


CAMPO_LARGO = 120.0
CAMPO_ANCHO = 80.0


TOLERANCIA_BORDE = 0.25  # StatsBomb redondea a décimas


def _al_borde(columna, maximo):
    """Lleva a 0 o a `maximo` los valores que se salen del campo como mucho la tolerancia."""
    columna = columna.mask(columna.between(-TOLERANCIA_BORDE, 0, inclusive="left"), 0.0)
    return columna.mask(columna.between(maximo, maximo + TOLERANCIA_BORDE, inclusive="right"), maximo)


def _lista(json_eventos):
    if isinstance(json_eventos, dict):
        return list(json_eventos.values())
    return json_eventos


def _poner(fila, clave, valor):
    """Un objeto {id, name} se guarda como nombre más `<clave>_id`."""
    if isinstance(valor, dict) and "name" in valor:
        fila[clave] = valor["name"]
        fila[f"{clave}_id"] = valor.get("id")
    else:
        fila[clave] = valor


def _aplanar(evento):
    fila = {}
    for clave, valor in evento.items():
        if clave == "tactics":
            # Los jugadores van en `alineacion` y `cambio_tactico`; aquí solo queda
            # la formación, que el Observador necesita en el flujo de eventos.
            fila["tactics_formation"] = valor["formation"]
            continue
        if isinstance(valor, dict) and "name" not in valor:
            # Detalle propio del tipo (`pass`, `shot`, `duel`…).
            for subclave, subvalor in valor.items():
                _poner(fila, f"{clave}_{subclave}", subvalor)
        else:
            _poner(fila, clave, valor)

    # Siempre presentes, aunque ningún evento traiga la lista de origen.
    for columnas in COORDENADAS.values():
        for columna in columnas:
            fila.setdefault(columna, None)
    for origen, columnas in COORDENADAS.items():
        # zip corta en la lista más corta: un tiro sin altura deja `fin_z` nulo.
        fila.update(zip(columnas, fila.pop(origen, None) or []))
    return fila


def eventos_silver(json_eventos):
    """Devuelve un DataFrame con una fila por evento, validado con Pandera."""
    eventos = pd.DataFrame([_aplanar(evento) for evento in _lista(json_eventos)])
    eventos["tipo"] = eventos["type"].str.removesuffix("*")

    for columnas in COORDENADAS.values():
        for columna in columnas:
            eventos[columna] = eventos[columna].astype(float)
    # Los ids numéricos con huecos se quedarían como decimales.
    for columna in eventos.columns:
        if columna.endswith("_id") and pd.api.types.is_float_dtype(eventos[columna]):
            eventos[columna] = eventos[columna].astype("Int64")
    if "tactics_formation" in eventos:
        eventos["tactics_formation"] = eventos["tactics_formation"].astype("Int64")
    # StatsBomb registra a veces el origen una décima fuera del campo (x = 120.1 en un
    # balón sobre la línea de fondo). Eso se lleva al borde; algo más lejos sigue siendo
    # un dato roto y la validación lo rechaza.
    eventos["x"] = _al_borde(eventos["x"], CAMPO_LARGO)
    eventos["y"] = _al_borde(eventos["y"], CAMPO_ANCHO)

    return ESQUEMA_EVENTOS.validate(eventos)


def partido_silver(json_partidos, match_id, origen="euro2024"):
    """DataFrame de una fila con el partido `match_id` de la lista de partidos.

    `origen` (el del torneo, `pizarra.torneos`) se guarda en la columna `origen`
    para que la carga a Gold sepa de qué torneo es.
    """
    filas = [
        {
            "origen": origen,
            "match_id": partido["match_id"],
            "match_date": partido["match_date"],
            "competition_stage": partido["competition_stage"]["name"],
            "home_team_id": partido["home_team"]["home_team_id"],
            "home_team": partido["home_team"]["home_team_name"],
            "away_team_id": partido["away_team"]["away_team_id"],
            "away_team": partido["away_team"]["away_team_name"],
            "home_score": partido["home_score"],
            "away_score": partido["away_score"],
        }
        for partido in _lista(json_partidos)
        if partido["match_id"] == match_id
    ]
    if not filas:
        raise ValueError(f"El partido {match_id} no está en la lista de partidos")
    return ESQUEMA_PARTIDO.validate(pd.DataFrame(filas))


def _tactica(json_eventos, tipo):
    filas = [
        {
            "evento_id": evento["id"],
            "period": evento["period"],
            "minute": evento["minute"],
            "seleccion_id": evento["team"]["id"],
            "seleccion": evento["team"]["name"],
            "formacion": evento["tactics"]["formation"],
            "jugador_id": titular["player"]["id"],
            "jugador": titular["player"]["name"],
            "posicion_id": titular["position"]["id"],
            "posicion": titular["position"]["name"],
            "dorsal": titular["jersey_number"],
        }
        for evento in _lista(json_eventos)
        if evento["type"]["name"] == tipo
        for titular in evento["tactics"]["lineup"]
    ]
    # Con las columnas fijadas, un partido sin cambios da un DataFrame vacío válido.
    tactica = pd.DataFrame(filas, columns=list(ESQUEMA_TACTICA.columns))
    return ESQUEMA_TACTICA.validate(tactica)


def alineacion_silver(json_eventos):
    """Once inicial y formación de cada selección (eventos `Starting XI`)."""
    return _tactica(json_eventos, "Starting XI")


def cambio_tactico_silver(json_eventos):
    """Formación y posiciones tras cada evento `Tactical Shift`."""
    return _tactica(json_eventos, "Tactical Shift")


COLUMNAS_FOTO_360 = ["evento_id", "orden", "companero", "actor", "portero", "x", "y"]


def _frames(frames):
    """Lista de fotos 360 desde la lista de StatsBomb o su diccionario por id.

    Cada foto lleva `event_uuid`; si viene en un diccionario sin esa clave, se usa la
    clave del diccionario. `None` (partido sin 360) equivale a ninguna foto.
    """
    if not frames:
        return []
    if isinstance(frames, dict):
        return [
            {"event_uuid": clave, **foto} if "event_uuid" not in foto else foto
            for clave, foto in frames.items()
        ]
    return frames


def fotos_volteadas(frames, eventos):
    """Ids de los eventos cuya foto 360 viene en el sentido contrario al del evento.

    Casi todas las fotos están en el mismo campo de 120×80 y en el mismo sentido que su
    evento: el jugador `actor` está en la `x`/`y` del evento. Unas pocas (en la final,
    166 de 2882: recepciones fallidas, duelos, regates sufridos, faltas recibidas…)
    vienen giradas 180°: el `actor` está en `(120 − x, 80 − y)`. Se detectan
    comparando la distancia del `actor` al evento y a su simétrico. Sin `actor` visible
    o sin coordenadas en el evento no se puede saber, y la foto se deja como viene.
    """
    if eventos is None or not len(eventos):
        return frozenset()
    posiciones = {
        fila.id: (fila.x, fila.y)
        for fila in eventos[["id", "x", "y"]].dropna().itertuples(index=False)
    }
    volteadas = set()
    for foto in _frames(frames):
        evento = posiciones.get(foto["event_uuid"])
        actor = next(
            (j["location"] for j in foto.get("freeze_frame") or [] if j.get("actor")), None
        )
        if evento is None or actor is None:
            continue
        directa = (actor[0] - evento[0]) ** 2 + (actor[1] - evento[1]) ** 2
        espejo = (LARGO_360 - actor[0] - evento[0]) ** 2 + (ANCHO_360 - actor[1] - evento[1]) ** 2
        if espejo < directa:
            volteadas.add(foto["event_uuid"])
    return frozenset(volteadas)


LARGO_360, ANCHO_360 = 120.0, 80.0


def _punto(x, y, voltear):
    return (LARGO_360 - x, ANCHO_360 - y) if voltear else (x, y)


def fotos_360_silver(frames, volteadas=frozenset()):
    """Una fila por jugador visible y evento: `evento_id, orden, companero, actor,
    portero, x, y` (ADR 0018). `orden` es la posición del jugador en el `freeze_frame`.

    Las coordenadas 360 están en el mismo campo de 120×80 que los eventos (x a lo
    largo, y a lo ancho, mismo sentido): en la foto de un evento, el jugador con
    `actor` está en la `x`/`y` del evento (con una décima de margen por el redondeo;
    lo comprueba `tests/test_silver_360.py`). Las fotos de `volteadas` (ver
    `fotos_volteadas`) vienen giradas 180° y se ponen en el sentido del evento. Los
    jugadores no tienen identidad: solo se sabe si es compañero del que actúa, si es
    el que actúa y si es portero. Sin fichero 360 (`None` o vacío), devuelve una tabla
    vacía válida.
    """
    filas = [
        {
            "evento_id": foto["event_uuid"],
            "orden": orden,
            "companero": bool(jugador.get("teammate", False)),
            "actor": bool(jugador.get("actor", False)),
            "portero": bool(jugador.get("keeper", False)),
            **dict(zip(("x", "y"), _punto(
                jugador["location"][0], jugador["location"][1],
                foto["event_uuid"] in volteadas,
            ))),
        }
        for foto in _frames(frames)
        for orden, jugador in enumerate(foto.get("freeze_frame") or [])
    ]
    return ESQUEMA_FOTO_360.validate(pd.DataFrame(filas, columns=COLUMNAS_FOTO_360))


def areas_360_silver(frames, volteadas=frozenset()):
    """Una fila por evento con foto: `evento_id, poligono`, el área visible como lista
    de pares `[x, y]` (el `visible_area` de StatsBomb viene como `[x1, y1, x2, y2, …]`).
    Solo recoge lo que se ve en cámara; fuera del polígono no hay datos. Las de
    `volteadas` se giran como sus fotos (`fotos_360_silver`).
    """
    filas = []
    for foto in _frames(frames):
        plano = foto.get("visible_area") or []
        voltear = foto["event_uuid"] in volteadas
        pares = [
            list(_punto(plano[i], plano[i + 1], voltear)) for i in range(0, len(plano) - 1, 2)
        ]
        filas.append({"evento_id": foto["event_uuid"], "poligono": pares})
    return ESQUEMA_AREA_360.validate(
        pd.DataFrame(filas, columns=["evento_id", "poligono"])
    )
