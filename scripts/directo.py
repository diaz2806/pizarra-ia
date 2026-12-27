"""Modo directo (ADR 0015): lee un partido en juego de API-Football y lo graba en Gold.

    python scripts/directo.py --fixture 1208397
    python scripts/directo.py --buscar "Barcelona"      # gasta 1 petición en fixtures?live=all

Pregunta cada 80 s (`--cada`, mínimo 60), cada 5 min en el descanso, y para en FT, AET o PEN.
Cuenta las peticiones del día en `data/directo/cupo-<fecha UTC>.json` y para al llegar a
`API_FOOTBALL_MAX_DIA` (por defecto 95). Necesita `API_FOOTBALL_KEY` y la base de datos
(`PIZARRA_DB_URL_ESCRITURA`, o `PIZARRA_DB_URL`) en el entorno o en `.env`.
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from sqlalchemy import create_engine  # noqa: E402

from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import directo  # noqa: E402


def _ahora():
    return datetime.utcnow()


def _variable(nombre):
    """Una variable del entorno o, si no está, de `.env` en la raíz."""
    if os.environ.get(nombre):
        return os.environ[nombre]
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8-sig").splitlines():
            clave, _, valor = linea.partition("=")
            if clave.strip() == nombre:
                return valor.strip().strip('"').strip("'")
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--fixture", type=int, help="id de partido de API-Football")
    grupo.add_argument("--buscar", help="equipo de un partido que se juega ahora (1 petición)")
    parser.add_argument("--cada", type=int, default=directo.CADA_POR_DEFECTO,
                        help="segundos entre lecturas en juego (mínimo 60)")
    args = parser.parse_args(argv)

    try:
        directo.clave(RAIZ)
    except directo.ErrorClave as error:
        sys.exit(f"{error} El modo directo no arranca sin ella; el resto de TacticFox no cambia.")
    url = _variable("PIZARRA_DB_URL_ESCRITURA") or _variable("PIZARRA_DB_URL")
    if not url:
        sys.exit("Falta PIZARRA_DB_URL_ESCRITURA (o PIZARRA_DB_URL) en el entorno o en .env.")
    maximo = int(_variable("API_FOOTBALL_MAX_DIA") or directo.MAX_DIA_POR_DEFECTO)
    base = RAIZ / "data"

    engine = modelo.preparar_engine(create_engine(url))
    modelo.crear_tablas(engine)
    try:
        fixture = args.fixture
        if fixture is None:
            fixture = directo.buscar_partido(args.buscar, directo.pedir, directo.Cupo(base, _ahora, maximo))
            print(f"Partido elegido: {fixture}")
        resumen = directo.bucle(
            engine, base, fixture, pedir=directo.pedir, dormir=time.sleep, ahora=_ahora,
            cada=args.cada, max_dia=maximo,
        )
    except (directo.ErrorBusqueda, directo.ErrorApi) as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit("Interrumpido.")
    print(
        f"Terminado ({resumen.motivo}): {resumen.peticiones} peticiones, "
        f"{resumen.lecturas} lecturas grabadas, {resumen.fallos} fallos de red."
    )


if __name__ == "__main__":
    main()
