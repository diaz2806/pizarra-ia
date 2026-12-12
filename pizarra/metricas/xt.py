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

Limitación: la rejilla se construye solo con los eventos recibidos. Un partido
tiene muy pocos goles (en la final, 3) para que el valor sea estable: es una
aproximación ruidosa: las zonas sin acciones valen 0 y los valores no son comparables con los de
una rejilla ajustada a una temporada entera. Sirve para comparar jugadores y
selecciones dentro del mismo partido.
"""

import numpy as np
import pandas as pd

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


def rejilla_xt(eventos):
    """Devuelve un array (COLUMNAS, FILAS) con el xT de cada zona (ver el módulo)."""
    zonas = COLUMNAS * FILAS
    mov = _movimientos(eventos)
    origen = _zona(mov["x"], mov["y"])
    destino = _zona(mov["fin_x"], mov["fin_y"])
    ok = mov["completado"].to_numpy()

    tiros = eventos.reindex(columns=["tipo", "x", "y", "shot_outcome"])
    tiros = tiros[(tiros["tipo"] == "Shot")].dropna(subset=["x", "y"])
    zona_tiro = _zona(tiros["x"], tiros["y"])
    es_gol = (tiros["shot_outcome"] == "Goal").to_numpy()

    acciones = np.bincount(origen, minlength=zonas) + np.bincount(
        zona_tiro, minlength=zonas
    )
    goles = np.bincount(zona_tiro[es_gol], minlength=zonas).astype(float)
    transicion = np.zeros((zonas, zonas))
    np.add.at(transicion, (origen[ok], destino[ok]), 1.0)

    con_datos = acciones > 0
    divisor = np.where(con_datos, acciones, 1)
    xt = np.zeros(zonas)
    for _ in range(ITERACIONES):
        xt = (goles + transicion @ xt) / divisor
    return xt.reshape(COLUMNAS, FILAS)


def _con_xt(eventos):
    """Movimientos con la columna `xt`, calculada con la rejilla de `eventos`."""
    rejilla = rejilla_xt(eventos).ravel()
    mov = _movimientos(eventos)
    diferencia = rejilla[_zona(mov["fin_x"], mov["fin_y"])] - rejilla[
        _zona(mov["x"], mov["y"])
    ]
    hacia_delante = (mov["fin_x"] > mov["x"]).to_numpy()
    xt = np.where(hacia_delante, np.maximum(diferencia, 0.0), 0.0)
    # Un pase fallido no suma ni resta: la pérdida ya baja el valor de la zona.
    mov["xt"] = np.where(mov["completado"], xt, 0.0)
    return mov


def xt_por_jugador(eventos):
    """DataFrame (`jugador`, `team`, `xt`, `acciones`) con el xT generado por jugador.

    `eventos` son los eventos Silver (ver el módulo). `acciones` cuenta los pases
    (también fallidos) y conducciones del jugador. Ordenado por `xt` descendente.
    """
    mov = _con_xt(eventos)
    return (
        mov.groupby(["player", "team"])
        .agg(xt=("xt", "sum"), acciones=("xt", "size"))
        .reset_index()
        .rename(columns={"player": "jugador"})
        .sort_values("xt", ascending=False, ignore_index=True)
    )


def xt_por_equipo(eventos):
    """DataFrame (`team`, `xt`, `acciones`) con el xT generado por selección.

    Misma definición que `xt_por_jugador`, sumada por selección.
    """
    mov = _con_xt(eventos)
    return (
        mov.groupby("team")
        .agg(xt=("xt", "sum"), acciones=("xt", "size"))
        .reset_index()
        .sort_values("xt", ascending=False, ignore_index=True)
    )
