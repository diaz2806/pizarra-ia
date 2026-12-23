"""Respuestas del Analista guardadas, para no repetir lo que ya se ha preguntado.

Los partidos son históricos: la misma pregunta al mismo modelo sobre el mismo partido
tiene la misma respuesta verificada. Se guarda solo lo que el Crítico ha dado por
bueno, en `informes/respuestas/<partido>.json`, con el modelo que lo escribió: si
cambia el modelo, no se usa. Para empezar de cero basta con borrar el fichero.

Las preguntas propuestas de la app están en `app/src/componentes/Pregunta/
propuestas.json`; `scripts/precalentar.py` las responde de antemano.
"""

import json
import logging
import re
import tempfile
import time
import unicodedata
from dataclasses import asdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PROPUESTAS = RAIZ / "app" / "src" / "componentes" / "Pregunta" / "propuestas.json"

registro = logging.getLogger(__name__)


def clave(pregunta):
    """La pregunta sin mayúsculas, tildes, signos ni espacios de más.

    «¿Cómo presionó cada selección?» y «como presiono cada seleccion» son la misma.
    """
    sin_tildes = unicodedata.normalize("NFKD", pregunta.lower())
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s-]", " ", sin_tildes).split())


def propuestas():
    """Las preguntas propuestas de la app, las mismas para todos los partidos."""
    return json.loads(PROPUESTAS.read_text(encoding="utf-8"))


class Respuestas:
    """Respuestas verificadas de cada partido, en `carpeta/<partido>.json`."""

    def __init__(self, carpeta):
        self._carpeta = Path(carpeta)

    def buscar(self, partido_id, pregunta, modelo):
        """La respuesta guardada (un dict) o `None`."""
        guardada = self._leer(partido_id).get(clave(pregunta))
        if guardada and guardada.get("modelo") == modelo:
            return guardada
        return None

    def guardar(self, partido_id, pregunta, respuesta):
        """Guarda `respuesta` (un dict) si está verificada. Un fallo no la pierde."""
        if not respuesta.get("verificada"):
            return
        todas = self._leer(partido_id)
        todas[clave(pregunta)] = respuesta
        ruta = self._ruta(partido_id)
        temporal = None
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=ruta.parent, suffix=".tmp", delete=False
            ) as fichero:
                temporal = Path(fichero.name)
                json.dump(todas, fichero, ensure_ascii=False, indent=2)
            temporal.replace(ruta)
        except OSError:
            registro.exception("No se ha podido guardar la respuesta en %s", ruta)
            if temporal is not None:
                temporal.unlink(missing_ok=True)

    def olvidar(self, partido_id):
        """Borra lo guardado de un partido (al borrar uno subido, cuyo id se puede reutilizar)."""
        self._ruta(partido_id).unlink(missing_ok=True)

    def _ruta(self, partido_id):
        return self._carpeta / f"{int(partido_id)}.json"

    def _leer(self, partido_id):
        ruta = self._ruta(partido_id)
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            registro.exception("No se ha podido leer %s; se ignora", ruta)
            return {}


def precalentar(partido_id, analista, guardadas, preguntas, escribir=print):
    """Responde y guarda cada pregunta que falte. Devuelve cuántas quedan verificadas."""
    modelo = analista.modelo
    verificadas = 0
    for numero, pregunta in enumerate(preguntas, 1):
        if guardadas.buscar(partido_id, pregunta, modelo) is not None:
            escribir(f"[{numero}/{len(preguntas)}] ya guardada: {pregunta}")
            verificadas += 1
            continue
        inicio = time.perf_counter()
        respuesta = asdict(analista.responder(pregunta, partido_id))
        guardadas.guardar(partido_id, pregunta, respuesta)
        estado = "verificada" if respuesta["verificada"] else "sin verificar, no se guarda"
        verificadas += respuesta["verificada"]
        segundos = time.perf_counter() - inicio
        escribir(f"[{numero}/{len(preguntas)}] {estado} ({segundos:.0f} s): {pregunta}")
    return verificadas
