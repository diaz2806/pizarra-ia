"""Graba respuestas reales de API-Football para los tests del modo directo (ADR 0015).

Ejemplos (cada llamada gasta 1 petición del cupo diario):

    python scripts/grabar_api_football.py --ultimo 541          # último partido del Real Madrid
    python scripts/grabar_api_football.py --fixture 1208397     # un partido concreto
    python scripts/grabar_api_football.py --en-directo          # lista los partidos en juego

Guarda la respuesta tal cual en `tests/fixtures/api_football/`. La clave se lee de la
variable `API_FOOTBALL_KEY` o del fichero `.env` de la raíz; nunca se escribe en la salida.
Solo usa la biblioteca estándar.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = "https://v3.football.api-sports.io"
SALIDA = RAIZ / "tests" / "fixtures" / "api_football"


def clave():
    valor = os.environ.get("API_FOOTBALL_KEY")
    env = RAIZ / ".env"
    if not valor and env.exists():
        for linea in env.read_text(encoding="utf-8-sig").splitlines():
            nombre, _, resto = linea.partition("=")
            if nombre.strip() == "API_FOOTBALL_KEY":
                valor = resto.strip().strip('"').strip("'")
    if not valor:
        sys.exit("Falta API_FOOTBALL_KEY (en el entorno o en .env).")
    return valor


def pedir(ruta, parametros):
    url = f"{BASE}/{ruta}?{urllib.parse.urlencode(parametros)}"
    peticion = urllib.request.Request(url, headers={"x-apisports-key": clave()})
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        quedan = respuesta.headers.get("x-ratelimit-requests-remaining")
        datos = json.load(respuesta)
    if datos.get("errors"):
        sys.exit(f"La API devolvió errores: {datos['errors']}")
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
    grupo.add_argument("--ultimo", type=int, metavar="EQUIPO", help="último partido de un equipo")
    grupo.add_argument("--en-directo", action="store_true", help="partidos que se juegan ahora")
    args = parser.parse_args()

    if args.en_directo:
        datos = pedir("fixtures", {"live": "all"})
        for partido in datos["response"]:
            print(resumen(partido))
        return

    if args.ultimo:
        lista = pedir("fixtures", {"team": args.ultimo, "last": 1})["response"]
        if not lista:
            sys.exit("Ese equipo no tiene partidos recientes.")
        args.fixture = lista[0]["fixture"]["id"]
        print(f"Último partido: {resumen(lista[0])}")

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
