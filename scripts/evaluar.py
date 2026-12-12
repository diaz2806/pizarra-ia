"""Evalúa al Analista con el set de regresión y al Observador con los momentos clave.

Hace cada pregunta de `eval/regresion/preguntas.yaml` al Analista y guarda un JSON y
un Markdown en `eval/resultados/`. Las preguntas son de la final (partido 3943043).

Variables de entorno:
  PIZARRA_DB_URL  base de datos con Gold (usuario de solo lectura). Obligatoria.
  PIZARRA_LLM     openai (por defecto: Ollama en local), anthropic o falso; con él,
                  PIZARRA_LLM_URL, PIZARRA_LLM_MODELO y PIZARRA_LLM_CLAVE.
  PIZARRA_JUEZ_MODELO  modelo del juez de las preguntas `tactica` (nota de 1 a 5);
                  si no se define, usa el mismo modelo que el Analista.
  PIZARRA_DATOS   carpeta con los eventos de Silver para el Observador (data/).

Uso: python scripts/evaluar.py --partido 3943043
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

import yaml  # noqa: E402

from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402
from pizarra.evaluacion import (  # noqa: E402
    crear_juez,
    evaluar_caso,
    evaluar_observador,
    informe_markdown,
    juzgar_caso,
    resumir,
)
from pizarra.ingesta.pipeline import leer_eventos_silver  # noqa: E402

PARTIDO_DE_LAS_PREGUNTAS = 3943043
PREGUNTAS = RAIZ / "eval" / "regresion" / "preguntas.yaml"
MOMENTOS = RAIZ / "eval" / "momentos_clave"
RESULTADOS = RAIZ / "eval" / "resultados"
VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--partido", type=int, required=True, help="id del partido")
    parser.add_argument(
        "--salida",
        type=Path,
        default=RESULTADOS,
        help="carpeta de los resultados (por defecto, eval/resultados/)",
    )
    opciones = parser.parse_args(argumentos)
    partido_id = opciones.partido
    if partido_id != PARTIDO_DE_LAS_PREGUNTAS:
        parser.error(f"solo hay preguntas del partido {PARTIDO_DE_LAS_PREGUNTAS}")

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    consultas = Consultas(url)
    try:
        consultas.partido(partido_id)
    except ValueError as error:
        raise SystemExit(f"{error} en Gold") from None
    llm = crear_llm()
    juez = crear_juez()
    preguntas = yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))

    # Primero el Observador: es inmediato y no depende del modelo.
    observador = _observador(partido_id)
    casos = []
    for numero, pregunta in enumerate(preguntas, 1):
        caso = evaluar_caso(pregunta, llm, consultas, partido_id)
        juzgar_caso(caso, juez)
        casos.append(caso)
        nota = f", nota {caso['nota']}" if caso.get("nota") is not None else ""
        print(
            f"[{numero}/{len(preguntas)}] {caso['id']}: {caso['resultado']}{nota} "
            f"({caso['segundos']} s)",
            flush=True,
        )

    ahora = datetime.now()
    evaluacion = {
        "partido_id": partido_id,
        "fecha": ahora.isoformat(timespec="seconds"),
        "modelo": getattr(llm, "modelo", type(llm).__name__),
        "resumen": resumir(casos),
        "observador": observador,
        "casos": casos,
    }
    opciones.salida.mkdir(parents=True, exist_ok=True)
    base = opciones.salida / f"{partido_id}_{ahora:%Y%m%d-%H%M%S}"
    base.with_suffix(".json").write_text(
        json.dumps(evaluacion, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    base.with_suffix(".md").write_text(informe_markdown(evaluacion), encoding="utf-8")

    for categoria, total in evaluacion["resumen"]["categorias"].items():
        if categoria == "tactica":
            print(
                f"{categoria}: nota media {total['nota_media']} sobre 5 "
                f"({total['juzgados']}/{total['casos']} juzgados)"
            )
            continue
        print(
            f"{categoria}: {total['porcentaje_acierto']} % de acierto "
            f"({total['aciertos']}/{total['casos']})"
        )
    print(f"Resultados en {base}.json y {base}.md")
    if all(caso["resultado"] == "error" for caso in casos):
        raise SystemExit("Todas las preguntas han fallado: ¿está disponible el modelo?")


def _observador(partido_id):
    """Evaluación del Observador, o `None` si faltan los eventos o los momentos."""
    datos = os.environ.get("PIZARRA_DATOS") or RAIZ / "data"
    try:
        fichero = json.loads(
            (MOMENTOS / f"{partido_id}.json").read_text(encoding="utf-8")
        )
        eventos = leer_eventos_silver(datos, partido_id)
    except FileNotFoundError as error:
        print(f"Observador sin evaluar: no existe {error.filename}")
        return None
    return {
        **evaluar_observador(eventos, fichero["momentos"]),
        "borrador": fichero["borrador"],
    }


if __name__ == "__main__":
    main()
