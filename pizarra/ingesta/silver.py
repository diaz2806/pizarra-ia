"""Capa Silver: aplana el JSON de eventos de StatsBomb y lo valida.

La entrada es el JSON de Bronze: la lista original de StatsBomb o el
diccionario por id que devuelve `statsbombpy` con `fmt="dict"`.

Los nombres de columna siguen los de `statsbombpy`: `type`, `team`, `team_id`,
`player`, `pass_outcome`, `duel_type`…
"""

import pandas as pd

from pizarra.ingesta.esquemas import (
    ESQUEMA_EVENTOS,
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
