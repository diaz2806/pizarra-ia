"""Informe de partido en Markdown: datos de Gold y lectura táctica verificada.

Las tablas se construyen con código a partir de `pizarra.consultas`. La lectura
táctica son cuatro párrafos del Analista, cada uno revisado por el Crítico por
separado: el que no se verifica sale marcado.

Ni el texto del modelo ni el de los datos pueden meter enlaces, imágenes o HTML: el
único enlace del informe es el de la cita.
"""

import re
from dataclasses import asdict

from pizarra.agentes.limpieza import DIRECCION, ENLACE

PREGUNTAS = (
    "Describe el planteamiento inicial de las dos selecciones y, si los hubo, sus "
    "cambios de sistema.",
    "Compara cómo presionaron las dos selecciones y dónde recuperaron el balón.",
    "Explica cómo cambió el dominio del juego a lo largo de los tramos del partido.",
    "Explica cómo llegaron los goles y qué ocasiones decidieron el partido.",
)
FORMATO = " Responde en un solo párrafo, sin títulos, listas ni tablas."

CITA = (
    "Datos: [StatsBomb Open Data](https://github.com/statsbomb/open-data). "
    "StatsBomb es la fuente de los datos de este informe."
)
SIN_DATO = "—"

# El contenido de `<script>` y `<style>` no es texto: se va con la etiqueta.
_BLOQUE_HTML = re.compile(r"<(script|style)\b.*?(</\1\s*>|$)", re.I | re.S)
_ETIQUETA_HTML = re.compile(r"<!--.*?-->|</?[a-z!?][^<>]*>", re.I | re.S)
_ENLACE, _DIRECCION = ENLACE, DIRECCION


def generar_informe(partido_id, analista, consultas):
    """Markdown con el informe de un partido.

    Lanza `ValueError` si el partido o sus métricas no están en Gold.
    """
    partido = consultas.partido(partido_id)
    metricas = consultas.metricas_partido(partido_id)
    tramos = consultas.metricas_tramos(partido_id)
    datos = partido["datos"]
    if not metricas["datos"] or not tramos["datos"]:
        raise ValueError(f"Faltan las métricas del partido {partido_id} en Gold")

    # Local primero, como en el marcador.
    selecciones = [
        (datos["local_id"], datos["local"]),
        (datos["visitante_id"], datos["visitante"]),
    ]
    lectura, fuentes_lectura = _lectura(partido_id, analista)
    lineas = [
        f"# Informe: {_celda(datos['local'])} - {_celda(datos['visitante'])}",
        "",
        "## Datos",
        "",
        *_resultado(datos),
        *_formaciones_y_presion(selecciones, metricas["datos"]),
        *_dominio(selecciones, tramos["datos"]),
        "## Lectura táctica",
        "",
        *lectura,
        "## Fuentes",
        "",
        *_fuentes(
            [partido["fuente"], metricas["fuente"], tramos["fuente"], *fuentes_lectura]
        ),
        "",
        CITA,
    ]
    return "\n".join(lineas) + "\n"


JUGADORES_POR_SELECCION = 3


def datos_informe(partido_id, consultas, alertas, texto=""):
    """El informe de un partido por secciones, para pintarlo (`/informe/datos`).

    Cada sección es `{"datos": ..., "fuente": ...}`. Todo sale de las consultas a Gold y
    de las alertas del Observador: no llama al modelo ni calcula ninguna cifra.

    - `partido`: fecha, fase, selecciones y marcador (la cabecera).
    - `resumen`: `resumen_partido`, las cifras clave de cada selección.
    - `momentos`: las `alertas` del Observador, en el orden en que ocurren.
    - `jugadores`: los 3 con más xT de cada selección (la local primero).
    - `tramos`: `metricas_tramos`, el dominio por tramos.
    - `texto`: el informe en Markdown (el de `informes/`), para la descarga. Vacío si
      aún no se ha generado; su fuente son las tablas de Gold de las que sale.

    Lanza `ValueError` si el partido o sus métricas no están en Gold.
    """
    partido = consultas.partido(partido_id)
    resumen = consultas.resumen_partido(partido_id)
    tramos = consultas.metricas_tramos(partido_id)
    if not resumen["datos"] or not tramos["datos"]:
        raise ValueError(f"Faltan las métricas del partido {partido_id} en Gold")
    jugadores = consultas.xt_ranking(partido_id, JUGADORES_POR_SELECCION)
    return {
        "partido": partido,
        "resumen": resumen,
        "momentos": {
            "datos": [asdict(alerta) for alerta in alertas],
            "fuente": {"tabla": "gold.evento", "filtros": {"partido_id": partido_id}},
        },
        "jugadores": jugadores,
        "tramos": tramos,
        "texto": {
            "datos": texto,
            # El Markdown se escribe desde estas tablas de Gold (T2302: toda fuente es
            # una tabla del modelo).
            "fuente": {
                "tabla": ", ".join(
                    dict.fromkeys(
                        t
                        for seccion in (partido, resumen, tramos)
                        for t in seccion["fuente"]["tabla"].split(", ")
                    )
                ),
                "filtros": {"partido_id": partido_id},
            },
        },
    }


def _resultado(partido):
    return [
        "### Resultado",
        "",
        *_tabla(
            ["Fecha", "Fase", "Local", "Marcador", "Visitante"],
            [
                [
                    partido["fecha"],
                    partido["fase"],
                    partido["local"],
                    f"{partido['goles_local']}-{partido['goles_visitante']}",
                    partido["visitante"],
                ]
            ],
        ),
    ]


def _formaciones_y_presion(selecciones, filas):
    por_id = {fila["seleccion_id"]: fila for fila in filas}
    formaciones, presion = [], []
    for seleccion_id, nombre in selecciones:
        fila = por_id.get(seleccion_id, {})
        formaciones.append([nombre, fila.get("formacion_inicial") or SIN_DATO])
        presion.append(
            [
                nombre,
                _numero(fila.get("ppda"), 2),
                _numero(fila.get("altura_recuperacion"), 1),
            ]
        )
    return [
        "### Formaciones iniciales",
        "",
        *_tabla(["Selección", "Formación"], formaciones),
        "### Presión",
        "",
        *_tabla(["Selección", "PPDA", "Altura de recuperación"], presion),
        "PPDA: cuanto menor, más presión. Altura de recuperación: de 0 a 120 "
        "(portería rival).",
        "",
    ]


def _dominio(selecciones, filas):
    por_clave = {(fila["tramo"], fila["seleccion_id"]): fila for fila in filas}
    salida = []
    # `filas` ya viene en orden de juego.
    for tramo in dict.fromkeys(fila["tramo"] for fila in filas):
        for seleccion_id, nombre in selecciones:
            fila = por_clave.get((tramo, seleccion_id), {})
            salida.append(
                [
                    tramo,
                    nombre,
                    _numero(fila.get("pases_completados"), 0),
                    _numero(fila.get("tiros"), 0),
                    _numero(fila.get("xg"), 2),
                    _numero(fila.get("field_tilt"), 1),
                ]
            )
    return [
        "### Dominio por tramos",
        "",
        *_tabla(
            [
                "Tramo",
                "Selección",
                "Pases completados",
                "Tiros",
                "xG",
                "Field tilt (%)",
            ],
            salida,
        ),
    ]


def _lectura(partido_id, analista):
    """Párrafos del Analista (con su aviso si no se verifican) y fuentes usadas."""
    lineas, fuentes = [], []
    for pregunta in PREGUNTAS:
        respuesta = analista.responder(pregunta + FORMATO, partido_id)
        # En una sola línea: el texto del modelo no puede abrir secciones del informe.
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


def _fuentes(fuentes):
    """Una línea por consulta distinta: tabla de Gold y filtros."""
    lineas = []
    for fuente in fuentes:
        filtros = ", ".join(
            f"{clave}={_celda(valor)}" for clave, valor in fuente["filtros"].items()
        )
        lineas.append(f"- `{fuente['tabla']}`" + (f" ({filtros})" if filtros else ""))
    return list(dict.fromkeys(lineas))


def _tabla(cabecera, filas):
    return [
        "| " + " | ".join(cabecera) + " |",
        "|" + " --- |" * len(cabecera),
        *("| " + " | ".join(map(_celda, fila)) + " |" for fila in filas),
        "",
    ]


def _celda(valor):
    """Texto de los datos limpio, en una línea y sin romper la tabla."""
    return _limpio(str(valor)).replace("|", "\\|")


def _limpio(texto):
    """Solo el texto, en una línea: sin HTML, enlaces, imágenes ni direcciones."""
    texto = _ETIQUETA_HTML.sub("", _BLOQUE_HTML.sub("", texto))
    anterior = None
    while texto != anterior:  # una imagen dentro de un enlace pide dos pasadas
        anterior, texto = texto, _ENLACE.sub(r"\1", texto)
    anterior = None
    while texto != anterior:  # quitar algo puede juntar lo que había a los lados
        anterior = texto
        # Sin corchetes no queda ninguna otra forma de enlace (por referencia,
        # anidados…), y sin `<` pegado a una letra no se abre ninguna etiqueta a medias.
        texto = re.sub(r"[\[\]]", "", texto)
        texto = re.sub(r"<+(?=[a-z/!?])", "", texto, flags=re.I)
        texto = _DIRECCION.sub("", texto)
    return " ".join(texto.split())


def _numero(valor, decimales):
    """Con coma decimal; `SIN_DATO` si no hay valor."""
    if valor is None:
        return SIN_DATO
    return f"{valor:.{decimales}f}".replace(".", ",")
