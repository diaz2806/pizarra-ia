"""«Preparar rival»: la ficha de una selección con sus patrones, en Markdown.

Todo lo que se cuenta se calcula en código a partir de `pizarra.consultas` y reutiliza
las piezas del informe de selección (`_buscar`, `_media`). El Analista solo redacta las
recomendaciones sobre esos datos y el Crítico las revisa: una recomendación sin cifra,
o con una cifra que no está en los datos, no entra en la ficha (se avisa debajo).

Cómo se calcula cada sección (sobre los partidos de la selección con métricas en Gold):
- Formación habitual: la formación inicial más usada (a igualdad, la más reciente).
- Altura de presión: media simple del PPDA (cuanto menor, más presión) y de la altura
  de recuperación de los partidos.
- Tramos en que baja: media, por tramo, del field tilt de la selección en sus partidos.
  Baja en el tramo de menor media.
- Cómo se le hace daño: el tramo en que los rivales generan más xG por partido
  (media de la suma de xG de las demás selecciones en ese tramo) y el tramo de menor
  field tilt, más las recomendaciones del Analista, cada una con su cifra.
"""

import re
from collections import Counter

from pizarra.agentes import critico
from pizarra.agentes.informe import (
    CITA,
    SIN_DATO,
    _celda,
    _fuentes,
    _limpio,
    _numero,
    _tabla,
)
from pizarra.agentes.informe_seleccion import _buscar, _media
from pizarra.consultas import ORDEN_TRAMOS
from pizarra.torneos import torneo

PETICION = (
    "Eres un entrenador que prepara el partido contra la selección {nombre} en la "
    "{torneo}, con los datos que ya tienes de sus partidos (formación habitual, PPDA, "
    "altura de recuperación y, por tramo, field tilt, xG a favor y xG encajado). "
    "Escribe de dos a cuatro recomendaciones para hacerle daño. Cada una va en su "
    "propia línea, empieza por «- » y cita entre paréntesis la cifra de los datos que "
    "la respalda. No uses ninguna cifra que no esté en los datos."
)
TABLA_FUENTE = "gold.metrica_partido, gold.metrica_tramo"


def preparar_rival(seleccion, analista, consultas, origen="euro2024"):
    """Markdown con la ficha de un rival (nombre o id de la selección en Gold) en `origen`.

    Lanza `ValueError` si la selección no existe, no ha jugado o no tiene métricas.
    """
    listado = (
        consultas.listar_partidos()
        if origen == "euro2024"
        else consultas.listar_partidos(origen=origen)
    )
    ident, nombre = _buscar(seleccion, listado["datos"])
    propios = [
        fila
        for fila in listado["datos"]
        if ident in (fila["local_id"], fila["visitante_id"])
    ]
    if not propios:
        raise ValueError(f"La selección {seleccion!r} no tiene partidos en Gold")

    fuentes = [{**listado["fuente"], "filtros": {"seleccion_id": ident}}]
    partidos = []  # de {"formacion", "ppda", "altura", "tramos": {tramo: {...}}}
    for partido in propios:
        de_partido = consultas.metricas_partido(partido["id"], ident)
        de_tramos = consultas.metricas_tramos(partido["id"])  # las dos selecciones
        if not de_partido["datos"]:
            continue
        fuentes += [de_partido["fuente"], de_tramos["fuente"]]
        metrica = de_partido["datos"][0]
        partidos.append(
            {
                "formacion": metrica["formacion_inicial"],
                "ppda": metrica["ppda"],
                "altura": metrica["altura_recuperacion"],
                "tramos": _por_tramo(de_tramos["datos"], nombre),
            }
        )
    if not partidos:
        raise ValueError(f"Faltan las métricas de {nombre} en Gold")

    ficha = _ficha(nombre, ident, partidos)
    hecho = {
        "datos": ficha,
        "fuente": {"tabla": TABLA_FUENTE, "filtros": {"seleccion_id": ident}},
    }
    recomendaciones, rechazadas, fuentes_analista = _recomendaciones(
        nombre, analista, hecho, torneo(origen).nombre
    )
    lineas = [
        f"# Preparar rival: {_celda(nombre)}",
        "",
        f"Sobre {ficha['partidos']} partido(s) de {_celda(nombre)} con métricas en Gold.",
        "",
        "## Formación habitual",
        "",
        *_formacion(ficha),
        "## Altura de presión",
        "",
        *_presion(ficha),
        "## Tramos en que baja",
        "",
        *_tramos(ficha),
        "## Cómo se le hace daño",
        "",
        *_puntos_debiles(ficha),
        *recomendaciones,
        *rechazadas,
        "## Fuentes",
        "",
        *_fuentes(fuentes + fuentes_analista),
        "",
        CITA,
    ]
    return "\n".join(lineas) + "\n"


def _por_tramo(filas, nombre):
    """Por tramo: field tilt y xG de la selección, y el xG que le generan los rivales."""
    tramos = {}
    for fila in filas:
        dato = tramos.setdefault(
            fila["tramo"], {"field_tilt": None, "xg": 0.0, "xg_encajado": 0.0}
        )
        if fila["seleccion"] == nombre:
            dato["field_tilt"] = fila["field_tilt"]
            dato["xg"] += fila["xg"]
        else:
            dato["xg_encajado"] += fila["xg"]
    return tramos


def _ficha(nombre, ident, partidos):
    """Todas las cifras de la ficha: es el hecho que respalda al Crítico."""
    usos = Counter(p["formacion"] for p in partidos)
    mayor = max(usos.values())
    # A igualdad, la más reciente: los partidos vienen por fecha.
    habitual = next(
        p["formacion"] for p in reversed(partidos) if usos[p["formacion"]] == mayor
    )
    tramos = []
    for tramo in ORDEN_TRAMOS:
        datos = [p["tramos"][tramo] for p in partidos if tramo in p["tramos"]]
        if not datos:
            continue
        tramos.append(
            {
                "tramo": tramo,
                "field_tilt_medio": _media([d["field_tilt"] for d in datos]),
                "xg_medio": _media([d["xg"] for d in datos]),
                "xg_encajado_medio": _media([d["xg_encajado"] for d in datos]),
            }
        )
    con_tilt = [t for t in tramos if t["field_tilt_medio"] is not None]
    mas_bajo = min(con_tilt, key=lambda t: t["field_tilt_medio"], default=None)
    mas_dano = max(tramos, key=lambda t: t["xg_encajado_medio"], default=None)
    return {
        "seleccion": nombre,
        "seleccion_id": ident,
        "partidos": len(partidos),
        "formacion": habitual,
        "partidos_formacion": usos[habitual],
        "ppda_medio": _media([p["ppda"] for p in partidos]),
        "altura_recuperacion_media": _media([p["altura"] for p in partidos]),
        "field_tilt_medio": _media([t["field_tilt_medio"] for t in tramos]),
        "tramo_field_tilt_mas_bajo": mas_bajo and mas_bajo["tramo"],
        "field_tilt_mas_bajo": mas_bajo and mas_bajo["field_tilt_medio"],
        "tramo_xg_encajado_mas_alto": mas_dano and mas_dano["tramo"],
        "xg_encajado_mas_alto": mas_dano and mas_dano["xg_encajado_medio"],
        "tramos": tramos,
    }


def _formacion(ficha):
    return [
        f"{_celda(ficha['formacion'])}, en {ficha['partidos_formacion']} de "
        f"{ficha['partidos']} partido(s).",
        "",
    ]


def _presion(ficha):
    return [
        *_tabla(
            ["PPDA medio", "Altura de recuperación media"],
            [
                [
                    _numero(ficha["ppda_medio"], 2),
                    _numero(ficha["altura_recuperacion_media"], 1),
                ]
            ],
        ),
        "PPDA: cuanto menor, más presión. Altura de recuperación: dónde recupera el "
        "balón (más alta, más cerca de la portería rival).",
        "",
    ]


def _tramos(ficha):
    lineas = _tabla(
        ["Tramo", "Field tilt medio (%)", "xG medio", "xG encajado medio"],
        [
            [
                t["tramo"],
                _numero(t["field_tilt_medio"], 1),
                _numero(t["xg_medio"], 2),
                _numero(t["xg_encajado_medio"], 2),
            ]
            for t in ficha["tramos"]
        ]
        or [[SIN_DATO] * 4],
    )
    if ficha["tramo_field_tilt_mas_bajo"] is not None:
        lineas += [
            f"Baja en el tramo {_celda(ficha['tramo_field_tilt_mas_bajo'])}, con un "
            f"field tilt medio de {_numero(ficha['field_tilt_mas_bajo'], 1)} % "
            f"(media de todos los tramos: {_numero(ficha['field_tilt_medio'], 1)} %).",
            "",
        ]
    return lineas


def _puntos_debiles(ficha):
    if ficha["tramo_xg_encajado_mas_alto"] is None:
        return []
    return [
        f"- Los rivales generan más peligro en el tramo "
        f"{_celda(ficha['tramo_xg_encajado_mas_alto'])}: "
        f"{_numero(ficha['xg_encajado_mas_alto'], 2)} xG por partido.",
        "",
    ]


def _recomendaciones(nombre, analista, hecho, torneo="Euro 2024"):
    """Líneas de recomendaciones aceptadas, avisos de las rechazadas y fuentes."""
    # El hecho se copia: el Analista puede añadir los de sus consultas.
    respuesta = analista._analizar(
        PETICION.format(nombre=_celda(nombre), torneo=torneo), [hecho]
    )
    sin_respaldo = respuesta.veredicto.cifras_sin_respaldo
    aceptadas, rechazadas = [], []
    for linea in respuesta.texto.splitlines():
        texto = _limpio(linea).lstrip("#-*• ").strip()
        if not texto:
            continue
        if not re.search(r"\d", texto):
            rechazadas.append((texto, "no cita ninguna cifra"))
        elif any(cifra in texto for cifra in sin_respaldo):
            malas = ", ".join(c for c in sin_respaldo if c in texto)
            rechazadas.append((texto, f"el Crítico no encuentra en los datos: {malas}"))
        else:
            aceptadas.append(texto)
    lineas = [f"- {texto}" for texto in aceptadas]
    if lineas:
        lineas.append("")
    avisos = [
        f"> ⚠️ **Recomendación rechazada** ({motivo}): {texto}"
        for texto, motivo in rechazadas
    ]
    if avisos:
        avisos.append("")
    return lineas, avisos, respuesta.fuentes
