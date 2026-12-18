"""Embebedor de pruebas: bolsa de palabras con hash, sin red ni Ollama.

Dos textos que comparten palabras tienen vectores parecidos, que es lo que necesitan
los tests del RAG.
"""

import hashlib
import re
import unicodedata

DIMENSION = 64


def _palabras(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto.casefold())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.findall(r"[a-z]{3,}", sin_tildes)


class EmbebedorFalso:
    modelo = "falso"

    def __init__(self):
        self.llamadas = 0

    def vectores(self, textos, consulta=False):
        self.llamadas += 1
        resultado = []
        for texto in textos:
            vector = [0.0] * DIMENSION
            for palabra in _palabras(texto):
                vector[int(hashlib.md5(palabra.encode()).hexdigest(), 16) % DIMENSION] += 1
            resultado.append(vector)
        return resultado
