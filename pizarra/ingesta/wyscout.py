"""Eventos de Wyscout (temporada 2017/18) para entrenar la rejilla de xT.

Es el dataset público de Pappalardo et al. (2019), «A public data set of
spatio-temporal match events in soccer competitions», Scientific Data 6:236
(CC BY 4.0). Se descarga a mano en `data/wyscout/` (ver el README); no se sube al
repositorio.

Se usan las cinco grandes ligas (`LIGAS`): una temporada entera, 1.826 partidos. Cada
fichero `events_<liga>.json` se lee, se reduce a lo que necesita xT y se suelta antes
de abrir el siguiente, para no tener varios cientos de MB en memoria a la vez.

Formato (de los artículos de figshare): cada evento trae `eventName`,
`subEventName`, `positions` (origen y, si lo hay, fin, en % del campo: x de 0 a 100
hacia la portería rival, y de 0 a 100 desde la banda izquierda del que ataca) y
`tags` (`TAG_PRECISO` 1801 en un pase completado, `TAG_GOL` 101 en un gol). Se pasa
al esquema de los eventos Silver de StatsBomb (campo de 120 x 80, el mismo sentido
de ataque) para que `pizarra.metricas.xt` lo cuente igual.

Solo juego abierto: pases (`eventName` "Pass") y tiros (`eventName` "Shot"); ni
saques, ni faltas, ni penaltis. Wyscout no tiene conducciones, así que la rejilla
se entrena solo con pases.
"""

import json
import logging
from pathlib import Path

import pandas as pd

from pizarra.ingesta.esquemas import ESQUEMA_WYSCOUT
from pizarra.metricas.xt import rejilla_de_lotes

LIGAS = ("England", "France", "Germany", "Italy", "Spain")
TAG_GOL = 101
TAG_PRECISO = 1801
LARGO, ANCHO = 120.0, 80.0

registro = logging.getLogger(__name__)


def _en_campo(posicion):
    return 0 <= posicion.get("x", -1) <= 100 and 0 <= posicion.get("y", -1) <= 100


def _punto(posicion):
    return posicion["x"] / 100 * LARGO, posicion["y"] / 100 * ANCHO


def eventos_wyscout(registros):
    """Pases y tiros de juego abierto de Wyscout, con las columnas Silver de xT.

    Devuelve `tipo` (Pass o Shot), `x`, `y`, `fin_x`, `fin_y`, `pass_outcome`
    (nulo si el pase llegó, "Incomplete" si no) y `shot_outcome` ("Goal" o nulo).
    Un pase sin posición de fin queda fuera, y también el evento con alguna posición
    fuera del campo (Wyscout da porcentajes de 0 a 100): se cuenta en el log. El
    resultado se valida con `ESQUEMA_WYSCOUT`.
    """
    filas = []
    fuera = 0
    for evento in registros:
        tipo = evento.get("eventName")
        posiciones = evento.get("positions") or []
        if tipo not in ("Pass", "Shot") or not posiciones:
            continue
        usadas = posiciones[:2] if tipo == "Pass" else posiciones[:1]
        if not all(_en_campo(posicion) for posicion in usadas):
            fuera += 1
            continue
        etiquetas = {tag.get("id") for tag in evento.get("tags") or []}
        x, y = _punto(posiciones[0])
        if tipo == "Pass":
            if len(posiciones) < 2:
                continue
            fin_x, fin_y = _punto(posiciones[1])
            filas.append(
                {
                    "tipo": "Pass",
                    "x": x,
                    "y": y,
                    "fin_x": fin_x,
                    "fin_y": fin_y,
                    "pass_outcome": None if TAG_PRECISO in etiquetas else "Incomplete",
                    "shot_outcome": None,
                }
            )
        else:
            filas.append(
                {
                    "tipo": "Shot",
                    "x": x,
                    "y": y,
                    "fin_x": None,
                    "fin_y": None,
                    "pass_outcome": None,
                    "shot_outcome": "Goal" if TAG_GOL in etiquetas else None,
                }
            )
    if fuera:
        registro.warning("xT: %d eventos de Wyscout con posiciones fuera del campo", fuera)
    eventos = pd.DataFrame(
        filas,
        columns=["tipo", "x", "y", "fin_x", "fin_y", "pass_outcome", "shot_outcome"],
    )
    return ESQUEMA_WYSCOUT.validate(eventos)


def ficheros(carpeta, ligas=LIGAS):
    """Los `events_<liga>.json` que hay en `carpeta`; vacío si falta alguno."""
    rutas = [Path(carpeta) / f"events_{liga}.json" for liga in ligas]
    faltan = [ruta.name for ruta in rutas if not ruta.exists()]
    if faltan:
        registro.warning("Faltan ficheros de Wyscout en %s: %s", carpeta, ", ".join(faltan))
        return []
    return rutas


def entrenar_rejilla(rutas):
    """Rejilla de xT (COLUMNAS, FILAS) y un resumen, con los eventos de `rutas`.

    Lee los ficheros de uno en uno. El resumen dice cuántos pases, tiros y goles se
    han usado.
    """
    resumen = {"pases": 0, "tiros": 0, "goles": 0}

    def lotes():
        for ruta in rutas:
            registros = json.loads(Path(ruta).read_text(encoding="utf-8"))
            eventos = eventos_wyscout(registros)
            del registros
            resumen["pases"] += int((eventos["tipo"] == "Pass").sum())
            resumen["tiros"] += int((eventos["tipo"] == "Shot").sum())
            resumen["goles"] += int((eventos["shot_outcome"] == "Goal").sum())
            registro.info("xT: %s leído (%d eventos útiles)", Path(ruta).name, len(eventos))
            yield eventos

    return rejilla_de_lotes(lotes()), resumen
