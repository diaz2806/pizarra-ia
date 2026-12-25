"""Partidos subidos (ADR 0010): la final del fixture subida como si fuera un partido nuevo."""

import json
import shutil

import pytest
from sqlalchemy import create_engine, func, select, text

from pizarra.api import app as api
from pizarra.consultas import Consultas
from pizarra.gold import metricas, modelo
from pizarra.ingesta import pipeline, subida
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.gold import resultado_eventos
from tests.test_consultas import FINAL, FIXTURES

METADATOS = {
    "local": "Spain",
    "visitante": "England",
    "fecha": "2024-07-14",
    "competicion": "Euro 2024 (subida)",
}
EVENTOS = (FIXTURES / f"eventos_{FINAL}.json").read_bytes()
ALINEACIONES = (FIXTURES / f"alineaciones_{FINAL}.json").read_bytes()
TABLAS = (modelo.partido, modelo.evento, modelo.alineacion, metricas.metrica_tramo)


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    pipeline.transformar_partido(base, FINAL)
    return base


@pytest.fixture
def engine(base):
    """Gold con la final de la Euro, con su id original."""
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    yield engine
    engine.dispose()


@pytest.fixture
def vacia():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def contar(engine, tabla):
    with modelo.preparar_engine(engine).connect() as conexion:
        return conexion.execute(select(func.count()).select_from(tabla)).scalar()


def filas(engine):
    return {tabla.name: contar(engine, tabla) for tabla in TABLAS}


def sin_ids(dato):
    """Lo mismo sin `partido_id` (cambia al subir) y sin `fuente`."""
    if isinstance(dato, dict):
        return {k: sin_ids(v) for k, v in dato.items() if k not in ("partido_id", "fuente")}
    if isinstance(dato, list):
        return [sin_ids(v) for v in dato]
    return dato


def subir(engine, eventos=EVENTOS, alineaciones=ALINEACIONES, metadatos=METADATOS, **opciones):
    return subida.ingerir_subido(engine, eventos, alineaciones, metadatos, **opciones)


def test_la_final_subida_da_las_mismas_cifras(engine):
    # En la misma base que la original: también prueba el choque de ids de evento.
    nuevo = subir(engine)
    consultas = Consultas(engine)

    assert nuevo == subida.ID_INICIAL
    for metodo in ("metricas_partido", "metricas_tramos", "resumen_partido"):
        original = getattr(consultas, metodo)(FINAL)
        subido = getattr(consultas, metodo)(nuevo)
        assert subido["datos"], metodo
        assert sin_ids(subido) == sin_ids(original), metodo
    original, subido = consultas.partido(FINAL)["datos"], consultas.partido(nuevo)["datos"]
    for campo in ("fecha", "local", "visitante", "goles_local", "goles_visitante"):
        assert subido[campo] == original[campo]
    assert subido["origen"] == "subido" and original["origen"] == "euro2024"
    assert subido["fase"] == METADATOS["competicion"]


def test_las_alertas_del_observador_salen_iguales(vacia, base, tmp_path):
    nuevo = subir(vacia, base=tmp_path)

    def alertas(carpeta, partido_id):
        eventos = pipeline.leer_eventos_silver(carpeta, partido_id)
        return list(api._alertas(eventos.assign(resultado=resultado_eventos(eventos))))

    def sin_ids_de_evento(lista):
        # Los eventos de un partido subido se renombran siempre (ids propios).
        return [
            (a.minuto, a.segundo, a.tipo, a.seleccion, a.descripcion,
             {k: v for k, v in a.datos.items() if k not in ("evento_id", "evento_ids")})
            for a in lista
        ]

    originales = alertas(base, FINAL)
    assert originales
    assert sin_ids_de_evento(alertas(tmp_path, nuevo)) == sin_ids_de_evento(originales)


def test_el_marcador_sale_de_los_eventos(vacia):
    nuevo = subir(vacia)
    partido = Consultas(vacia).partido(nuevo)["datos"]

    assert (partido["local"], partido["visitante"]) == ("Spain", "England")
    assert (partido["goles_local"], partido["goles_visitante"]) == (2, 1)


def test_si_el_formulario_los_nombra_al_reves_cambia_el_local(vacia):
    nuevo = subir(vacia, metadatos={**METADATOS, "local": "england", "visitante": "SPAIN"})

    assert Consultas(vacia).partido(nuevo)["datos"]["local"] == "England"


def test_los_metadatos_que_faltan_se_rellenan(vacia):
    nuevo = subir(vacia, metadatos={})
    partido = Consultas(vacia).partido(nuevo)["datos"]

    assert partido["fase"] == subida.COMPETICION_POR_DEFECTO and partido["fecha"]


def test_los_ids_son_consecutivos_desde_dos_mil_millones(vacia):
    primero, segundo = subir(vacia), subir(vacia)

    assert (primero, segundo) == (subida.ID_INICIAL, subida.ID_INICIAL + 1)
    assert segundo < 2**31 - 1


def test_acepta_la_lista_ya_cargada(vacia):
    nuevo = subir(vacia, json.loads(EVENTOS), json.loads(ALINEACIONES))

    assert nuevo == subida.ID_INICIAL


@pytest.mark.parametrize(
    ("eventos", "alineaciones", "metadatos", "motivo"),
    [
        (b"esto no es json", ALINEACIONES, METADATOS, "no es un JSON válido"),
        (b'{"a": 1}', ALINEACIONES, METADATOS, "se esperaba una lista de eventos"),
        (b"[]", ALINEACIONES, METADATOS, "se esperaba una lista de eventos"),
        (b'[{"id": "x"}]', ALINEACIONES, METADATOS, "le faltan index"),
        (b'["a"]', ALINEACIONES, METADATOS, "no es un objeto"),
        (EVENTOS, b'{"a": 1}', METADATOS, "Las alineaciones no son de StatsBomb"),
        (EVENTOS, b'[{"team_id": 1}]', METADATOS, "necesita"),
        (EVENTOS, b'[{"team_id": 1, "team_name": "A", "lineup": []}]', METADATOS, "mismo partido"),
        (EVENTOS, ALINEACIONES, {**METADATOS, "fecha": "ayer"}, "AAAA-MM-DD"),
        (EVENTOS, ALINEACIONES, {**METADATOS, "local": "x" * 81}, "más de 80 caracteres"),
        (EVENTOS, ALINEACIONES, {**METADATOS, "competicion": "x" * 81}, "más de 80 caracteres"),
    ],
)
def test_rechaza_lo_que_no_es_de_statsbomb(vacia, eventos, alineaciones, metadatos, motivo):
    with pytest.raises(subida.ErrorSubida, match=motivo):
        subir(vacia, eventos, alineaciones, metadatos)

    assert contar(vacia, modelo.partido) == 0


@pytest.mark.parametrize(
    ("campo", "fila"),
    [
        ("period", "Identificador, orden, parte, minuto y segundo"),
        ("type", "Tipo de acción"),
        ("team", "Equipo y jugador"),
    ],
)
def test_el_campo_que_falta_cita_su_fila_de_la_tabla(vacia, campo, fila):
    """T1303: el 422 dice qué fila de `docs/formato-mi-partido.md` falla."""
    eventos = json.loads(EVENTOS)
    del eventos[2][campo]

    with pytest.raises(subida.ErrorSubida) as error:
        subir(vacia, eventos, ALINEACIONES)

    mensaje = str(error.value)
    assert f"al evento 3 le faltan {campo}" in mensaje
    assert "docs/formato-mi-partido.md" in mensaje
    assert f"«{fila}»" in mensaje


def test_cada_fila_citada_existe_en_la_tabla_del_documento():
    """Si se renombra una fila del documento, el error no puede citar una que ya no existe."""
    documento = (FIXTURES.parents[1] / "docs" / "formato-mi-partido.md").read_text(encoding="utf-8")
    for fila in set(subida.FILA_DE_CAMPO_EVENTO.values()):
        assert f"| {fila}" in documento  # «Tipo de acción» sigue con unos ejemplos entre paréntesis
    assert "Alineaciones" in documento


def test_las_alineaciones_sin_un_campo_citan_el_documento(vacia):
    with pytest.raises(subida.ErrorSubida) as error:
        subir(vacia, EVENTOS, b'[{"team_id": 1, "team_name": "A"}]')

    mensaje = str(error.value)
    assert "`lineup`" in mensaje
    assert "docs/formato-mi-partido.md" in mensaje
    assert "«Alineaciones»" in mensaje


def test_rechaza_un_fichero_demasiado_grande(vacia, monkeypatch):
    monkeypatch.setattr(subida, "MAX_BYTES", 1000)

    with pytest.raises(subida.ErrorSubida, match="eventos ocupa más de"):
        subir(vacia)
    with pytest.raises(subida.ErrorSubida, match="alineaciones ocupa más de"):
        subir(vacia, eventos=b"[]")
    assert contar(vacia, modelo.partido) == 0


def test_rechaza_un_partido_con_demasiados_eventos(vacia, monkeypatch):
    monkeypatch.setattr(subida, "MAX_EVENTOS", 100)

    with pytest.raises(subida.ErrorSubida, match="tiene 3304 eventos y el máximo es 100"):
        subir(vacia)


@pytest.mark.parametrize("donde", ["jugador", "equipo", "alineacion"])
def test_rechaza_nombres_larguisimos(vacia, donde):
    eventos, alineaciones = json.loads(EVENTOS), json.loads(ALINEACIONES)
    if donde == "jugador":
        evento = next(e for e in eventos if "player" in e)
        evento["player"]["name"] = "J" * 81
    elif donde == "equipo":
        eventos[5]["team"]["name"] = "E" * 81
    else:
        alineaciones[0]["lineup"][0]["player_name"] = "A" * 81

    with pytest.raises(subida.ErrorSubida, match="más de 80 caracteres"):
        subir(vacia, eventos, alineaciones)
    assert contar(vacia, modelo.partido) == 0


def test_un_evento_fuera_del_campo_no_pasa_pandera(vacia):
    eventos = json.loads(EVENTOS)
    evento = next(e for e in eventos if "location" in e)
    evento["location"] = [500.0, 10.0]

    with pytest.raises(subida.ErrorSubida, match="validación de Silver"):
        subir(vacia, eventos)
    assert contar(vacia, modelo.evento) == 0


def test_no_admite_mas_de_los_subidos_permitidos(vacia, monkeypatch):
    monkeypatch.setattr(subida, "MAX_SUBIDOS", 2)
    subir(vacia)
    subir(vacia)

    with pytest.raises(subida.ErrorSubida, match="Ya hay 2 partidos subidos"):
        subir(vacia)
    assert contar(vacia, modelo.partido) == 2


def test_si_fallan_las_metricas_no_queda_nada(engine, monkeypatch, tmp_path):
    antes = filas(engine)

    def falla(*args):
        raise ValueError("fallo de prueba")

    # El partido ya está cargado cuando se calculan las métricas.
    monkeypatch.setattr(subida, "calcular_y_cargar_metricas", falla)
    with pytest.raises(subida.ErrorSubida, match="fallo de prueba"):
        subir(engine, base=tmp_path)

    assert filas(engine) == antes
    assert not list(tmp_path.rglob("*.pkl"))


def test_si_falla_la_base_a_mitad_no_queda_nada(engine, monkeypatch):
    original = subida.cargar_partido

    def carga_y_rompe(*args, **kwargs):
        original(*args, **kwargs)
        raise subida.SQLAlchemyError("caída")

    monkeypatch.setattr(subida, "cargar_partido", carga_y_rompe)
    antes = filas(engine)
    with pytest.raises(subida.ErrorSubida, match="nada a medias"):
        subir(engine)

    assert filas(engine) == antes


def test_no_se_puede_borrar_un_partido_de_la_euro(engine):
    antes = filas(engine)

    with pytest.raises(subida.ErrorSubida, match="Solo se pueden borrar"):
        subida.borrar_subido(engine, FINAL)
    with pytest.raises(subida.ErrorSubida, match="No existe"):
        subida.borrar_subido(engine, 12345)

    assert filas(engine) == antes


def test_borrar_un_subido_lo_quita_todo_y_deja_la_euro(engine, tmp_path):
    antes = filas(engine)
    nuevo = subir(engine, base=tmp_path)
    assert filas(engine) != antes and list(tmp_path.rglob("*.pkl"))

    subida.borrar_subido(engine, nuevo, base=tmp_path)

    assert filas(engine) == antes
    assert not list(tmp_path.rglob("*.pkl"))


def test_listar_partidos_filtra_por_origen(engine):
    nuevo = subir(engine)
    consultas = Consultas(engine)

    assert [p["id"] for p in consultas.listar_partidos()["datos"]] == [FINAL]
    assert [p["id"] for p in consultas.listar_partidos(origen="subido")["datos"]] == [nuevo]
    assert [p["id"] for p in consultas.listar_partidos(origen="todos")["datos"]] == [FINAL, nuevo]
    assert consultas.listar_partidos(origen="subido", fase="Final")["datos"] == []
    with pytest.raises(ValueError, match="origen"):
        consultas.listar_partidos(origen="otro")


def test_lo_subido_no_entra_en_las_cifras_del_torneo(engine):
    consultas = Consultas(engine)
    antes = (consultas.ranking_torneo(), consultas.goleadores_torneo())
    subir(engine)

    assert (consultas.ranking_torneo(), consultas.goleadores_torneo()) == antes


def test_crear_tablas_anade_origen_a_una_base_antigua():
    engine = create_engine("sqlite://")
    with engine.begin() as conexion:
        conexion.execute(
            text(
                "CREATE TABLE partido (id INTEGER PRIMARY KEY, fecha DATE NOT NULL, "
                "fase VARCHAR NOT NULL, local_id INTEGER NOT NULL, "
                "visitante_id INTEGER NOT NULL, goles_local INTEGER NOT NULL, "
                "goles_visitante INTEGER NOT NULL)"
            )
        )
        conexion.execute(text("INSERT INTO partido VALUES (1, '2024-07-14', 'Final', 1, 2, 2, 1)"))

    modelo.crear_tablas(engine)
    modelo.crear_tablas(engine)  # repetirlo no rompe nada

    with engine.connect() as conexion:
        assert conexion.execute(text("SELECT origen FROM partido")).scalars().all() == ["euro2024"]


def test_un_partido_subido_nunca_ocupa_los_ids_de_evento_originales(vacia, base, tmp_path):
    # Revisión del 25/12: subir la final antes de que el DAG la cargue rompía luego la
    # carga de la Euro (UNIQUE en evento.id).
    nuevo = subir(vacia, base=tmp_path)
    originales = set(pipeline.leer_eventos_silver(base, FINAL)["id"])
    with modelo.preparar_engine(vacia).connect() as conexion:
        subidos = set(
            conexion.execute(
                select(modelo.evento.c.id).where(modelo.evento.c.partido_id == nuevo)
            ).scalars()
        )

    assert subidos and not subidos & originales
