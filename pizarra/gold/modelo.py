"""Tablas de la capa Gold (ver docs/adr/0002-modelo-gold.md).

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.
"""

from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
)
from sqlalchemy.engine import Engine

ESQUEMA = "gold"

metadata = MetaData(schema=ESQUEMA)


def _referencia(columna: str) -> ForeignKey:
    return ForeignKey(f"{ESQUEMA}.{columna}")


# Los ids de selección, jugador y partido son los de StatsBomb: no se autogeneran.
seleccion = Table(
    "seleccion",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("nombre", String, nullable=False),
)

jugador = Table(
    "jugador",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),
    Column("nombre", String, nullable=False),
    Column("apodo", String),
    Column("seleccion_id", Integer, _referencia("seleccion.id"), nullable=False),
)

partido = Table(
    "partido",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=False),  # match_id
    Column("fecha", Date, nullable=False),
    Column("fase", String, nullable=False),
    Column("local_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("visitante_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("goles_local", Integer, nullable=False),
    Column("goles_visitante", Integer, nullable=False),
)

evento = Table(
    "evento",
    metadata,
    Column("id", String(36), primary_key=True),  # UUID de StatsBomb
    Column("partido_id", Integer, _referencia("partido.id"), nullable=False, index=True),
    Column("indice", Integer, nullable=False),  # orden dentro del partido
    Column("periodo", Integer, nullable=False),
    Column("minuto", Integer, nullable=False),
    Column("segundo", Integer, nullable=False),
    Column("tipo", String, nullable=False),  # sin asterisco: "Ball Receipt"
    Column("subtipo", String),  # p. ej. "Tackle" en un Duel
    Column("seleccion_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("jugador_id", Integer, _referencia("jugador.id")),
    Column("receptor_id", Integer, _referencia("jugador.id")),  # del pase, o quien entra en un cambio
    Column("x", Float),
    Column("y", Float),
    Column("fin_x", Float),
    Column("fin_y", Float),
    Column("fin_z", Float),
    Column("xg", Float),
    # En un pase, nulo significa completado. En una falta o conducta, la tarjeta.
    Column("resultado", String),
)

# Once inicial: una fila por titular; la formación se repite en las 11 filas.
alineacion = Table(
    "alineacion",
    metadata,
    Column("partido_id", Integer, _referencia("partido.id"), primary_key=True, autoincrement=False),
    Column("jugador_id", Integer, _referencia("jugador.id"), primary_key=True, autoincrement=False),
    Column("seleccion_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("formacion", Integer, nullable=False),  # como en StatsBomb: 4231
    Column("posicion", String, nullable=False),
    Column("dorsal", Integer),
)

# Tactical Shift: una fila por jugador en el campo y por cambio.
cambio_tactico = Table(
    "cambio_tactico",
    metadata,
    Column("evento_id", String(36), _referencia("evento.id"), primary_key=True),
    Column("jugador_id", Integer, _referencia("jugador.id"), primary_key=True, autoincrement=False),
    Column("partido_id", Integer, _referencia("partido.id"), nullable=False, index=True),
    Column("seleccion_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("periodo", Integer, nullable=False),
    Column("minuto", Integer, nullable=False),
    Column("segundo", Integer, nullable=False),
    Column("formacion", Integer, nullable=False),
    Column("posicion", String, nullable=False),
    Column("dorsal", Integer),
)


def preparar_engine(engine: Engine) -> Engine:
    """Adapta el engine a las tablas Gold.

    SQLite no tiene esquemas, así que se quita `gold` de las sentencias. En PostgreSQL
    el engine se devuelve sin cambios. Hay que usarlo antes de leer o escribir en las
    tablas, no solo al crearlas.
    """
    if engine.dialect.name == "sqlite":
        return engine.execution_options(schema_translate_map={ESQUEMA: None})
    return engine


def crear_tablas(engine: Engine) -> None:
    """Crea las tablas que falten; se puede llamar varias veces.

    En PostgreSQL el esquema `gold` ya debe existir (lo crea `sql/01_init.sql`).
    No modifica las tablas que ya existen.
    """
    metadata.create_all(preparar_engine(engine))
