"""Genera los fixtures de test con la final de la Euro 2024.

Datos de StatsBomb Open Data. Necesita red; los tests solo leen lo ya guardado.

Se descargan los ficheros originales y se guardan byte a byte. No se usa
`sb.events(..., fmt="dict")` y compañía porque transforman el JSON: convierten
las listas en diccionarios por id y añaden `match_id` a cada evento.

Uso: python scripts/generar_fixtures.py [--torneo euro2024|copa_america2024]

Con `--torneo copa_america2024` guarda un partido de la Copa América 2024 (la final,
Argentina 1-0 Colombia) y su lista de partidos `partidos_223_282.json`.
"""

import argparse
import json
import sys
from pathlib import Path
from urllib.request import urlopen

from statsbombpy.config import OPEN_DATA_PATHS

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pizarra.torneos import TORNEOS, torneo as torneo_de  # noqa: E402

COMPETICION = 55
TEMPORADA = 282
FINAL = 3943043  # Spain 2-1 England
CARPETA = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def guardar(nombre, url):
    """Descarga un fichero de StatsBomb y lo guarda sin tocarlo."""
    with urlopen(url, timeout=60) as respuesta:
        contenido = respuesta.read()
    ruta = CARPETA / nombre
    ruta.write_bytes(contenido)
    print(f"{ruta.name}: {len(contenido) / 1024:.0f} KB")


def _id_de_la_final(torneo):
    """`match_id` de la final de un torneo, leído de su lista de partidos ya guardada."""
    ruta = CARPETA / f"partidos_{torneo.competicion_id}_{torneo.temporada_id}.json"
    partidos = json.loads(ruta.read_text(encoding="utf-8"))
    [final] = [p for p in partidos if p["competition_stage"]["name"] == "Final"]
    return final["match_id"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--torneo", default="euro2024", choices=[t.origen for t in TORNEOS]
    )
    torneo = torneo_de(parser.parse_args(argv).torneo)
    CARPETA.mkdir(parents=True, exist_ok=True)
    guardar(
        f"partidos_{torneo.competicion_id}_{torneo.temporada_id}.json",
        OPEN_DATA_PATHS["matches"].format(
            competition_id=torneo.competicion_id, season_id=torneo.temporada_id
        ),
    )
    partido = FINAL if torneo.origen == "euro2024" else _id_de_la_final(torneo)
    guardar(f"eventos_{partido}.json", OPEN_DATA_PATHS["events"].format(match_id=partido))
    guardar(
        f"alineaciones_{partido}.json",
        OPEN_DATA_PATHS["lineups"].format(match_id=partido),
    )


if __name__ == "__main__":
    main()
