"""Carga las eliminatorias del Mundial 2022 y su seguimiento de PFF FC, sin el DAG entero.

    python scripts/cargar_mundial.py
    python scripts/cargar_mundial.py --solo-seguimiento

1. Descarga de StatsBomb los 16 partidos (octavos a final) y los pasa por Bronze, Silver,
   Gold y métricas, como el DAG (ADR 0016).
2. Carga en Gold el seguimiento de PFF que haya en `data/pff/` (ADR 0020).
3. Recalcula los estilos de juego (por torneo).

Necesita la conexión de escritura (`PIZARRA_DB_URL_ESCRITURA`) y red para StatsBomb.
"""

import argparse
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from sqlalchemy import create_engine  # noqa: E402

from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import pff, pipeline  # noqa: E402
from pizarra.ingesta.bronze import descargar_partido, descargar_partidos  # noqa: E402
from pizarra.torneos import MUNDIAL_2022  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=os.environ.get("PIZARRA_DATOS", str(RAIZ / "data")))
    parser.add_argument("--pff", default=None, help="Carpeta de PFF (por defecto, <base>/pff)")
    parser.add_argument("--solo-seguimiento", action="store_true", help="Solo el paso 2")
    args = parser.parse_args(argv)
    url = os.environ.get("PIZARRA_DB_URL_ESCRITURA")
    if not url:
        sys.exit("Falta PIZARRA_DB_URL_ESCRITURA (la conexión de escritura de Gold).")
    engine = create_engine(url)
    modelo.crear_tablas(engine)
    inicio = time.monotonic()

    if not args.solo_seguimiento:
        partidos = descargar_partidos(args.base, MUNDIAL_2022)
        print(f"{len(partidos)} partidos del {MUNDIAL_2022.nombre}")
        for i, match_id in enumerate(partidos, 1):
            descargar_partido(args.base, match_id)
            pipeline.transformar_partido(args.base, match_id, MUNDIAL_2022)
            pipeline.cargar_silver(engine, args.base, match_id, MUNDIAL_2022)
            pipeline.cargar_metricas_silver(engine, args.base, match_id)
            print(f"  {i}/{len(partidos)} partido {match_id} en Gold")

    carpeta = Path(args.pff or Path(args.base) / "pff")
    if carpeta.exists():
        cargados = pff.cargar_carpeta(engine, carpeta, MUNDIAL_2022.origen)
        print(f"Seguimiento de {len(cargados)} partidos en gold.seguimiento")
    else:
        print(f"No hay {carpeta}: sin seguimiento (pídelo a PFF FC, ADR 0020)")

    if not args.solo_seguimiento:
        pipeline.cargar_estilos_gold(engine)
        print("Estilos de juego recalculados")
    print(f"Hecho en {time.monotonic() - inicio:.0f} s")


if __name__ == "__main__":
    main()
