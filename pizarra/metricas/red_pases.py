"""Red de pases y posiciones medias de una selección en un partido."""


def red_de_pases(eventos, equipo):
    """Devuelve `(nodos, aristas)` de `equipo`, a partir de los eventos Silver.

    Solo cuentan los pases completados (`Pass` sin `pass_outcome`) anteriores, según
    `index`, a la primera `Substitution` de `equipo`. Si no hizo cambios, cuentan los
    de todo el partido, sin la tanda de penaltis (`period` 5).

    - `nodos` (`jugador`, `x`, `y`, `pases`): una fila por jugador con algún pase
      completado. `x`, `y` son la media del origen de esos pases y `pases`, cuántos dio.
    - `aristas` (`de`, `a`, `pases`): pases completados de `de` a `a`; cada sentido
      es una fila. Solo une jugadores de `nodos`: quien recibe pero no completa
      ningún pase no tiene posición media y se queda fuera.
    """
    if equipo not in set(eventos["team"]):
        raise ValueError(f"No hay eventos de la selección {equipo!r}")
    # Un DataFrame sin pases fallados no trae la columna `pass_outcome`.
    juego = eventos.reindex(
        columns=[
            "index",
            "period",
            "team",
            "tipo",
            "player",
            "pass_recipient",
            "pass_outcome",
            "x",
            "y",
        ]
    )
    juego = juego[(juego["team"] == equipo) & (juego["period"] != 5)]

    cambios = juego.loc[juego["tipo"] == "Substitution", "index"]
    if not cambios.empty:
        juego = juego[juego["index"] < cambios.min()]
    pases = juego[(juego["tipo"] == "Pass") & juego["pass_outcome"].isna()]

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
