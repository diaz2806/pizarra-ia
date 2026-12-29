"""Capa Bronze: descarga idempotente de StatsBomb Open Data.

Guarda en ``<base>/bronze/<tipo>/<id>.json`` lo que devuelve ``statsbombpy`` con
``fmt='dict'``, sin transformarlo (eso es Silver). Lo que ya existe no se vuelve a
descargar.

Uso: ``python -m pizarra.ingesta.bronze --limite 2 --base data``
"""

import argparse
import json
import logging
from collections.abc import Callable
from pathlib import Path

from statsbombpy import sb

from pizarra.torneos import EURO_2024, TORNEOS, Torneo, torneo as torneo_de

logger = logging.getLogger(__name__)

# Euro 2024 (el torneo por defecto)
COMPETICION = EURO_2024.competicion_id
TEMPORADA = EURO_2024.temporada_id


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
    base: str | Path,
    comp: "Torneo | int" = EURO_2024,
    temporada: int | None = None,
) -> list[int]:
    """Descarga la lista de partidos y devuelve sus ``match_id`` ordenados.

    ``comp`` es un ``Torneo`` (por defecto la Euro) o el id de la competición, en
    cuyo caso hay que dar también la ``temporada``.
    """
    torneo_pedido = comp if isinstance(comp, Torneo) else None
    if isinstance(comp, Torneo):
        comp, temporada = comp.competicion_id, comp.temporada_id
    elif temporada is None:
        raise ValueError("Con un id de competición hay que indicar la temporada")
    ruta = _descargar_si_falta(
        ruta_bronze(base, "partidos", f"{comp}_{temporada}"),
        lambda: sb.matches(competition_id=comp, season_id=temporada, fmt="dict"),
    )
    partidos = json.loads(ruta.read_text(encoding="utf-8"))
    # De un torneo, solo los partidos de sus fases (del Mundial 2022, las eliminatorias).
    fases = torneo_pedido.fases if torneo_pedido else None
    return sorted(
        partido["match_id"]
        for partido in partidos.values()
        if fases is None
        or (partido.get("competition_stage") or {}).get("name", fases[0]) in fases
    )


TIPOS_PARTIDO = ("eventos", "alineaciones", "frames360")


def _sin_360(error: Exception) -> bool:
    """¿Es el 404 con el que StatsBomb Open Data responde a un partido sin datos 360?"""
    respuesta = getattr(error, "response", None)
    return getattr(respuesta, "status_code", None) == 404


def descargar_partido(
    base: str | Path, match_id: int, tipos: tuple[str, ...] = TIPOS_PARTIDO
) -> dict[str, Path]:
    """Descarga eventos, alineaciones y datos 360 de un partido (o solo los `tipos`).

    Devuelve la ruta de cada fichero descargado, indexada por tipo. Muchos partidos
    no tienen datos 360 (ninguno de la Copa América 2024): StatsBomb responde 404,
    y entonces el partido sigue sin `frames360`, sin error.
    """
    descargas = {
        "eventos": lambda: sb.events(match_id=match_id, fmt="dict"),
        "alineaciones": lambda: sb.lineups(match_id=match_id, fmt="dict"),
        "frames360": lambda: sb.frames(match_id=match_id, fmt="dict"),
    }
    rutas = {}
    for tipo in tipos:
        try:
            rutas[tipo] = _descargar_si_falta(ruta_bronze(base, tipo, match_id), descargas[tipo])
        except Exception as error:
            if tipo != "frames360" or not _sin_360(error):
                raise
            logger.info("Partido %s sin datos 360 en StatsBomb Open Data", match_id)
    return rutas


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Descarga la capa Bronze de StatsBomb.")
    parser.add_argument("--base", default="data", help="carpeta base de datos")
    parser.add_argument(
        "--torneo",
        default=EURO_2024.origen,
        choices=[t.origen for t in TORNEOS],
        help="torneo (por defecto la Euro 2024)",
    )
    parser.add_argument("--comp", type=int, help="competición (sustituye a --torneo)")
    parser.add_argument("--temporada", type=int, help="temporada (con --comp)")
    parser.add_argument("--limite", type=int, help="máximo de partidos a descargar")
    args = parser.parse_args(argv)

    if args.comp is not None:
        partidos = descargar_partidos(args.base, args.comp, args.temporada or TEMPORADA)
    else:
        partidos = descargar_partidos(args.base, torneo_de(args.torneo))
    partidos = partidos[: args.limite]
    for numero, match_id in enumerate(partidos, start=1):
        descargar_partido(args.base, match_id)
        print(f"[{numero}/{len(partidos)}] partido {match_id} en Bronze")


if __name__ == "__main__":
    main()
