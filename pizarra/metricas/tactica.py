"""Táctica por tramos de 15 minutos: cómo presiona, por dónde progresa y qué forma tiene
cada selección, con balón y sin él.

Todo sale de los eventos Silver (columnas `index`, `period`, `minute`, `second`, `team`,
`player`, `tipo`, `x`, `y`, `fin_x`, `fin_y`, `pass_outcome`, `pass_recipient`, `duel_type`)
y, para la forma, de las fotos 360. Cada selección ataca hacia x = 120 en sus coordenadas.
Los tramos son los de `dominio.TRAMOS`; la tanda de penaltis no cuenta.
"""

import numpy as np
import pandas as pd

from pizarra.metricas.dominio import TRAMOS, _tramo
from pizarra.metricas.presion import (
    ACCIONES_DEFENSIVAS,
    X_MAX_PASE_RIVAL,
    X_MIN_ACCION_DEFENSIVA,
)

# El campo de StatsBomb (120 × 80) y uno de verdad (105 × 68 m), para dar metros.
LARGO, ANCHO = 120.0, 80.0
METROS_LARGO, METROS_ANCHO = 105.0, 68.0

# Contrapresión: tras perder el balón, una presión o acción defensiva propia en 5 s.
SEGUNDOS_CONTRAPRESION = 5
# Pases que pierden el balón (`pass_outcome`); «Unknown» o una lesión no cuentan.
PASES_PERDIDOS = ("Incomplete", "Out", "Pass Offside")
PERDIDAS = ("Dispossessed", "Miscontrol")

# Progresión: pase completado o conducción que acerca el balón 10 o más a la portería.
AVANCE_PROGRESIVO = 10.0
CARRILES = ("izquierda", "centro", "derecha")

# Forma (360): solo cuentan las fotos con al menos 6 jugadores de campo de la selección.
MINIMO_EN_FOTO = 6
CUANTIL_BORDE = 0.1  # el bloque va del 10 % al 90 % de sus jugadores, sin los descolgados

ORDEN_TRAMOS = [etiqueta for parte in TRAMOS.values() for etiqueta, _ in parte]


def a_metros_largo(x):
    return float(x) * METROS_LARGO / LARGO


def a_metros_ancho(y):
    return float(y) * METROS_ANCHO / ANCHO


def _juego(eventos):
    """Los eventos del juego con su `tramo` y su instante en segundos (`t`)."""
    columnas = [
        "index",
        "period",
        "minute",
        "second",
        "team",
        "player",
        "tipo",
        "x",
        "y",
        "fin_x",
        "fin_y",
        "pass_outcome",
        "pass_recipient",
        "duel_type",
    ]
    juego = eventos.reindex(columns=columnas)
    juego = juego[juego["period"].isin(TRAMOS)].copy()
    juego["tramo"] = [_tramo(p, m) for p, m in zip(juego["period"], juego["minute"])]
    juego["t"] = juego["minute"] * 60 + juego["second"].fillna(0)
    return juego.sort_values("index")


def _defensiva(juego):
    """Acciones defensivas como en el PPDA (`presion.ppda`)."""
    return juego["tipo"].isin(ACCIONES_DEFENSIVAS) | (
        (juego["tipo"] == "Duel") & (juego["duel_type"] == "Tackle")
    )


def _contrapresion(juego, equipo):
    """`(pérdidas, pérdidas con contrapresión)` de `equipo` en `juego` (un tramo)."""
    propio = juego[juego["team"] == equipo]
    perdida = ((propio["tipo"] == "Pass") & propio["pass_outcome"].isin(PASES_PERDIDOS)) | (
        propio["tipo"].isin(PERDIDAS)
    )
    reaccion = propio[(propio["tipo"] == "Pressure") | _defensiva(propio)]
    perdidas = propio[perdida]
    con = 0
    for _, fila in perdidas.iterrows():
        despues = reaccion[
            (reaccion["period"] == fila["period"])
            & (reaccion["index"] > fila["index"])
            & (reaccion["t"] - fila["t"] <= SEGUNDOS_CONTRAPRESION)
        ]
        con += int(not despues.empty)
    return len(perdidas), con


def presion_por_tramo(eventos):
    """Sin balón: una fila por tramo y selección.

    - `presiones`: eventos `Pressure` de la selección.
    - `ppda`: como `presion.ppda`, con los eventos del tramo (`nan` sin acciones en zona).
    - `altura`: `x` media de sus presiones y acciones defensivas, en metros desde su
      portería (`nan` si no hay).
    - `perdidas` y `contrapresion`: balones que perdió (pase fallado, `Dispossessed`,
      `Miscontrol`) y % de ellos tras los que presionó o hizo una acción defensiva en
      `SEGUNDOS_CONTRAPRESION` segundos (`nan` sin pérdidas).
    """
    juego = _juego(eventos)
    equipos = list(pd.unique(eventos["team"].dropna()))
    filas = []
    for tramo in [t for t in ORDEN_TRAMOS if t in set(juego["tramo"])]:
        del_tramo = juego[juego["tramo"] == tramo]
        for equipo in equipos:
            propio = del_tramo["team"] == equipo
            defensiva = _defensiva(del_tramo)
            pases_rival = ~propio & (del_tramo["tipo"] == "Pass") & (del_tramo["x"] <= X_MAX_PASE_RIVAL)
            acciones = propio & defensiva & (del_tramo["x"] >= X_MIN_ACCION_DEFENSIVA)
            presiones = propio & (del_tramo["tipo"] == "Pressure")
            sin_balon = del_tramo[(presiones | (propio & defensiva)) & del_tramo["x"].notna()]
            perdidas, con = _contrapresion(del_tramo, equipo)
            filas.append(
                {
                    "tramo": tramo,
                    "seleccion": equipo,
                    "presiones": int(presiones.sum()),
                    "ppda": float(pases_rival.sum() / acciones.sum()) if acciones.any() else np.nan,
                    "altura": a_metros_largo(sin_balon["x"].mean()) if len(sin_balon) else np.nan,
                    "perdidas": perdidas,
                    "contrapresion": 100.0 * con / perdidas if perdidas else np.nan,
                }
            )
    return pd.DataFrame(
        filas,
        columns=["tramo", "seleccion", "presiones", "ppda", "altura", "perdidas", "contrapresion"],
    )


def puntos_de_presion(eventos):
    """Dónde presionó cada selección: `tramo`, `seleccion`, `x`, `y` de sus `Pressure`."""
    juego = _juego(eventos)
    presiones = juego[(juego["tipo"] == "Pressure") & juego["x"].notna()]
    return (
        presiones[["tramo", "team", "x", "y"]]
        .rename(columns={"team": "seleccion"})
        .reset_index(drop=True)
    )


def _carril(y):
    # Atacando hacia x = 120, y = 0 es la banda izquierda.
    return CARRILES[min(int(y // (ANCHO / 3)), 2)]


def carriles_por_tramo(eventos):
    """Con balón: por qué carril progresa cada selección en cada tramo.

    Una progresión es un pase completado o una conducción (`Carry`) que acerca el balón
    `AVANCE_PROGRESIVO` o más a la portería rival (`fin_x - x`). Su carril es el del
    origen (`y`, en tercios). Devuelve `tramo`, `seleccion`, `izquierda`, `centro`,
    `derecha` (cuántas) y `progresiones` (el total).
    """
    juego = _juego(eventos)
    equipos = list(pd.unique(eventos["team"].dropna()))
    movimiento = ((juego["tipo"] == "Pass") & juego["pass_outcome"].isna()) | (
        juego["tipo"] == "Carry"
    )
    progresivo = movimiento & ((juego["fin_x"] - juego["x"]) >= AVANCE_PROGRESIVO)
    progresiones = juego[progresivo & juego["y"].notna()].copy()
    progresiones["carril"] = [_carril(y) for y in progresiones["y"]]
    filas = []
    for tramo in [t for t in ORDEN_TRAMOS if t in set(juego["tramo"])]:
        for equipo in equipos:
            suyas = progresiones[(progresiones["tramo"] == tramo) & (progresiones["team"] == equipo)]
            cuenta = suyas["carril"].value_counts()
            fila = {"tramo": tramo, "seleccion": equipo}
            fila.update({carril: int(cuenta.get(carril, 0)) for carril in CARRILES})
            fila["progresiones"] = len(suyas)
            filas.append(fila)
    return pd.DataFrame(filas, columns=["tramo", "seleccion", *CARRILES, "progresiones"])


def red_de_pases_tramo(eventos, equipo, tramo):
    """`(nodos, aristas)` como `red_pases.red_de_pases`, con los pases completados de
    `equipo` en `tramo` (todos: también los de quien entró de cambio)."""
    juego = _juego(eventos)
    pases = juego[
        (juego["team"] == equipo)
        & (juego["tramo"] == tramo)
        & (juego["tipo"] == "Pass")
        & juego["pass_outcome"].isna()
    ]
    nodos = (
        pases.groupby("player")
        .agg(x=("x", "mean"), y=("y", "mean"), pases=("player", "size"))
        .reset_index()
        .rename(columns={"player": "jugador"})
    )
    entre_nodos = pases[pases["pass_recipient"].isin(nodos["jugador"])]
    aristas = (
        entre_nodos.groupby(["player", "pass_recipient"])
        .size()
        .reset_index(name="pases")
        .rename(columns={"player": "de", "pass_recipient": "a"})
    )
    return nodos, aristas


COLUMNAS_BLOQUE = [
    "tramo",
    "seleccion",
    "fase",
    "x_min",
    "x_max",
    "y_min",
    "y_max",
    "altura",
    "profundidad",
    "ancho",
    "fotos",
]


def bloque_360(fotos, eventos):
    """Forma de cada selección con balón (`fase` «con») y sin él («sin»), por tramo.

    En cada foto, la selección de quien hace el evento tiene el balón. De cada selección
    se toman sus jugadores de campo visibles (sin el portero), en sus coordenadas (las
    fotos vienen en las de quien hace el evento: los rivales se invierten), y si hay
    `MINIMO_EN_FOTO` o más se mide su bloque: del cuantil `CUANTIL_BORDE` al
    `1 - CUANTIL_BORDE` en `x` y en `y`, y la `x` media. El tramo es la media de sus fotos.

    Devuelve `COLUMNAS_BLOQUE`: el rectángulo en coordenadas de StatsBomb de la selección
    (`x_min`…`y_max`), `altura` (x media), `profundidad` y `ancho` en metros, y `fotos`.
    Solo cuenta lo que se ve en cámara. Sin fotos que valgan, un DataFrame vacío.
    """
    info = eventos.reindex(columns=["id", "period", "minute", "team"])
    info = info[info["period"].isin(TRAMOS)]
    equipos = list(pd.unique(eventos["team"].dropna()))
    if len(equipos) != 2:
        raise ValueError(f"Se esperaban 2 selecciones y hay {len(equipos)}")
    otro = {equipos[0]: equipos[1], equipos[1]: equipos[0]}

    filas = fotos[~fotos["portero"].astype(bool)].merge(info, left_on="evento_id", right_on="id")
    if filas.empty:
        return pd.DataFrame(columns=COLUMNAS_BLOQUE)
    companero = filas["companero"].astype(bool)
    filas = filas.assign(
        seleccion=np.where(companero, filas["team"], filas["team"].map(otro)),
        fase=np.where(companero, "con", "sin"),
        px=np.where(companero, filas["x"], LARGO - filas["x"]),
        py=np.where(companero, filas["y"], ANCHO - filas["y"]),
    )
    q = CUANTIL_BORDE
    grupos = filas.groupby(["evento_id", "seleccion", "fase"])
    por_foto = grupos.agg(
        n=("px", "size"),
        altura=("px", "mean"),
        period=("period", "first"),
        minute=("minute", "first"),
    )
    por_foto["x_min"] = grupos["px"].quantile(q)
    por_foto["x_max"] = grupos["px"].quantile(1 - q)
    por_foto["y_min"] = grupos["py"].quantile(q)
    por_foto["y_max"] = grupos["py"].quantile(1 - q)
    por_foto = por_foto[por_foto["n"] >= MINIMO_EN_FOTO].reset_index()
    if por_foto.empty:
        return pd.DataFrame(columns=COLUMNAS_BLOQUE)
    por_foto["tramo"] = [_tramo(p, m) for p, m in zip(por_foto["period"], por_foto["minute"])]
    resumen = por_foto.groupby(["tramo", "seleccion", "fase"], as_index=False).agg(
        x_min=("x_min", "mean"),
        x_max=("x_max", "mean"),
        y_min=("y_min", "mean"),
        y_max=("y_max", "mean"),
        altura=("altura", "mean"),
        fotos=("altura", "size"),
    )
    resumen["profundidad"] = [a_metros_largo(v) for v in resumen["x_max"] - resumen["x_min"]]
    resumen["ancho"] = [a_metros_ancho(v) for v in resumen["y_max"] - resumen["y_min"]]
    resumen["altura"] = [a_metros_largo(v) for v in resumen["altura"]]
    resumen["_orden"] = resumen["tramo"].map({t: i for i, t in enumerate(ORDEN_TRAMOS)})
    resumen = resumen.sort_values(["_orden", "seleccion", "fase"])
    return resumen.reset_index(drop=True)[COLUMNAS_BLOQUE]
