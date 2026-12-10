"""Escribe el informe de un partido en `informes/<partido_id>.md`.

Lee Gold de la base de datos de ``PIZARRA_DB_URL`` (usuario de solo lectura) y usa
el modelo que indique ``PIZARRA_LLM`` (`falso` no necesita ninguno).

Uso: python scripts/generar_informe.py --partido 3943043
"""

import argparse
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

from pizarra.agentes.analista import Analista  # noqa: E402
from pizarra.agentes.informe import generar_informe  # noqa: E402
from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402

CARPETA = RAIZ / "informes"
VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Informe de un partido.")
    parser.add_argument("--partido", type=int, required=True, help="id del partido")
    partido_id = parser.parse_args(argumentos).partido

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    consultas = Consultas(url)
    try:
        informe = generar_informe(
            partido_id, Analista(crear_llm(), consultas), consultas
        )
    except ValueError as error:
        raise SystemExit(str(error)) from error

    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / f"{partido_id}.md"
    ruta.write_text(informe, encoding="utf-8")
    print(f"Informe escrito en {ruta}")


if __name__ == "__main__":
    main()
