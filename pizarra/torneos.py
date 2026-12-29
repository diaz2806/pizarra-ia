"""Lista de torneos de StatsBomb Open Data que procesa el pipeline (ADR 0016).

Añadir un torneo es una entrada más en `TORNEOS`; de cada uno solo se cargan sus `fases`.
El `origen` es el valor de `gold.partido.origen` de sus partidos.
"""

from dataclasses import dataclass

from pizarra.gold.modelo import ORIGEN_COPA_AMERICA, ORIGEN_EURO, ORIGEN_MUNDIAL


@dataclass(frozen=True)
class Torneo:
    origen: str
    competicion_id: int
    temporada_id: int
    nombre: str
    nombre_corto: str
    partidos_esperados: int
    fases: tuple[str, ...]  # `competition_stage` de StatsBomb, en orden: solo se cargan esas


EURO_2024 = Torneo(
    origen=ORIGEN_EURO,
    competicion_id=55,
    temporada_id=282,
    nombre="Euro 2024",
    nombre_corto="Euro",
    partidos_esperados=51,
    fases=("Group Stage", "Round of 16", "Quarter-finals", "Semi-finals", "Final"),
)

COPA_AMERICA_2024 = Torneo(
    origen=ORIGEN_COPA_AMERICA,
    competicion_id=223,
    temporada_id=282,
    nombre="Copa América 2024",
    nombre_corto="Copa América",
    partidos_esperados=32,
    fases=("Group Stage", "Quarter-finals", "Semi-finals", "3rd Place Final", "Final"),
)

# Del Mundial 2022 solo las eliminatorias, las que tienen seguimiento de PFF (ADR 0020).
MUNDIAL_2022 = Torneo(
    origen=ORIGEN_MUNDIAL,
    competicion_id=43,
    temporada_id=106,
    nombre="Mundial 2022",
    nombre_corto="Mundial",
    partidos_esperados=16,
    fases=("Round of 16", "Quarter-finals", "Semi-finals", "3rd Place Final", "Final"),
)

TORNEOS = (EURO_2024, COPA_AMERICA_2024, MUNDIAL_2022)


def torneo(origen: str) -> Torneo:
    """El torneo con ese `origen`; `ValueError` si no existe."""
    for candidato in TORNEOS:
        if candidato.origen == origen:
            return candidato
    validos = ", ".join(t.origen for t in TORNEOS)
    raise ValueError(f"Torneo desconocido: {origen!r} (los hay: {validos})")
