"""Rellena `gold.jugador.apodo` con los apodos de StatsBomb, sin volver a lanzar el DAG.

    python scripts/rellenar_apodos.py

Lee todas las alineaciones de `data/bronze/alineaciones/` y escribe los apodos en Gold.
Necesita la conexión de escritura (`PIZARRA_DB_URL_ESCRITURA`). Tarda unos segundos.
Desde ahora el DAG los guarda solo al cargar cada partido.
"""

import argparse
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from sqlalchemy import create_engine  # noqa: E402

from pizarra.ingesta.apodos import rellenar_todos  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=os.environ.get("PIZARRA_DATOS", str(RAIZ / "data")))
    args = parser.parse_args(argv)
    url = os.environ.get("PIZARRA_DB_URL_ESCRITURA")
    if not url:
        sys.exit("Falta PIZARRA_DB_URL_ESCRITURA (la conexión de escritura de Gold).")
    ficheros, apodos = rellenar_todos(create_engine(url), args.base)
    print(f"{apodos} apodos de {ficheros} alineaciones guardados en gold.jugador.")


if __name__ == "__main__":
    main()
