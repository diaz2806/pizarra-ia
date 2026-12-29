"""Tablas de la capa Gold (ver docs/adr/0002-modelo-gold.md).

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.
"""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    inspect,
    text,
)
from sqlalchemy.engine import Engine

ESQUEMA = "gold"

# De dónde viene un partido (ADR 0010): la Euro 2024 del pipeline o uno subido.
ORIGEN_EURO = "euro2024"
ORIGEN_COPA_AMERICA = "copa_america2024"  # ADR 0016
ORIGEN_MUNDIAL = "mundial2022"  # ADR 0020: solo las eliminatorias
ORIGEN_SUBIDO = "subido"
ORIGEN_DIRECTO = "directo"  # ADR 0015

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
    Column("origen", String, nullable=False, default=ORIGEN_EURO, server_default=ORIGEN_EURO),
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
    Column("xg", Float),  # el de StatsBomb; nulo en Wyscout
    Column("xg_propio", Float),  # el modelo propio (ADR 0017); nulo sin modelo o sin coordenadas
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

# Modo directo (ADR 0015): estado de un partido grabado de API-Football y sus estadísticas.
# `cargar_partido` borra y reinserta el partido en cada lectura: la fila de `partido_directo`
# cae con él (CASCADE) y la lectura la vuelve a escribir. `estadistica_directo` se acumula
# entre lecturas, así que `partido_id` NO lleva clave ajena (no se borraría con el partido).
partido_directo = Table(
    "partido_directo",
    metadata,
    Column(
        "partido_id",
        Integer,
        ForeignKey(f"{ESQUEMA}.partido.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    ),
    Column("fixture_id", Integer, nullable=False),  # id del partido en API-Football
    Column("estado", String, nullable=False),  # NS, 1H, HT, 2H, FT...
    Column("minuto", Integer),
    Column("actualizado", DateTime, nullable=False),
)

estadistica_directo = Table(
    "estadistica_directo",
    metadata,
    Column("partido_id", Integer, nullable=False, index=True),
    Column("seleccion_id", Integer, _referencia("seleccion.id"), nullable=False),
    Column("instante", DateTime, nullable=False),  # cuándo se hizo la lectura
    Column("minuto", Integer),
    Column("clave", String, nullable=False),  # p. ej. "posesion", "tiros_a_puerta"
    Column("valor", Float, nullable=False),
)

# Datos 360 (ADR 0018). Sin clave foránea a `evento`: son millones de filas, se borran
# y se cargan por partido (vía `partido_id`) y los partidos sin 360 no tienen filas.
# Un jugador visible por fila; sin identidad, salvo `actor` (quien hace el evento).
foto_360 = Table(
    "foto_360",
    metadata,
    Column("evento_id", String(36), primary_key=True),
    Column("orden", Integer, primary_key=True, autoincrement=False),
    Column("partido_id", Integer, _referencia("partido.id"), nullable=False, index=True),
    Column("companero", Boolean, nullable=False),
    Column("actor", Boolean, nullable=False),
    Column("portero", Boolean, nullable=False),
    Column("x", Float, nullable=False),
    Column("y", Float, nullable=False),
)

# Seguimiento de PFF FC (ADR 0020): un fotograma por fila, a 5 por segundo. `t` son los
# segundos de juego acumulados (`minuto * 60 + segundo` de StatsBomb): el descuento de la
# primera parte y el inicio de la segunda comparten `t`, por eso la clave lleva `periodo`. `local` y
# `visitante` son listas JSON de `[dorsal, x, y]`, cada selección en sus coordenadas
# (ataca hacia x = 120); el balón, en las del local.
seguimiento = Table(
    "seguimiento",
    metadata,
    Column("partido_id", Integer, _referencia("partido.id"), primary_key=True, autoincrement=False),
    Column("periodo", Integer, primary_key=True, autoincrement=False),
    Column("t", Float, primary_key=True),
    Column("balon_x", Float),
    Column("balon_y", Float),
    Column("local", JSON, nullable=False),
    Column("visitante", JSON, nullable=False),
)

# Quién es cada dorsal del seguimiento (de los `rosters` de PFF). `jugador_id` es el de
# StatsBomb si su dorsal cuadra con la alineación; si no, nulo.
seguimiento_jugador = Table(
    "seguimiento_jugador",
    metadata,
    Column("partido_id", Integer, _referencia("partido.id"), primary_key=True, autoincrement=False),
    Column("seleccion_id", Integer, primary_key=True, autoincrement=False),
    Column("dorsal", Integer, primary_key=True, autoincrement=False),
    Column("nombre", String, nullable=False),
    Column("portero", Boolean, nullable=False, default=False),
    Column("jugador_id", Integer),
)

# Área que abarca la cámara en un evento: lista JSON de pares [x, y].
area_visible_360 = Table(
    "area_visible_360",
    metadata,
    Column("evento_id", String(36), primary_key=True),
    Column("partido_id", Integer, _referencia("partido.id"), nullable=False, index=True),
    Column("poligono", JSON, nullable=False),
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
    Las tablas que ya existen no se tocan, salvo para añadir `partido.origen` si falta
    (una base anterior al ADR 0010): los partidos que ya había son de la Euro.
    """
    engine = preparar_engine(engine)
    metadata.create_all(engine)
    sqlite = engine.dialect.name == "sqlite"  # sin esquemas
    columnas = inspect(engine).get_columns("partido", schema=None if sqlite else ESQUEMA)
    if "origen" not in {c["name"] for c in columnas}:
        tabla = "partido" if sqlite else f"{ESQUEMA}.partido"
        with engine.begin() as conexion:
            conexion.execute(
                text(
                    f"ALTER TABLE {tabla} ADD COLUMN origen VARCHAR "
                    f"NOT NULL DEFAULT '{ORIGEN_EURO}'"
                )
            )
    # `evento.xg_propio` (ADR 0017): una base anterior no la tiene.
    columnas = inspect(engine).get_columns("evento", schema=None if sqlite else ESQUEMA)
    if "xg_propio" not in {c["name"] for c in columnas}:
        tabla = "evento" if sqlite else f"{ESQUEMA}.evento"
        with engine.begin() as conexion:
            conexion.execute(text(f"ALTER TABLE {tabla} ADD COLUMN xg_propio FLOAT"))


# Para arreglar una base anterior al modelo: `crear_tablas` crea lo que falta y añade
# las columnas nuevas. En el contenedor de Airflow, la URL de Gold está en
# `AIRFLOW_CONN_PIZARRA_DB` (empieza por `postgresql://`; SQLAlchemy necesita el driver).
COMANDO_CREAR_TABLAS = (
    'docker compose exec airflow python -c "import os; from sqlalchemy import create_engine; '
    "from pizarra.gold.modelo import crear_tablas; "
    "crear_tablas(create_engine(os.environ['AIRFLOW_CONN_PIZARRA_DB']"
    ".replace('postgresql://', 'postgresql+psycopg2://', 1)))\""
)


def columnas_que_faltan(engine: Engine) -> list[str]:
    """Las columnas del modelo (`tabla.columna`) que no están en la base de datos.

    Si falta una tabla entera, salen todas sus columnas. Solo lee (usa `inspect`):
    una lista vacía significa que la base está al día.
    """
    from pizarra.gold import metricas  # noqa: F401  (registra sus tablas en `metadata`)

    engine = preparar_engine(engine)
    esquema = None if engine.dialect.name == "sqlite" else ESQUEMA
    inspector = inspect(engine)
    existentes = set(inspector.get_table_names(schema=esquema))
    faltan = []
    for tabla in metadata.sorted_tables:
        if tabla.name in existentes:
            en_base = {c["name"] for c in inspector.get_columns(tabla.name, schema=esquema)}
        else:
            en_base = set()
        faltan += [f"{tabla.name}.{c.name}" for c in tabla.columns if c.name not in en_base]
    return faltan


def aviso_base_desactualizada(faltan: list[str]) -> str:
    """El mensaje (en español) de una base a la que le faltan columnas."""
    return (
        f"La base de datos no está al día: faltan {len(faltan)} columnas de Gold "
        f"({', '.join(faltan)}). Para arreglarlo, lanza el DAG `pizarra_ingesta` "
        f"desde Airflow, o ejecuta: {COMANDO_CREAR_TABLAS}"
    )
