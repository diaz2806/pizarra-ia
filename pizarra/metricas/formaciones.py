"""Onces y formaciones a partir de `alineacion` y `cambio_tactico` de Silver.

Los DataFrames son de un solo partido y `equipo` es el nombre de la selección
tal como viene en la columna `seleccion`.
"""


def _presentar(formacion):
    """StatsBomb da la formación como número: 4231 -> "4-2-3-1"."""
    return "-".join(str(formacion))


def formacion_inicial(alineacion, equipo):
    """Formación con la que `equipo` empezó el partido, como "4-2-3-1".

    Lanza `ValueError` si no hay exactamente un once inicial de ese equipo.
    """
    once = alineacion[alineacion["seleccion"] == equipo]
    onces = once["evento_id"].nunique()
    if onces != 1:
        raise ValueError(f"Se esperaba un once inicial de {equipo!r} y hay {onces}")
    return _presentar(once["formacion"].iloc[0])


def cambios_de_sistema(cambio_tactico, equipo):
    """Un DataFrame (`minuto`, `formacion`) con cada cambio táctico de `equipo`.

    Hay una fila por evento `Tactical Shift`, en orden de juego. `formacion` es
    la que queda tras el evento y puede ser igual a la anterior: StatsBomb
    también registra así los cambios de posiciones sin cambio de dibujo.
    Sin cambios (o con un equipo que no está) devuelve el DataFrame vacío.
    """
    cambios = (
        cambio_tactico[cambio_tactico["seleccion"] == equipo]
        .drop_duplicates("evento_id")  # Silver trae una fila por jugador
        .sort_values(["period", "minute"], kind="stable")
    )
    return (
        cambios[["minute", "formacion"]]
        .rename(columns={"minute": "minuto"})
        .assign(formacion=cambios["formacion"].map(_presentar))
        .reset_index(drop=True)
    )
