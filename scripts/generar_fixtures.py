"""Genera los fixtures de test con la final de la Euro 2024.

Datos de StatsBomb Open Data. Necesita red; los tests solo leen lo ya guardado.

Se descargan los ficheros originales y se guardan byte a byte. No se usa
`sb.events(..., fmt="dict")` y compañía porque transforman el JSON: convierten
las listas en diccionarios por id y añaden `match_id` a cada evento.

Uso: python scripts/generar_fixtures.py
"""

from pathlib import Path
from urllib.request import urlopen

from statsbombpy.config import OPEN_DATA_PATHS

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


def main():
    CARPETA.mkdir(parents=True, exist_ok=True)
    guardar(f"eventos_{FINAL}.json", OPEN_DATA_PATHS["events"].format(match_id=FINAL))
    guardar(
        f"alineaciones_{FINAL}.json",
        OPEN_DATA_PATHS["lineups"].format(match_id=FINAL),
    )
    guardar(
        f"partidos_{COMPETICION}_{TEMPORADA}.json",
        OPEN_DATA_PATHS["matches"].format(
            competition_id=COMPETICION, season_id=TEMPORADA
        ),
    )


if __name__ == "__main__":
    main()
