"""Capa Bronze: descarga idempotente de StatsBomb Open Data.

Guarda en ``<base>/bronze/<tipo>/<id>.json`` lo que devuelve ``statsbombpy`` con
``fmt='dict'``, sin transformarlo (eso es Silver). Lo que ya existe no se vuelve a
descargar.

Uso: ``python -m pizarra.ingesta.bronze --limite 2 --base data``
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path

from statsbombpy import sb

# Euro 2024
COMPETICION = 55
TEMPORADA = 282


def ruta_bronze(base: str | Path, tipo: str, identificador: int | str) -> Path:
    """Ruta del JSON de Bronze para un tipo e identificador."""
    return Path(base) / "bronze" / tipo / f"{identificador}.json"


def _descargar_si_falta(ruta: Path, descargar: Callable[[], object]) -> Path:
    """Llama a ``descargar`` y guarda el resultado solo si ``ruta`` no existe."""
    if ruta.exists():
        return ruta
    datos = descargar()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Se escribe en un temporal y se renombra: una descarga interrumpida no deja
    # un JSON a medias que después se daría por bueno.
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)
    return ruta


def descargar_partidos(
    base: str | Path, comp: int = COMPETICION, temporada: int = TEMPORADA
) -> list[int]:
    """Descarga la lista de partidos y devuelve sus ``match_id`` ordenados."""
    ruta = _descargar_si_falta(
        ruta_bronze(base, "partidos", f"{comp}_{temporada}"),
        lambda: sb.matches(competition_id=comp, season_id=temporada, fmt="dict"),
    )
    partidos = json.loads(ruta.read_text(encoding="utf-8"))
    return sorted(partido["match_id"] for partido in partidos.values())


def descargar_partido(base: str | Path, match_id: int) -> dict[str, Path]:
    """Descarga eventos, alineaciones y datos 360 de un partido.

    Devuelve la ruta de cada fichero, indexada por tipo.
    """
    descargas = {
        "eventos": lambda: sb.events(match_id=match_id, fmt="dict"),
        "alineaciones": lambda: sb.lineups(match_id=match_id, fmt="dict"),
        "frames360": lambda: sb.frames(match_id=match_id, fmt="dict"),
    }
    return {
        tipo: _descargar_si_falta(ruta_bronze(base, tipo, match_id), descargar)
        for tipo, descargar in descargas.items()
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Descarga la capa Bronze de StatsBomb.")
    parser.add_argument("--base", default="data", help="carpeta base de datos")
    parser.add_argument("--comp", type=int, default=COMPETICION, help="competición")
    parser.add_argument("--temporada", type=int, default=TEMPORADA, help="temporada")
    parser.add_argument("--limite", type=int, help="máximo de partidos a descargar")
    args = parser.parse_args(argv)

    partidos = descargar_partidos(args.base, args.comp, args.temporada)[: args.limite]
    for numero, match_id in enumerate(partidos, start=1):
        descargar_partido(args.base, match_id)
        print(f"[{numero}/{len(partidos)}] partido {match_id} en Bronze")


if __name__ == "__main__":
    main()
