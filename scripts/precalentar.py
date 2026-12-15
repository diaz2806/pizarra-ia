"""Responde de antemano las preguntas propuestas de la app para un partido.

Las respuestas verificadas se guardan en `informes/respuestas/<partido_id>.json` y la
API las sirve al momento (ver `pizarra.api.respuestas`). Las que ya están guardadas
con el mismo modelo no se repiten.

Lee Gold de la base de datos de ``PIZARRA_DB_URL`` (usuario de solo lectura) y usa
el modelo que indique ``PIZARRA_LLM``.

Uso: python scripts/precalentar.py --partido 3943043
"""

import argparse
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

from pizarra.agentes.analista import Analista  # noqa: E402
from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.api.respuestas import Respuestas, precalentar, propuestas  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402

CARPETA = RAIZ / "informes" / "respuestas"
VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--partido", type=int, required=True, help="id del partido")
    args = parser.parse_args(argumentos)

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    analista = Analista(crear_llm(), Consultas(url))
    preguntas = propuestas()
    verificadas = precalentar(args.partido, analista, Respuestas(CARPETA), preguntas)
    print(f"{verificadas} de {len(preguntas)} preguntas listas para la app.")


if __name__ == "__main__":
    main()
