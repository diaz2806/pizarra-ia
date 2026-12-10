"""Tablas de métricas precalculadas de la capa Gold.

Las calcula y las carga `pizarra.metricas.calcular`. Comparten `MetaData` con
`pizarra.gold.modelo`, así que `crear_tablas` también las crea.

Salen de los datos del partido: si este se borra (al recargarlo), sus métricas se
borran en cascada y hay que volver a calcularlas.
"""

from sqlalchemy import Column, Float, ForeignKey, Integer, String, Table

from pizarra.gold.modelo import ESQUEMA, metadata


def _partido_id():
    return Column(
        "partido_id",
        Integer,
        ForeignKey(f"{ESQUEMA}.partido.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )


def _clave(nombre, referencia):
    """Columna de la clave primaria que apunta a otra tabla de Gold."""
    return Column(
        nombre,
        Integer,
        ForeignKey(f"{ESQUEMA}.{referencia}"),
        primary_key=True,
        autoincrement=False,
    )


def _seleccion_id():
    return Column(
        "seleccion_id", Integer, ForeignKey(f"{ESQUEMA}.seleccion.id"), nullable=False
    )


metrica_tramo = Table(
    "metrica_tramo",
    metadata,
    _partido_id(),
    _clave("seleccion_id", "seleccion.id"),
    Column("tramo", String, primary_key=True),  # como en `dominio.TRAMOS`: "30-45+"
    Column("pases_completados", Integer, nullable=False),
    Column("tiros", Integer, nullable=False),
    Column("xg", Float, nullable=False),
    Column("field_tilt", Float),  # de 0 a 100
)

metrica_partido = Table(
    "metrica_partido",
    metadata,
    _partido_id(),
    _clave("seleccion_id", "seleccion.id"),
    Column("ppda", Float),
    Column("altura_recuperacion", Float),
    Column("formacion_inicial", String, nullable=False),  # "4-2-3-1"
)

red_pases_nodo = Table(
    "red_pases_nodo",
    metadata,
    _partido_id(),
    _clave("jugador_id", "jugador.id"),
    _seleccion_id(),
    Column("x", Float, nullable=False),
    Column("y", Float, nullable=False),
    Column("pases", Integer, nullable=False),
)

red_pases_arista = Table(
    "red_pases_arista",
    metadata,
    _partido_id(),
    _clave("de_id", "jugador.id"),
    _clave("a_id", "jugador.id"),
    _seleccion_id(),
    Column("pases", Integer, nullable=False),
)
