import pytest
from sqlalchemy import create_engine, func, inspect, select

from pizarra.gold import modelo

COLUMNAS = {
    "seleccion": {"id", "nombre"},
    "jugador": {"id", "nombre", "apodo", "seleccion_id"},
    "partido": {
        "id", "fecha", "fase", "local_id", "visitante_id", "goles_local", "goles_visitante",
        "origen",
    },
    "evento": {
        "id", "partido_id", "indice", "periodo", "minuto", "segundo", "tipo", "subtipo",
        "seleccion_id", "jugador_id", "receptor_id", "x", "y", "fin_x", "fin_y", "fin_z",
        "xg", "xg_propio", "resultado",
    },
    "alineacion": {
        "partido_id", "jugador_id", "seleccion_id", "formacion", "posicion", "dorsal",
    },
    "cambio_tactico": {
        "evento_id", "jugador_id", "partido_id", "seleccion_id", "periodo", "minuto",
        "segundo", "formacion", "posicion", "dorsal",
    },
    "foto_360": {"evento_id", "orden", "partido_id", "companero", "actor", "portero", "x", "y"},
    "area_visible_360": {"evento_id", "partido_id", "poligono"},
}

CLAVES_PRIMARIAS = {
    "seleccion": ["id"],
    "jugador": ["id"],
    "partido": ["id"],
    "evento": ["id"],
    "alineacion": ["partido_id", "jugador_id"],
    "cambio_tactico": ["evento_id", "jugador_id"],
    "foto_360": ["evento_id", "orden"],
    "area_visible_360": ["evento_id"],
}

CLAVES_AJENAS = {
    "seleccion": set(),
    "jugador": {("seleccion_id", "seleccion")},
    "partido": {("local_id", "seleccion"), ("visitante_id", "seleccion")},
    "evento": {
        ("partido_id", "partido"), ("seleccion_id", "seleccion"),
        ("jugador_id", "jugador"), ("receptor_id", "jugador"),
    },
    "alineacion": {
        ("partido_id", "partido"), ("jugador_id", "jugador"), ("seleccion_id", "seleccion"),
    },
    "cambio_tactico": {
        ("evento_id", "evento"), ("jugador_id", "jugador"),
        ("partido_id", "partido"), ("seleccion_id", "seleccion"),
    },
    "foto_360": {("partido_id", "partido")},
    "area_visible_360": {("partido_id", "partido")},
}


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


# Sus columnas y su carga se prueban en `test_metricas_gold.py`.
TABLAS_METRICAS = {
    "metrica_tramo",
    "metrica_partido",
    "red_pases_nodo",
    "red_pases_arista",
    "xt_jugador",
    "xt_seleccion",
    "rivales_superados_jugador",
    "rivales_superados_seleccion",
    "presion_recibir_jugador",
    "linea_defensiva_tramo",
    "xt_rejilla",
    "estilo_seleccion",
}


def test_crea_solo_las_tablas_del_modelo(engine):
    assert set(inspect(engine).get_table_names()) == set(COLUMNAS) | TABLAS_METRICAS


@pytest.mark.parametrize("tabla", COLUMNAS)
def test_columnas_y_claves(engine, tabla):
    inspector = inspect(engine)
    assert {c["name"] for c in inspector.get_columns(tabla)} == COLUMNAS[tabla]
    assert inspector.get_pk_constraint(tabla)["constrained_columns"] == CLAVES_PRIMARIAS[tabla]
    ajenas = {
        (fk["constrained_columns"][0], fk["referred_table"])
        for fk in inspector.get_foreign_keys(tabla)
    }
    assert ajenas == CLAVES_AJENAS[tabla]


def test_todas_las_tablas_estan_en_el_esquema_gold():
    assert {t.schema for t in modelo.metadata.tables.values()} == {"gold"}


def test_crear_tablas_es_idempotente_y_conserva_los_datos(engine):
    preparado = modelo.preparar_engine(engine)
    with preparado.begin() as conexion:
        conexion.execute(modelo.seleccion.insert().values(id=772, nombre="Spain"))

    modelo.crear_tablas(engine)

    with preparado.connect() as conexion:
        total = conexion.execute(select(func.count()).select_from(modelo.seleccion)).scalar()
    assert total == 1
