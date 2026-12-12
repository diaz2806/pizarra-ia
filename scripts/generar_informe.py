"""Escribe el informe de un partido en `informes/<partido_id>.md` o el de una
selección en `informes/seleccion-<nombre>.md`.

Lee Gold de la base de datos de ``PIZARRA_DB_URL`` (usuario de solo lectura) y usa
el modelo que indique ``PIZARRA_LLM`` (`falso` no necesita ninguno).

Uso: python scripts/generar_informe.py --partido 3943043
     python scripts/generar_informe.py --seleccion Spain
     python scripts/generar_informe.py --rival England   (ficha «Preparar rival»)
"""

import argparse
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

from pizarra.agentes.analista import Analista  # noqa: E402
from pizarra.agentes.informe import generar_informe  # noqa: E402
from pizarra.agentes.informe_seleccion import (  # noqa: E402
    generar_informe_seleccion,
)
from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.agentes.rival import preparar_rival  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402

CARPETA = RAIZ / "informes"
VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Informe de un partido.")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--partido", type=int, help="id del partido")
    grupo.add_argument("--seleccion", help="nombre o id de la selección")
    grupo.add_argument("--rival", help="nombre o id del rival: ficha «Preparar rival»")
    args = parser.parse_args(argumentos)

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    consultas = Consultas(url)
    analista = Analista(crear_llm(), consultas)
    try:
        if args.rival is not None:
            informe = preparar_rival(args.rival, analista, consultas)
            nombre = "rival-" + re.sub(r"[^\w-]+", "_", args.rival.strip())
        elif args.seleccion is not None:
            informe = generar_informe_seleccion(args.seleccion, analista, consultas)
            nombre = "seleccion-" + re.sub(r"[^\w-]+", "_", args.seleccion.strip())
        else:
            informe = generar_informe(args.partido, analista, consultas)
            nombre = str(args.partido)
    except ValueError as error:
        raise SystemExit(str(error)) from error

    CARPETA.mkdir(exist_ok=True)
    ruta = CARPETA / f"{nombre}.md"
    ruta.write_text(informe, encoding="utf-8")
    print(f"Informe escrito en {ruta}")


if __name__ == "__main__":
    main()
