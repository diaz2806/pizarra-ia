"""xT (amenaza esperada) de pases y conducciones, por jugador y por selección.

xT mide cuánto sube la probabilidad de que la posesión acabe en gol por mover el
balón de una zona a otra. El campo (120 x 80, cada selección ataca hacia x=120) se
divide en una rejilla de `COLUMNAS` x `FILAS` = 12 x 8 zonas. El valor de cada zona
es la probabilidad de marcar tras tener el balón en ella: se obtiene por iteración
de valor con los eventos recibidos,

    xT(zona) = (goles desde la zona + sum(movimientos completados a zona2 * xT(zona2)))
               / (tiros desde la zona + movimientos desde la zona)

donde un movimiento es un `Pass` o un `Carry` y un tiro es un `Shot`. Los
movimientos fallidos (pase con `pass_outcome`) cuentan en el denominador y no
llevan a ninguna zona: perder el balón vale 0 y baja el valor de la zona de origen.

xT generado por una acción = xT(zona de fin) - xT(zona de origen) si es un pase
completado o una conducción hacia delante (`fin_x` > `x`) y la diferencia es positiva;
en cualquier otro caso vale 0. Un pase fallido no suma ni resta xT (la pérdida ya
penaliza la zona) y una acción hacia atrás o que baja de valor no resta: solo se suma
lo que se genera, así que el xT de un jugador o selección nunca es negativo.

Rejilla: se entrena una vez con una temporada entera de las cinco grandes ligas
(Wyscout 2017/18, ver `pizarra.ingesta.wyscout`) y se guarda en `gold.xt_rejilla`.
Así el valor de cada zona es estable y el xT compara entre partidos. Si Gold no tiene
la rejilla, se ajusta con los eventos del propio partido: con tan pocos goles (en la
final, 3) es una aproximación ruidosa que solo compara dentro de ese partido.
"""

import numpy as np

COLUMNAS = 12
FILAS = 8
LARGO = 120.0
ANCHO = 80.0
ITERACIONES = 100


def _zona(x, y):
    """Índice de zona (0 .. COLUMNAS*FILAS-1) de coordenadas; el borde cae dentro."""
    col = np.clip((np.asarray(x) / LARGO * COLUMNAS).astype(int), 0, COLUMNAS - 1)
    fila = np.clip((np.asarray(y) / ANCHO * FILAS).astype(int), 0, FILAS - 1)
    return col * FILAS + fila


def _movimientos(eventos):
    """Pases y conducciones con origen y fin conocidos, y si se completaron."""
    datos = eventos.reindex(
        columns=["tipo", "team", "player", "x", "y", "fin_x", "fin_y", "pass_outcome"]
    )
    datos = datos[datos["tipo"].isin(["Pass", "Carry"])]
    datos = datos.dropna(subset=["x", "y", "fin_x", "fin_y"]).copy()
    datos["completado"] = datos["pass_outcome"].isna()
    return datos


def _conteos(eventos):
    """Lo que hace falta para la rejilla: `acciones`, `goles` y `transicion` por zona.

    `acciones` (zonas) cuenta los movimientos y tiros que salen de cada zona, `goles`
    (zonas) los tiros que acaban en gol y `transicion` (zonas x zonas) los
    movimientos completados de una zona a otra. Se suman entre lotes antes de
    resolver la rejilla.
    """
    zonas = COLUMNAS * FILAS
    mov = _movimientos(eventos)
    origen = _zona(mov["x"], mov["y"])
    destino = _zona(mov["fin_x"], mov["fin_y"])
    ok = mov["completado"].to_numpy()

    tiros = eventos.reindex(columns=["tipo", "x", "y", "shot_outcome", "period"])
    # La tanda de penaltis (periodo 5) no es juego: inflaría el xT del punto de penalti.
    tiros = tiros[(tiros["tipo"] == "Shot") & (tiros["period"] != 5)].dropna(subset=["x", "y"])
    zona_tiro = _zona(tiros["x"], tiros["y"])
    es_gol = (tiros["shot_outcome"] == "Goal").to_numpy()

    acciones = np.bincount(origen, minlength=zonas) + np.bincount(
        zona_tiro, minlength=zonas
    )
    goles = np.bincount(zona_tiro[es_gol], minlength=zonas).astype(float)
    transicion = np.zeros((zonas, zonas))
    np.add.at(transicion, (origen[ok], destino[ok]), 1.0)
    return {"acciones": acciones, "goles": goles, "transicion": transicion}


def _resolver(conteos):
    """Rejilla (COLUMNAS, FILAS) de unos `_conteos`, por iteración de valor."""
    acciones = conteos["acciones"]
    divisor = np.where(acciones > 0, acciones, 1)
    xt = np.zeros(COLUMNAS * FILAS)
    for _ in range(ITERACIONES):
        xt = (conteos["goles"] + conteos["transicion"] @ xt) / divisor
    return xt.reshape(COLUMNAS, FILAS)


def rejilla_xt(eventos):
    """Devuelve un array (COLUMNAS, FILAS) con el xT de cada zona (ver el módulo)."""
    return _resolver(_conteos(eventos))


def rejilla_de_lotes(lotes):
    """La rejilla de xT de varios lotes de eventos juntos, como si fueran uno.

    Así se entrena con una temporada entera: cada lote (una liga) se cuenta y se
    suelta antes del siguiente.
    """
    total = None
    for eventos in lotes:
        conteo = _conteos(eventos)
        total = conteo if total is None else {c: total[c] + conteo[c] for c in total}
    if total is None:
        raise ValueError("Sin eventos para entrenar la rejilla de xT")
    return _resolver(total)


def _con_xt(eventos, rejilla=None):
    """Movimientos con la columna `xt`: con `rejilla` o, sin ella, la de `eventos`."""
    rejilla = (rejilla_xt(eventos) if rejilla is None else np.asarray(rejilla)).ravel()
    mov = _movimientos(eventos)
    diferencia = rejilla[_zona(mov["fin_x"], mov["fin_y"])] - rejilla[
        _zona(mov["x"], mov["y"])
    ]
    hacia_delante = (mov["fin_x"] > mov["x"]).to_numpy()
    xt = np.where(hacia_delante, np.maximum(diferencia, 0.0), 0.0)
    # Un pase fallido no suma ni resta: la pérdida ya baja el valor de la zona.
    mov["xt"] = np.where(mov["completado"], xt, 0.0)
    return mov


def xt_por_jugador(eventos, rejilla=None):
    """DataFrame (`jugador`, `team`, `xt`, `acciones`) con el xT generado por jugador.

    `eventos` son los eventos Silver (ver el módulo) y `rejilla`, la entrenada (de
    `gold.xt_rejilla`); sin ella, se ajusta con `eventos`. `acciones` cuenta los pases
    (también fallidos) y conducciones del jugador. Ordenado por `xt` descendente.
    """
    mov = _con_xt(eventos, rejilla)
    return (
        mov.groupby(["player", "team"])
        .agg(xt=("xt", "sum"), acciones=("xt", "size"))
        .reset_index()
        .rename(columns={"player": "jugador"})
        .sort_values("xt", ascending=False, ignore_index=True)
    )


def xt_por_zonas(eventos, rejilla=None):
    """DataFrame (`team`, `columna`, `fila`, `xt`) con el xT generado desde cada zona.

    Misma definición de xT por acción que `xt_por_jugador`, sumada por selección y por
    zona de origen de la acción: `columna` (0 .. COLUMNAS-1, de la propia portería al
    ataque) y `fila` (0 .. FILAS-1) son las de la rejilla de 12 x 8. Solo salen las
    zonas donde la selección generó xT positivo; el resto vale 0. La suma de `xt` de
    una selección es igual a su `xt` de `xt_por_equipo`. Ordenado por selección,
    columna y fila. Las coordenadas son las de los datos: la selección visitante no se
    invierte aquí (eso es solo del dibujo).
    """
    mov = _con_xt(eventos, rejilla)
    zona = _zona(mov["x"], mov["y"])
    mov = mov.assign(columna=zona // FILAS, fila=zona % FILAS)
    mov = mov[mov["xt"] > 0]
    return (
        mov.groupby(["team", "columna", "fila"], as_index=False)
        .agg(xt=("xt", "sum"))
        .sort_values(["team", "columna", "fila"], ignore_index=True)
    )


def xt_por_equipo(eventos, rejilla=None):
    """DataFrame (`team`, `xt`, `acciones`) con el xT generado por selección.

    Misma definición que `xt_por_jugador`, sumada por selección.
    """
    mov = _con_xt(eventos, rejilla)
    return (
        mov.groupby("team")
        .agg(xt=("xt", "sum"), acciones=("xt", "size"))
        .reset_index()
        .sort_values("xt", ascending=False, ignore_index=True)
    )
