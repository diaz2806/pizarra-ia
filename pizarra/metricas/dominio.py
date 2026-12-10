"""Dominio de cada selección por tramos de 15 minutos."""

import pandas as pd

# Tramos de cada `period`: (etiqueta, minuto en que empieza).
# El descuento se queda en el último tramo de su parte. Los periodos 3 y 4 son la
# prórroga; el 5 (tanda de penaltis) no forma parte del juego y no se cuenta.
TRAMOS = {
    1: (("0-15", 0), ("15-30", 15), ("30-45+", 30)),
    2: (("45-60", 45), ("60-75", 60), ("75-90+", 75)),
    3: (("90-105+", 90),),
    4: (("105-120+", 105),),
}

# Último tercio rival: cada selección ataca hacia x = 120.
X_ULTIMO_TERCIO = 80


def _tramo(period, minute):
    return next(
        etiqueta for etiqueta, inicio in reversed(TRAMOS[period]) if minute >= inicio
    )


def dominio_por_tramos(eventos):
    """Una fila por tramo y selección de un partido, a partir de los eventos Silver.

    - `pases_completados`: eventos `Pass` sin `pass_outcome`.
    - `pases_ultimo_tercio`: los completados que salen desde `x` >= 80.
    - `tiros` y `xg`: eventos `Shot` y suma de su `shot_statsbomb_xg`.
    - `field_tilt`: % de `pases_ultimo_tercio` de la selección sobre el total de
      ambas en el tramo (de 0 a 100; nulo si ninguna tiene).

    Los tramos de la prórroga solo aparecen si el partido la tuvo.
    """
    selecciones = eventos["team"].unique()
    # Un DataFrame sin tiros (o sin pases fallados) no trae esas columnas.
    juego = eventos.reindex(
        columns=[
            "period",
            "minute",
            "team",
            "tipo",
            "x",
            "pass_outcome",
            "shot_statsbomb_xg",
        ]
    )
    juego = juego[juego["period"].isin(TRAMOS)]

    pase = (juego["tipo"] == "Pass") & juego["pass_outcome"].isna()
    medidas = pd.DataFrame(
        {
            "tramo": [_tramo(p, m) for p, m in zip(juego["period"], juego["minute"])],
            "seleccion": juego["team"],
            "pases_completados": pase.astype(int),
            "pases_ultimo_tercio": (pase & (juego["x"] >= X_ULTIMO_TERCIO)).astype(int),
            "tiros": (juego["tipo"] == "Shot").astype(int),
            "xg": juego["shot_statsbomb_xg"].astype(float).fillna(0.0),
        },
        index=juego.index,
    )

    prorroga = set(juego["period"])
    tramos = [
        etiqueta
        for period, de_la_parte in TRAMOS.items()
        if period <= 2 or period in prorroga
        for etiqueta, _ in de_la_parte
    ]
    # Todas las combinaciones, también las de una selección sin ninguna acción.
    filas = pd.MultiIndex.from_product(
        [tramos, selecciones], names=["tramo", "seleccion"]
    )
    dominio = (
        medidas.groupby(["tramo", "seleccion"]).sum().reindex(filas, fill_value=0)
    )

    total = dominio.groupby(level="tramo")["pases_ultimo_tercio"].transform("sum")
    dominio["field_tilt"] = 100 * dominio["pases_ultimo_tercio"] / total.where(total > 0)
    return dominio.reset_index()
