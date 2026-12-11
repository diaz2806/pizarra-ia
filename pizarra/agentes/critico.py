"""Crítico: comprueba que cada cifra de un texto está en los hechos. Sin LLM.

Los hechos son respuestas de `pizarra.consultas` (`datos` y `fuente`). Solo se miran
los números: no se comprueba a quién o a qué los atribuye el texto, ni las cifras
escritas con letras, ni se hacen sumas o recuentos sobre los datos.

Una cifra está respaldada si algún valor de `datos`, redondeado a sus decimales,
la da (5,675 respalda 5,7 y 6). Las formaciones (`4-2-3-1`) se comparan enteras.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

# El guion y los tipográficos que un LLM puede escribir en su lugar.
GUION = "[-‐‑‒–—−]"

# Una formación, o un número con decimales (coma o punto), `%` o `'` de minuto.
CIFRA = re.compile(
    rf"(?P<formacion>(?<![\d.,])(?<!\d{GUION})\d(?:{GUION}\d){{2,4}}"
    rf"(?!{GUION}?\d|[.,]\d))"
    r"|(?P<numero>\d+(?:[.,]\d+)?)(?:\s?%|['’′])?"
)

# Claves cuyo texto contiene cifras. El resto del texto de los datos no respalda nada.
TEXTOS_CON_CIFRAS = {"tramo", "fecha", "fase"}

# De un evento (filas con `indice`) no se citan, y son tantos valores distintos que
# respaldarían casi cualquier cifra inventada.
SOLO_TECNICAS_EN_EVENTOS = {"segundo", "x", "y", "fin_x", "fin_y", "fin_z"}


@dataclass
class Veredicto:
    """Resultado de revisar un texto. Las cifras van tal como están escritas."""

    ok: bool
    cifras_sin_respaldo: list  # de str
    cifras_respaldadas: list  # de {"cifra": str, "fuente": dict}


def verificar(texto, hechos):
    """Revisa las cifras de `texto` contra `hechos`, la lista de respuestas usadas."""
    numeros, formaciones = [], []  # (valor, fuente)
    for hecho in hechos:
        for clave, valor in _valores(hecho["datos"]):
            if isinstance(valor, (int, float)):
                numeros.append((Decimal(str(valor)), hecho["fuente"]))
            elif clave in ("formacion_inicial", "formacion"):
                formaciones.append((valor, hecho["fuente"]))
            elif clave in TEXTOS_CON_CIFRAS:
                numeros.extend(
                    (Decimal(n), hecho["fuente"]) for n in re.findall(r"\d+", valor)
                )

    sin_respaldo, respaldadas = [], []
    for encontrada in CIFRA.finditer(texto):
        cifra = encontrada.group()
        if encontrada["formacion"]:
            escrita = re.sub(GUION, "-", cifra)
            fuente = next((f for valor, f in formaciones if valor == escrita), None)
        else:
            fuente = _fuente_de(encontrada["numero"], numeros)
        if fuente is None:
            sin_respaldo.append(cifra)
        else:
            respaldadas.append({"cifra": cifra, "fuente": fuente})
    return Veredicto(not sin_respaldo, sin_respaldo, respaldadas)


def _valores(datos, clave=None):
    """Pares (clave, valor) de las hojas de `datos`, sin identificadores."""
    if isinstance(datos, dict):
        for nombre, valor in datos.items():
            if nombre in ("id", "indice") or nombre.endswith("_id"):
                continue
            if "indice" in datos and nombre in SOLO_TECNICAS_EN_EVENTOS:
                continue
            yield from _valores(valor, nombre)
    elif isinstance(datos, list):
        for elemento in datos:
            yield from _valores(elemento, clave)
    elif datos is not None and not isinstance(datos, bool):
        yield clave, datos


def _fuente_de(numero, numeros):
    """Fuente del valor más cercano a `numero` dentro del redondeo, o `None`."""
    cifra = Decimal(numero.replace(",", "."))
    # Media unidad del último decimal escrito: 0,05 para «5,7».
    margen = Decimal(5).scaleb(cifra.as_tuple().exponent - 1)
    cercanos = [
        (abs(valor - cifra), fuente)
        for valor, fuente in numeros
        if abs(valor - cifra) <= margen
    ]
    return min(cercanos, key=lambda par: par[0])[1] if cercanos else None
