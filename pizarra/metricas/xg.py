"""Variables de un tiro para el modelo de xG propio (ADR 0017).

Todas salen de las columnas de Silver del propio evento y del pase anterior; no se
usa el 360, para que sirvan también con los eventos del adaptador de Wyscout (las
columnas que Wyscout no tiene cuentan como `False` o `Other`).
"""

import numpy as np
import pandas as pd

LARGO = 120.0
POSTE_BAJO = 36.0
POSTE_ALTO = 44.0
CENTRO_PORTERIA = 40.0

VARIABLES = [
    "distancia",
    "angulo",
    "cuerpo",
    "jugada",
    "de_primeras",
    "pase_profundidad",
    "centro",
    "penalti",
]


def _columna(eventos, nombre, defecto):
    if nombre in eventos.columns:
        return eventos[nombre]
    return pd.Series(defecto, index=eventos.index, dtype=object)


def _verdadero(serie):
    """Booleano estricto: los nulos y cualquier valor no verdadero cuentan como False."""
    return serie.map(lambda valor: bool(valor is True or valor is np.True_)).astype(bool)


def _pase_previo(eventos, tiros):
    """Fila del pase que precede a cada tiro (o NaN): el `shot_key_pass_id` si está,
    y si no, el evento inmediatamente anterior de la misma selección si es un pase."""
    ids = eventos["id"] if "id" in eventos.columns else None
    clave = _columna(eventos, "shot_key_pass_id", None)
    posicion = {}
    if ids is not None:
        posicion = {identificador: i for i, identificador in enumerate(ids)}
    seleccion = _columna(eventos, "team", None).to_numpy()
    tipos = eventos["tipo"].to_numpy()
    previos = []
    for i in tiros:
        fila = None
        pase_id = clave.iloc[i]
        if isinstance(pase_id, str) and pase_id in posicion:
            fila = posicion[pase_id]
        elif i > 0 and tipos[i - 1] == "Pass" and seleccion[i - 1] == seleccion[i]:
            fila = i - 1
        previos.append(fila)
    return previos


def variables_tiro(eventos):
    """Una fila por tiro (`tipo == "Shot"`, en el índice del evento) con sus variables.

    Campo de 120 x 80, la selección ataca hacia x=120 y la portería está en x=120
    entre los postes y=36 e y=44. Variables:

    - `distancia`: distancia en metros-campo del punto del tiro al centro de la
      portería (120, 40).
    - `angulo`: ángulo en radianes bajo el que se ve la portería desde el tiro
      (entre los dos postes). Cuanto mayor, más abierta la ocasión.
    - `cuerpo`: parte del cuerpo (`shot_body_part`: `Right Foot`, `Left Foot`,
      `Head`, `Other`); `Other` si el dato no existe.
    - `jugada`: tipo de jugada (`shot_type`: `Open Play`, `Free Kick`, `Corner`,
      `Penalty`, `Kick Off`); `Open Play` si el dato no existe.
    - `de_primeras`: el tiro es de primeras (`shot_first_time`).
    - `pase_profundidad`: el pase anterior que lo origina fue un pase en profundidad
      (`pass_through_ball` o `pass_technique == "Through Ball"`).
    - `centro`: el pase anterior fue un centro (`pass_cross`).
    - `penalti`: el tiro es un penalti (`shot_type == "Penalty"`).

    El pase anterior es el `shot_key_pass_id` del tiro y, si no hay, el evento
    inmediatamente anterior de la misma selección cuando es un pase.
    """
    eventos = eventos.reset_index(drop=True)
    tiros = np.flatnonzero((eventos["tipo"] == "Shot").to_numpy())
    juego = eventos.iloc[tiros]

    dx = LARGO - juego["x"].astype(float)
    dy = juego["y"].astype(float)
    distancia = np.hypot(dx, dy - CENTRO_PORTERIA)
    # Ángulo entre los vectores del tiro a cada poste.
    bajo = (dx, POSTE_BAJO - dy)
    alto = (dx, POSTE_ALTO - dy)
    cruz = np.abs(bajo[0] * alto[1] - bajo[1] * alto[0])
    producto = bajo[0] * alto[0] + bajo[1] * alto[1]
    angulo = np.arctan2(cruz, producto)

    jugada = _columna(juego, "shot_type", None).fillna("Open Play")
    cuerpo = _columna(juego, "shot_body_part", None).fillna("Other")

    previos = _pase_previo(eventos, tiros)
    tiene = [p is not None for p in previos]
    pases = eventos.iloc[[p for p in previos if p is not None]]
    en_profundidad = pd.Series(False, index=juego.index)
    centro = pd.Series(False, index=juego.index)
    if tiene:
        marcas = np.array(tiene)
        profundo = _verdadero(_columna(pases, "pass_through_ball", None)) | (
            _columna(pases, "pass_technique", None) == "Through Ball"
        )
        cruzado = _verdadero(_columna(pases, "pass_cross", None))
        en_profundidad[marcas] = profundo.to_numpy()
        centro[marcas] = cruzado.to_numpy()

    resultado = pd.DataFrame(
        {
            "distancia": distancia,
            "angulo": angulo,
            "cuerpo": cuerpo,
            "jugada": jugada,
            "de_primeras": _verdadero(_columna(juego, "shot_first_time", None)),
            "pase_profundidad": en_profundidad,
            "centro": centro,
            "penalti": jugada == "Penalty",
        },
        index=juego.index,
    )
    return resultado[VARIABLES]
