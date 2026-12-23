"""Qué dicen las métricas de un partido, calculado aquí y no por el modelo.

El modelo se equivocaba al interpretar el PPDA (menor = más presión) y al comparar
tramos. Estas funciones reciben las filas que devuelven las consultas y dan la lectura
ya hecha: qué selección presionó más, en qué tramo dominó cada una y si su dominio
sube o baja de un tramo al siguiente. La lectura no lleva cifras: las cifras siguen
viniendo de las filas de Gold.
"""

import math

# Puntos de field tilt a partir de los que un cambio entre tramos cuenta como subida o
# bajada; por debajo, el dominio se mantiene.
UMBRAL_TENDENCIA = 5.0


def _numero(valor):
    """`valor` como float; `None` si falta o no es un número (NaN)."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(numero) else numero


def _extremo(filas, columna, mayor):
    """La selección con el valor más alto (o más bajo) de `columna`.

    `None` si no hay dos selecciones con dato o si empatan: entonces no hay nada que
    comparar.
    """
    valores = [
        (numero, fila["seleccion"])
        for fila in filas
        if (numero := _numero(fila.get(columna))) is not None
    ]
    if len(valores) < 2:
        return None
    valores.sort(reverse=mayor)
    if valores[0][0] == valores[1][0]:
        return None
    return valores[0][1]


def lectura_partido(filas):
    """Lectura de `metricas_partido`: quién presionó más y quién recuperó más arriba.

    - `presiona_mas`: la selección con el PPDA más bajo (menos pases del rival por
      cada acción defensiva).
    - `recupera_mas_arriba`: la de mayor `altura_recuperacion`.

    Una clave falta si no hay las dos selecciones o empatan.
    """
    lectura = {
        "presiona_mas": _extremo(filas, "ppda", mayor=False),
        "recupera_mas_arriba": _extremo(filas, "altura_recuperacion", mayor=True),
    }
    return {clave: valor for clave, valor in lectura.items() if valor is not None}


def lectura_xt(filas):
    """Lectura de `xt_selecciones`: `genera_mas_xt`, la selección con más xT."""
    seleccion = _extremo(filas, "xt", mayor=True)
    return {"genera_mas_xt": seleccion} if seleccion is not None else {}


def tendencia(anterior, actual, umbral=UMBRAL_TENDENCIA):
    """`sube`, `baja` o `se mantiene` de un tramo al siguiente; `None` sin datos."""
    anterior, actual = _numero(anterior), _numero(actual)
    if anterior is None or actual is None:
        return None
    if actual - anterior >= umbral:
        return "sube"
    if anterior - actual >= umbral:
        return "baja"
    return "se mantiene"


def lectura_tramos(filas):
    """Lectura de `metricas_tramos`, por selección, a partir del `field_tilt`.

    `filas` van en orden de juego. Para cada selección:

    - `mas_dominio` y `menos_dominio`: el tramo con el field tilt más alto y más bajo.
    - `tendencia`: para cada tramo desde el segundo, si su field tilt `sube`, `baja` o
      `se mantiene` frente al tramo anterior (umbral: `UMBRAL_TENDENCIA` puntos).
    """
    por_seleccion = {}
    for fila in filas:
        por_seleccion.setdefault(fila["seleccion"], []).append(fila)

    lectura = {}
    for seleccion, propias in por_seleccion.items():
        con_dato = [
            (numero, fila["tramo"])
            for fila in propias
            if (numero := _numero(fila.get("field_tilt"))) is not None
        ]
        if not con_dato:
            continue
        cambios = {}
        for anterior, actual in zip(propias, propias[1:]):
            sentido = tendencia(anterior.get("field_tilt"), actual.get("field_tilt"))
            if sentido is not None:
                cambios[actual["tramo"]] = sentido
        lectura[seleccion] = {
            "mas_dominio": max(con_dato, key=lambda par: par[0])[1],
            "menos_dominio": min(con_dato, key=lambda par: par[0])[1],
            "tendencia": cambios,
        }
    return lectura
