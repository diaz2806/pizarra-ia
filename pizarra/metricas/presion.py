"""Presión de cada selección: PPDA y altura de recuperación, más las métricas 360.

Parte de los eventos Silver de un partido. Las coordenadas son las de StatsBomb:
cada selección ataca hacia x = 120, así que la x de un evento está en las
coordenadas de quien lo hace. La tanda de penaltis (`period` 5) no se cuenta.

Las métricas 360 (`rivales_superados`, `presion_al_recibir`, `altura_linea_defensiva`,
ADR 0018) usan además las fotos de `fotos_360_silver` (o de `gold.foto_360`): una fila
por jugador visible con `evento_id`, `companero`, `actor`, `portero`, `x` e `y`, en el
mismo campo 120×80 que los eventos y con `companero` referido a quien hace el evento.
**Limitación común:** la foto solo recoge lo que se ve en la cámara; un jugador fuera de
plano no cuenta, así que todas las cifras 360 son un mínimo. Los jugadores de la foto no
tienen identidad: se sabe cuántos, no quiénes. Un evento sin foto no entra en la media.
"""

import numpy as np
import pandas as pd

from pizarra.metricas.dominio import TRAMOS, _tramo

# 5 m medidos sobre el campo de 120×80 (que representa unos 105×68 m): un metro son
# ~1,14 unidades en x y ~1,18 en y, así que 5 m son ~5,7-5,9 unidades. Se usan 5
# unidades, como pide el backlog, sin distinguir ejes.
RADIO_PRESION = 5.0
DEFENSAS_LINEA = 4
CAMPO_LARGO = 120.0

# La misma franja del campo vista desde cada lado (120 - 72 = 48).
X_MAX_PASE_RIVAL = 72
X_MIN_ACCION_DEFENSIVA = 48

# Además de los `Duel` de tipo `Tackle`.
ACCIONES_DEFENSIVAS = ("Interception", "Foul Committed", "Ball Recovery")


def _juego(eventos, equipo):
    """Eventos sin la tanda de penaltis; falla si la selección no está en ellos."""
    # Con un nombre mal escrito, todos los pases del partido contarían como del rival.
    if equipo not in set(eventos["team"]):
        raise ValueError(f"No hay eventos de la selección {equipo!r}")
    return eventos[eventos["period"] != 5]


def ppda(eventos, equipo):
    """PPDA (pases permitidos por acción defensiva) de `equipo` en un partido.

    pases del rival con `x` <= 72 (su 60 % de campo, en sus coordenadas)
    ÷ acciones defensivas de `equipo` con `x` >= 48 (esa zona, en las suyas)

    Los pases son todos los eventos `Pass`, completados o no. Las acciones
    defensivas son `Duel` de tipo `Tackle`, `Interception`, `Foul Committed` y
    `Ball Recovery`, con independencia de su resultado. Los eventos `Pressure`
    no cuentan.

    Cuanto más bajo, más presiona. Devuelve `nan` si no hay acciones defensivas
    en la zona.
    """
    juego = _juego(eventos, equipo)
    propio = juego["team"] == equipo

    pases = ~propio & (juego["tipo"] == "Pass") & (juego["x"] <= X_MAX_PASE_RIVAL)

    defensiva = juego["tipo"].isin(ACCIONES_DEFENSIVAS)
    # Un DataFrame sin ningún duelo no trae la columna `duel_type`.
    if "duel_type" in juego:
        defensiva |= (juego["tipo"] == "Duel") & (juego["duel_type"] == "Tackle")
    acciones = propio & defensiva & (juego["x"] >= X_MIN_ACCION_DEFENSIVA)

    if not acciones.any():
        return float("nan")
    return float(pases.sum() / acciones.sum())


def altura_recuperacion(eventos, equipo):
    """Altura media de recuperación de `equipo` en un partido.

    Media de la `x` (de 0 a 120; cuanto más alta, más cerca de la portería rival)
    de todos sus eventos `Ball Recovery`, incluidos los que StatsBomb marca como
    fallidos. Devuelve `nan` si no tiene ninguno.
    """
    juego = _juego(eventos, equipo)
    recuperaciones = (juego["team"] == equipo) & (juego["tipo"] == "Ball Recovery")
    return float(juego.loc[recuperaciones, "x"].mean())


# --- Métricas 360 (ADR 0018) ---

COLUMNAS_SUPERADOS = ["jugador", "team", "pases", "rivales_superados"]
COLUMNAS_SUPERADOS_SELECCION = ["team", "pases", "rivales_superados"]
COLUMNAS_PRESION = ["jugador", "team", "recepciones", "presion_media"]
COLUMNAS_LINEA = ["tramo", "seleccion", "altura", "eventos"]


def _superados_por_pase(pases, fotos):
    """Una fila (`evento_id`, `jugador`, `team`, `rivales_superados`) por pase medible."""
    columnas = ["id", "index", "period", "team", "player", "tipo", "x", "pass_recipient",
                "pass_outcome"]
    juego = pases.reindex(columns=columnas)
    juego = juego[juego["period"] != 5]
    juego = juego.sort_values("index", kind="stable").reset_index(drop=True)
    con_foto = set(fotos["evento_id"])
    rivales = {
        evento: grupo["x"].to_numpy(dtype=float)
        for evento, grupo in fotos[~fotos["companero"].astype(bool)].groupby("evento_id")
    }
    vacio = np.array([], dtype=float)
    posiciones = juego.groupby("player").indices  # posiciones ordenadas por jugador

    filas = []
    completados = juego[(juego["tipo"] == "Pass") & juego["pass_outcome"].isna()]
    for pos, pase in completados.iterrows():
        receptor = pase["pass_recipient"]
        if pd.isna(receptor) or pd.isna(pase["x"]) or pase["id"] not in con_foto:
            continue
        propias = posiciones.get(receptor, [])
        siguiente = np.searchsorted(propias, pos, side="right")
        if siguiente >= len(propias):
            continue
        destino = juego.iloc[propias[siguiente]]
        if (
            destino["period"] != pase["period"]
            or pd.isna(destino["x"])
            or destino["id"] not in con_foto
        ):
            continue
        antes = int((rivales.get(pase["id"], vacio) > pase["x"]).sum())
        despues = int((rivales.get(destino["id"], vacio) > destino["x"]).sum())
        filas.append(
            {
                "evento_id": pase["id"],
                "jugador": pase["player"],
                "team": pase["team"],
                "rivales_superados": max(0, antes - despues),
            }
        )
    return pd.DataFrame(
        filas, columns=["evento_id", "jugador", "team", "rivales_superados"]
    )


def rivales_superados(pases, fotos):
    """Rivales superados por pase (*packing*), por jugador, en un partido.

    `pases` son los eventos Silver del partido (hacen falta todos, para hallar el siguiente
    evento del receptor) y `fotos` las de `fotos_360_silver`. Para cada pase completado
    (sin `pass_outcome`) con foto en su origen y en el siguiente evento de quien lo recibe
    (`pass_recipient`, en el mismo periodo), cuenta los rivales visibles con `x` mayor que
    la del balón (entre el balón y la portería rival, pues cada selección ataca hacia
    x = 120) antes del pase y después, en el evento del receptor. Los rivales superados del
    pase son la diferencia, con mínimo 0: un rival que entra en plano no resta.

    Devuelve `jugador`, `team` (de quien pasa), `pases` (los medibles) y
    `rivales_superados` (suma). Solo cuenta lo que se ve en cámara: es un mínimo, y los
    pases sin foto no entran en `pases`. Sin pases medibles, un DataFrame vacío.
    """
    por_pase = _superados_por_pase(pases, fotos)
    if por_pase.empty:
        return pd.DataFrame(columns=COLUMNAS_SUPERADOS)
    resumen = por_pase.groupby(["jugador", "team"], as_index=False).agg(
        pases=("evento_id", "count"), rivales_superados=("rivales_superados", "sum")
    )
    return resumen[COLUMNAS_SUPERADOS]


def rivales_superados_seleccion(pases, fotos):
    """Lo mismo que `rivales_superados`, sumado por selección (`team`)."""
    por_pase = _superados_por_pase(pases, fotos)
    if por_pase.empty:
        return pd.DataFrame(columns=COLUMNAS_SUPERADOS_SELECCION)
    resumen = por_pase.groupby("team", as_index=False).agg(
        pases=("evento_id", "count"), rivales_superados=("rivales_superados", "sum")
    )
    return resumen[COLUMNAS_SUPERADOS_SELECCION]


def presion_al_recibir(recepciones, fotos):
    """Presión al recibir: rivales a menos de 5 m de quien recibe el balón.

    `recepciones` son los eventos Silver (se usan los `Ball Receipt` que no son fallidos,
    sin la tanda de penaltis) y `fotos` las de `fotos_360_silver`. En cada recepción con
    foto se cuentan los rivales visibles a menos de `RADIO_PRESION` de quien recibe (su
    fila `actor`, o la `x`/`y` del evento si falta). El campo de 120×80 representa
    unos 105×68 m, así que 5 m son unas 5,7-5,9 unidades; se usan 5 unidades, sin
    distinguir ejes. El portero rival cuenta como cualquier otro rival.

    Devuelve `jugador`, `team`, `recepciones` (las medibles) y `presion_media` (rivales
    cercanos por recepción). Solo cuenta lo que se ve en cámara: es un mínimo. Sin
    recepciones con foto, un DataFrame vacío.
    """
    columnas = ["id", "period", "team", "player", "tipo", "x", "y", "ball_receipt_outcome"]
    juego = recepciones.reindex(columns=columnas)
    recibe = juego[
        (juego["period"] != 5)
        & (juego["tipo"] == "Ball Receipt")
        & juego["ball_receipt_outcome"].isna()
        & juego["id"].isin(set(fotos["evento_id"]))
    ].set_index("id").copy()
    if recibe.empty:
        return pd.DataFrame(columns=COLUMNAS_PRESION)

    actores = fotos[fotos["actor"].astype(bool)].drop_duplicates("evento_id")
    actores = actores.set_index("evento_id")[["x", "y"]]
    recibe["px"] = actores["x"].reindex(recibe.index).fillna(recibe["x"])
    recibe["py"] = actores["y"].reindex(recibe.index).fillna(recibe["y"])
    recibe = recibe.dropna(subset=["px", "py"])

    rivales = fotos[~fotos["companero"].astype(bool)][["evento_id", "x", "y"]]
    cerca = rivales.merge(
        recibe[["px", "py"]], left_on="evento_id", right_index=True
    )
    distancia = np.hypot(cerca["x"] - cerca["px"], cerca["y"] - cerca["py"])
    cercanos = cerca[distancia < RADIO_PRESION].groupby("evento_id").size()
    recibe["cercanos"] = cercanos.reindex(recibe.index).fillna(0).astype(int)

    resumen = recibe.groupby(["player", "team"], as_index=False).agg(
        recepciones=("cercanos", "count"), presion_media=("cercanos", "mean")
    )
    return resumen.rename(columns={"player": "jugador"})[COLUMNAS_PRESION]


def altura_linea_defensiva(fotos, eventos):
    """Altura de la línea defensiva por tramo y selección.

    Para cada evento con foto en que el otro equipo tiene el balón (`possession_team` del
    evento; si falta, el equipo que lo hace), toma los `DEFENSAS_LINEA` (4) jugadores
    visibles más retrasados de la selección sin balón, sin el portero, y calcula su `x`
    media en las coordenadas de esa selección (0 = su portería; las fotos vienen en las
    de quien hace el evento, así que si es el rival se invierte con 120 - x). Un evento con
    menos de cuatro defensas visibles no cuenta. La altura del tramo es la media de esos
    eventos (los tramos son los de `dominio.TRAMOS`; sin la tanda de penaltis).

    Devuelve `tramo`, `seleccion` (la que defiende), `altura` y `eventos` (cuántos
    entran). Solo cuenta lo que se ve en cámara: si un defensa queda fuera de plano, la
    línea medida puede ser más adelantada que la real. Sin datos, un DataFrame vacío.
    """
    info = eventos.reindex(columns=["id", "period", "minute", "team", "possession_team"])
    info = info[info["period"].isin(TRAMOS)].copy()
    info["posesion"] = info["possession_team"].fillna(info["team"])
    equipos = list(pd.unique(eventos["team"].dropna()))
    if len(equipos) != 2:
        raise ValueError(f"Se esperaban 2 selecciones y hay {len(equipos)}")
    otro = {equipos[0]: equipos[1], equipos[1]: equipos[0]}
    info["defensor"] = info["posesion"].map(otro)
    info["actor_defiende"] = info["team"] == info["defensor"]

    filas = fotos[~fotos["portero"].astype(bool)].merge(
        info, left_on="evento_id", right_on="id"
    )
    # La fila es de la selección sin balón si `companero` coincide con que el actor lo sea.
    filas = filas[filas["companero"].astype(bool) == filas["actor_defiende"]]
    filas = filas.assign(
        propia=np.where(filas["actor_defiende"], filas["x"], CAMPO_LARGO - filas["x"])
    )
    atras = filas.sort_values("propia").groupby("evento_id").head(DEFENSAS_LINEA)
    por_evento = atras.groupby("evento_id").agg(
        n=("propia", "size"),
        altura=("propia", "mean"),
        period=("period", "first"),
        minute=("minute", "first"),
        seleccion=("defensor", "first"),
    )
    por_evento = por_evento[por_evento["n"] == DEFENSAS_LINEA].copy()
    if por_evento.empty:
        return pd.DataFrame(columns=COLUMNAS_LINEA)
    por_evento["tramo"] = [
        _tramo(p, m) for p, m in zip(por_evento["period"], por_evento["minute"])
    ]
    resumen = por_evento.groupby(["tramo", "seleccion"], as_index=False).agg(
        altura=("altura", "mean"), eventos=("altura", "size")
    )
    orden = {e: i for i, e in enumerate(e for parte in TRAMOS.values() for e, _ in parte)}
    resumen["_orden"] = resumen["tramo"].map(orden)
    resumen = resumen.sort_values(["_orden", "seleccion"])
    return resumen.reset_index(drop=True)[COLUMNAS_LINEA]
