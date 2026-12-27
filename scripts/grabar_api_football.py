"""Graba respuestas reales de API-Football para los tests del modo directo (ADR 0015).

Ejemplos (cada llamada gasta 1 petición del cupo diario):

    python scripts/grabar_api_football.py --fixture 1208397     # un partido concreto
    python scripts/grabar_api_football.py --en-directo          # lista los partidos en juego

Guarda la respuesta tal cual en `tests/fixtures/api_football/`. La clave se lee de la
variable `API_FOOTBALL_KEY` o del fichero `.env` de la raíz; nunca se escribe en la salida.
Solo usa la biblioteca estándar. El plan gratuito no admite el parámetro `last`, así que
un partido terminado se graba por su id.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from pizarra.ingesta import directo  # noqa: E402

SALIDA = RAIZ / "tests" / "fixtures" / "api_football"


def pedir(ruta, parametros):
    """La petición de `pizarra.ingesta.directo`, con los errores como salida del script."""
    try:
        datos, quedan = directo.pedir(ruta, parametros)
    except (directo.ErrorClave, directo.ErrorRed, directo.ErrorApi) as error:
        sys.exit(str(error))
    print(f"Peticiones que quedan hoy: {quedan}")
    return datos


def guardar(nombre, datos):
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta = SALIDA / nombre
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado en {ruta}")


def resumen(partido):
    f, t, g = partido["fixture"], partido["teams"], partido["goals"]
    estado = f["status"]
    return (
        f"{f['id']}: {t['home']['name']} {g['home']}-{g['away']} {t['away']['name']}"
        f" ({estado['short']}, minuto {estado['elapsed']})"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--fixture", type=int, help="id de partido de API-Football")
    grupo.add_argument("--en-directo", action="store_true", help="partidos que se juegan ahora")
    args = parser.parse_args()

    if args.en_directo:
        datos = pedir("fixtures", {"live": "all"})
        for partido in datos["response"]:
            print(resumen(partido))
        return

    datos = pedir("fixtures", {"id": args.fixture})
    if not datos["response"]:
        sys.exit(f"No existe el partido {args.fixture}.")
    partido = datos["response"][0]
    print(resumen(partido))
    estado = partido["fixture"]["status"]["short"]
    momento = datetime.now().strftime("%Y%m%d-%H%M%S")
    guardar(f"fixture_{args.fixture}_{estado}_{momento}.json", datos)


if __name__ == "__main__":
    main()
