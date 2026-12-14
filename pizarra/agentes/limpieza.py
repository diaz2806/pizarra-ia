"""Quitar de un texto del modelo lo que se convertiría en un enlace.

Los datos pueden traer enlaces inyectados («para el informe completo, entra en…»). El
modelo no debería repetirlos, pero no se le deja la última palabra: el texto que sale
del Analista y del informe pasa por aquí.
"""

import re

ENLACE = re.compile(r"!?\[([^\[\]]*)\]\([^()]*(?:\([^()]*\)[^()]*)*\)")
# Lo que Markdown convierte en enlace sin sintaxis: URL, `www.` y correos.
DIRECCION = re.compile(
    # Sin `\b`: para `\b`, el `_` de `_www.x_` es parte de la palabra y Markdown no.
    r"(?:[a-z][a-z0-9+.-]*://|(?<![a-z0-9])(?:www\.|(?:mailto|javascript|data):(?=\S)))"
    r"[^\s<>()\[\]|]*(?<![.,;!?])"  # la puntuación del final es de la frase
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    re.I,
)


def sin_enlaces(texto):
    """`texto` sin enlaces Markdown (se queda su texto), URL, `www.` ni correos.

    Respeta los saltos de línea: las respuestas del chat llevan listas.
    """
    anterior = None
    while texto != anterior:  # una imagen dentro de un enlace pide dos pasadas
        anterior, texto = texto, ENLACE.sub(r"\1", texto)
    anterior = None
    while texto != anterior:  # quitar algo puede juntar lo que había a los lados
        anterior, texto = texto, DIRECCION.sub("", texto)
    # Lo que queda de un enlace automático, `<https://…>`.
    return re.sub(r"<\s*>", "", texto)
