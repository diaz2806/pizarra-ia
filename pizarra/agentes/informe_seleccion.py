"""Informe de selección en Markdown: el recorrido de una selección en la Euro 2024.

Las tablas y las medias se calculan en código a partir de `pizarra.consultas` (sin
métodos nuevos: se agrega aquí). La lectura son dos párrafos del Analista, cada uno
revisado por el Crítico contra esos mismos datos: el que no se verifica sale marcado.

Cómo se cuenta el recorrido:
- Partidos: todos los de la selección en Gold, por fecha. Resultado: G (ganó), E (empató)
  o P (perdió) según el marcador; la tanda de penaltis no se tiene en cuenta.
- Formaciones: la formación inicial de cada partido, ordenadas por usos.
- PPDA medio: media simple de los PPDA de los partidos que tienen métrica.
- Field tilt medio: media simple, por partido, de la media de sus tramos; después media
  de los partidos.
"""

from collections import Counter

from pizarra.agentes.informe import (
    CITA,
    FORMATO,
    SIN_DATO,
    _celda,
    _fuentes,
    _limpio,
    _numero,
    _tabla,
)

PREGUNTAS = (
    "Resume el recorrido de la selección en el torneo: resultados y evolución de sus "
    "formaciones.",
    "Explica cómo presionó y cuánto dominó el juego la selección, apoyándote en sus "
    "medias de PPDA y field tilt.",
)

RESULTADOS = {"G": "Victoria", "E": "Empate", "P": "Derrota"}


def generar_informe_seleccion(seleccion, analista, consultas, origen="euro2024"):
    """Markdown con el informe de una selección (nombre o id en Gold) en el torneo `origen`.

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

    filas, hechos = [], []
    fuentes = [{**listado["fuente"], "filtros": {"seleccion_id": ident}}]
    for partido in propios:
        fila, usadas = _fila_partido(partido, ident, consultas)
        filas.append(fila)
        hechos += usadas
        fuentes += [hecho["fuente"] for hecho in usadas]
    if all(fila["ppda"] is None and fila["field_tilt"] is None for fila in filas):
        raise ValueError(f"Faltan las métricas de {nombre} en Gold")

    medias = {
        "seleccion": nombre,
        "seleccion_id": ident,
        "partidos": len(filas),
        "ppda_medio": _media([f["ppda"] for f in filas]),
        "field_tilt_medio": _media([f["field_tilt"] for f in filas]),
        "ganados": sum(f["resultado"] == "G" for f in filas),
        "empatados": sum(f["resultado"] == "E" for f in filas),
        "perdidos": sum(f["resultado"] == "P" for f in filas),
    }
    hechos.append(
        {
            "datos": medias,
            "fuente": {
                "tabla": "gold.metrica_partido, gold.metrica_tramo",
                "filtros": {"seleccion_id": ident},
            },
        }
    )
    hechos.append({"datos": [_hecho_partido(f, ident, nombre) for f in filas],
                   "fuente": fuentes[0]})
    lectura, fuentes_lectura = _lectura(nombre, analista, hechos)
    lineas = [
        f"# Informe de selección: {_celda(nombre)}",
        "",
        "## Datos",
        "",
        *_recorrido(filas),
        *_formaciones(filas),
        *_medias(medias),
        "## Lectura táctica",
        "",
        *lectura,
        "## Fuentes",
        "",
        *_fuentes(fuentes + fuentes_lectura),
        "",
        CITA,
    ]
    return "\n".join(lineas) + "\n"


def _buscar(seleccion, partidos):
    """(id, nombre) de la selección pedida por id o por nombre."""
    texto = str(seleccion).strip()
    for fila in partidos:
        for ident, nombre in (
            (fila["local_id"], fila["local"]),
            (fila["visitante_id"], fila["visitante"]),
        ):
            if texto.isdecimal() and int(texto) == ident:
                return ident, nombre
            if texto.lower() == nombre.lower():
                return ident, nombre
    raise ValueError(f"No existe la selección {seleccion!r}")


def _fila_partido(partido, ident, consultas):
    """Fila de la tabla y respuestas de Gold que la respaldan."""
    es_local = partido["local_id"] == ident
    favor, contra = (
        (partido["goles_local"], partido["goles_visitante"])
        if es_local
        else (partido["goles_visitante"], partido["goles_local"])
    )
    de_partido = consultas.metricas_partido(partido["id"], ident)
    de_tramos = consultas.metricas_tramos(partido["id"], ident)
    usadas = [hecho for hecho in (de_partido, de_tramos) if hecho["datos"]]
    metrica = de_partido["datos"][0] if de_partido["datos"] else {}
    tilts = [t["field_tilt"] for t in de_tramos["datos"]]
    resultado = "G" if favor > contra else "P" if favor < contra else "E"
    return {
        "partido_id": partido["id"],
        "fecha": partido["fecha"],
        "fase": partido["fase"],
        "rival": partido["visitante"] if es_local else partido["local"],
        "condicion": "Local" if es_local else "Visitante",
        "favor": favor,
        "contra": contra,
        "resultado": resultado,
        "formacion": metrica.get("formacion_inicial"),
        "ppda": metrica.get("ppda"),
        "field_tilt": _media(tilts),
    }, usadas


def _hecho_partido(fila, ident, nombre):
    return {
        "seleccion": nombre,
        "seleccion_id": ident,
        "goles_favor": fila["favor"],
        "goles_contra": fila["contra"],
    }


def _media(valores):
    valores = [v for v in valores if v is not None]
    return sum(valores) / len(valores) if valores else None


def _recorrido(filas):
    return [
        "### Partidos",
        "",
        *_tabla(
            [
                "Fecha",
                "Fase",
                "Rival",
                "Marcador",
                "Resultado",
                "Formación",
                "PPDA",
                "Field tilt (%)",
            ],
            [
                [
                    f["fecha"],
                    f["fase"],
                    f["rival"],
                    f"{f['favor']}-{f['contra']}",
                    RESULTADOS[f["resultado"]],
                    f["formacion"] or SIN_DATO,
                    _numero(f["ppda"], 2),
                    _numero(f["field_tilt"], 1),
                ]
                for f in filas
            ],
        ),
        "Marcador desde el punto de vista de la selección. PPDA: cuanto menor, más "
        "presión. Field tilt de cada partido: media de sus tramos.",
        "",
    ]


def _formaciones(filas):
    usos = Counter(f["formacion"] for f in filas if f["formacion"])
    return [
        "### Formaciones usadas",
        "",
        *_tabla(
            ["Formación", "Partidos"],
            [[formacion, str(n)] for formacion, n in usos.most_common()]
            or [[SIN_DATO, SIN_DATO]],
        ),
    ]


def _medias(medias):
    return [
        "### Medias",
        "",
        *_tabla(
            ["Partidos", "Ganados", "Empatados", "Perdidos", "PPDA medio",
             "Field tilt medio (%)"],
            [
                [
                    str(medias["partidos"]),
                    str(medias["ganados"]),
                    str(medias["empatados"]),
                    str(medias["perdidos"]),
                    _numero(medias["ppda_medio"], 2),
                    _numero(medias["field_tilt_medio"], 1),
                ]
            ],
        ),
    ]


def _lectura(nombre, analista, hechos):
    """Párrafos del Analista (con su aviso si no se verifican) y fuentes usadas."""
    lineas, fuentes = [], []
    for pregunta in PREGUNTAS:
        peticion = (
            f"Pregunta sobre la selección {_celda(nombre)} en la Euro 2024, con los "
            f"datos que ya tienes de todos sus partidos:\n{pregunta}{FORMATO}"
        )
        # Los hechos se copian: el Analista puede añadir los de sus consultas.
        respuesta = analista._analizar(peticion, list(hechos))
        lineas += [_limpio(respuesta.texto).lstrip("# "), ""]
        if not respuesta.verificada:
            sin_respaldo = ", ".join(respuesta.veredicto.cifras_sin_respaldo)
            motivo = (
                f"el Crítico no encuentra en los datos estas cifras: {sin_respaldo}"
                if sin_respaldo
                else "el Analista no ha podido redactarlo"
            )
            lineas += [f"> ⚠️ **Párrafo no verificado**: {motivo}.", ""]
        fuentes += respuesta.fuentes
    return lineas, fuentes
