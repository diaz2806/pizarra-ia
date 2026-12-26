"""Tablas de métricas precalculadas de la capa Gold.

Las calcula y las carga `pizarra.metricas.calcular`. Comparten `MetaData` con
`pizarra.gold.modelo`, así que `crear_tablas` también las crea.

Salen de los datos del partido: si este se borra (al recargarlo), sus métricas se
borran en cascada y hay que volver a calcularlas.

Por partido (clave primaria con `partido_id`): `metrica_tramo`, `metrica_partido`,
`red_pases_nodo`, `red_pases_arista`, `xt_jugador` y `xt_seleccion`. Cada partido
se carga borrando e insertando sus filas, así que repetir la carga no duplica.

De los datos 360: `rivales_superados_jugador`, `rivales_superados_seleccion`,
`presion_recibir_jugador` y `linea_defensiva_tramo`, también por partido y con la misma
carga (`cargar_metricas_360`); los partidos sin 360 no tienen filas.

Del modelo de xT: `xt_rejilla`, el valor de cada zona del campo, entrenado con
Wyscout 2017/18 (`pizarra.ingesta.wyscout`). No depende de la Euro: se entrena una
vez y las métricas de cada partido la usan.

De todo el torneo: `estilo_seleccion`, una fila por selección con su grupo de
estilo de juego (KMeans sobre las medias de sus métricas). No depende de un partido:
se recalcula entera, tras cargar todos los partidos, y sustituye lo que hubiera.
Si se recarga un partido, hay que volver a calcular los estilos.
"""

from sqlalchemy import Column, Float, ForeignKey, Index, Integer, String, Table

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

# xT (amenaza esperada) generado en el partido; ver `pizarra.metricas.xt`. Con la
# rejilla de `xt_rejilla`; si no está, la del propio partido, que solo compara dentro
# de él. `acciones` cuenta pases (también fallidos) y conducciones.
xt_jugador = Table(
    "xt_jugador",
    metadata,
    _partido_id(),
    _clave("jugador_id", "jugador.id"),
    _seleccion_id(),
    Column("xt", Float, nullable=False),
    Column("acciones", Integer, nullable=False),
    Index("ix_xt_jugador_jugador_id", "jugador_id"),  # xT de un jugador en el torneo
)

xt_seleccion = Table(
    "xt_seleccion",
    metadata,
    _partido_id(),
    _clave("seleccion_id", "seleccion.id"),
    Column("xt", Float, nullable=False),
    Column("acciones", Integer, nullable=False),
)

# Métricas 360 (ADR 0018, `pizarra.metricas.presion`). Solo hay filas de los partidos con
# datos 360; sin ellas, «sin datos 360», no un cero. Solo cuentan lo que se ve en cámara.
# `pases` son los pases medibles (con foto en origen y en destino).
rivales_superados_jugador = Table(
    "rivales_superados_jugador",
    metadata,
    _partido_id(),
    _clave("jugador_id", "jugador.id"),
    _seleccion_id(),
    Column("pases", Integer, nullable=False),
    Column("rivales_superados", Integer, nullable=False),
    Index("ix_rivales_superados_jugador_jugador_id", "jugador_id"),
)

rivales_superados_seleccion = Table(
    "rivales_superados_seleccion",
    metadata,
    _partido_id(),
    _clave("seleccion_id", "seleccion.id"),
    Column("pases", Integer, nullable=False),
    Column("rivales_superados", Integer, nullable=False),
)

# `presion_media`: rivales a menos de 5 unidades de quien recibe, por recepción medible.
presion_recibir_jugador = Table(
    "presion_recibir_jugador",
    metadata,
    _partido_id(),
    _clave("jugador_id", "jugador.id"),
    _seleccion_id(),
    Column("recepciones", Integer, nullable=False),
    Column("presion_media", Float, nullable=False),
    Index("ix_presion_recibir_jugador_jugador_id", "jugador_id"),
)

# `altura`: x media (0 = su portería) de los 4 defensas visibles más retrasados de la
# selección sin balón; `eventos` son los eventos con foto que entran en la media.
linea_defensiva_tramo = Table(
    "linea_defensiva_tramo",
    metadata,
    _partido_id(),
    _clave("seleccion_id", "seleccion.id"),
    Column("tramo", String, primary_key=True),
    Column("altura", Float, nullable=False),
    Column("eventos", Integer, nullable=False),
)

# Estilos de juego: de todo el torneo, sin `partido_id`. Los rasgos son las medias por
# partido de cada selección (las columnas de `pizarra.metricas.estilos.RASGOS`) y
# quedan nulos si la selección no tiene el dato.
estilo_seleccion = Table(
    "estilo_seleccion",
    metadata,
    _clave("seleccion_id", "seleccion.id"),
    Column("grupo", Integer, nullable=False, index=True),  # 0..k-1; numeración arbitraria
    Column("etiqueta", String, nullable=False),  # texto de `etiqueta_estilo`
    Column("partidos", Integer, nullable=False),  # partidos usados para las medias
    Column("ppda", Float),
    Column("altura_recuperacion", Float),
    Column("field_tilt", Float),
    Column("pases", Float),  # pases completados por partido
)

# Rejilla de xT: una fila por zona del campo (12 x 8, ver `pizarra.metricas.xt`), con
# `columna` de 0 (portería propia) a 11 y `fila` de 0 (banda izquierda del que ataca) a
# 7. `origen` dice con qué datos se entrenó.
xt_rejilla = Table(
    "xt_rejilla",
    metadata,
    Column("columna", Integer, primary_key=True, autoincrement=False),
    Column("fila", Integer, primary_key=True, autoincrement=False),
    Column("xt", Float, nullable=False),
    Column("origen", String, nullable=False),
)
