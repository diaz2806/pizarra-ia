"""Exporta la API (Gold y cachés verificadas) a ficheros JSON para una demo estática.

Lee Gold de la base de datos de ``PIZARRA_DB_URL`` (usuario de solo lectura) y los
eventos de Silver de ``PIZARRA_DATOS`` (por defecto ``data``). No llama al modelo: los
informes y las respuestas que no estén ya en ``informes/`` se omiten (ver el manifiesto).
Genera antes lo que quieras ver con ``scripts/precalentar.py`` y ``scripts/generar_informe.py``.

Uso: python scripts/exportar_estatico.py --destino app/public/demo [--partido ID ...]
"""

import argparse
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

from pizarra.api.app import crear_app  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402
from pizarra.estatico import exportar  # noqa: E402

VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", required=True, type=Path, help="carpeta de salida")
    parser.add_argument(
        "--partido",
        type=int,
        action="append",
        help="id de un partido; se puede repetir (por defecto, todos)",
    )
    args = parser.parse_args(argumentos)

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    app = crear_app(consultas=Consultas(url), proactivo=False)
    manifiesto = exportar(app, args.destino, args.partido)
    print(
        f"{manifiesto['partidos']} partidos, {len(manifiesto['ficheros'])} ficheros, "
        f"{manifiesto['tamano_total'] / 1024:.0f} KiB en {args.destino}."
    )
    if manifiesto["omitidos"]:
        print(f"{len(manifiesto['omitidos'])} omitidos (ver manifiesto.json).")


if __name__ == "__main__":
    main()
