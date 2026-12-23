"""Capa Gold: modelo de tablas en PostgreSQL."""

from pizarra.gold import metricas  # noqa: F401  (registra sus tablas en `metadata`)
from pizarra.gold.modelo import crear_tablas, metadata, preparar_engine

__all__ = ["crear_tablas", "metadata", "preparar_engine"]
