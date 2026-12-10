"""Presión de cada selección: PPDA y altura de recuperación.

Parte de los eventos Silver de un partido. Las coordenadas son las de StatsBomb:
cada selección ataca hacia x = 120, así que la x de un evento está en las
coordenadas de quien lo hace. La tanda de penaltis (`period` 5) no se cuenta.
"""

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
