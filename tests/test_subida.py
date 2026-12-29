"""Partidos subidos (ADR 0010): la final del fixture subida como si fuera un partido nuevo."""

import json
import shutil
from datetime import date

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select, text

from pizarra.api import app as api
from pizarra.consultas import Consultas
from pizarra.gold import metricas, modelo
from pizarra.ingesta import pipeline, subida
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.gold import resultado_eventos
from tests.test_consultas import FINAL, FIXTURES


@pytest.fixture(autouse=True)
def _sin_modelo_xg(monkeypatch):
    # Hermético: no depende de si hay un modelo de xG entrenado en `modelos/`.
    monkeypatch.setattr(subida, "hay_modelo_xg", lambda: False)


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


# --- Validaciones, formatos y fallos (cobertura de `pizarra/ingesta/subida.py`) ---

WYSCOUT = FIXTURES / "wyscout_partido"


def _wyscout(nombre):
    return json.loads((WYSCOUT / nombre).read_text(encoding="utf-8"))


def test_cargar_json_acepta_texto_bytes_y_lo_ya_cargado():
    assert subida._cargar_json('{"a": 1}', "x") == {"a": 1}
    assert subida._cargar_json(b"[1, 2]", "x") == [1, 2]
    assert subida._cargar_json(bytearray(b"[3]"), "x") == [3]
    lista = [1]
    assert subida._cargar_json(lista, "x") is lista
    with pytest.raises(subida.ErrorSubida, match="El fichero de eventos no es un JSON\\."):
        subida._cargar_json(12, "eventos")
    with pytest.raises(subida.ErrorSubida, match="alineaciones no es un JSON válido"):
        subida._cargar_json(b"[" * 200_000, "alineaciones")  # RecursionError también es un 422


def test_un_json_anidado_de_mas_no_es_de_statsbomb():
    dato = []
    for _ in range(25):
        dato = [dato]

    with pytest.raises(subida.ErrorSubida, match="anidamiento"):
        subida._comprobar_nombres(dato, "Eventos")


def test_solo_cuentan_los_nombres_y_no_otros_textos_largos():
    largo = "x" * 81

    subida._comprobar_nombres([{"descripcion": largo, "name": "corto"}], "Eventos")
    for clave in ("name", "player_name", "team_name", "player_nickname"):
        with pytest.raises(subida.ErrorSubida, match="Eventos: hay un nombre de más de 80"):
            subida._comprobar_nombres({"a": [{"b": {clave: largo}}]}, "Eventos")


def test_un_evento_con_los_campos_pero_sin_el_formato_se_rechaza(vacia):
    for cambio in ({"id": 5}, {"type": {"id": 1}}, {"team": {"id": "1", "name": "A"}}, {"team": 3}):
        eventos = json.loads(EVENTOS)
        eventos[0].update(cambio)

        with pytest.raises(subida.ErrorSubida, match="El evento 1 no tiene el formato de StatsBomb"):
            subir(vacia, eventos)


def test_si_faltan_campos_de_varias_filas_las_cita_todas_sin_repetir(vacia):
    eventos = json.loads(EVENTOS)
    for campo in ("id", "minute", "type"):
        del eventos[0][campo]

    with pytest.raises(subida.ErrorSubida) as error:
        subir(vacia, eventos)

    mensaje = str(error.value)
    assert "le faltan id, minute, type" in mensaje
    assert "las filas «Identificador, orden, parte, minuto y segundo», «Tipo de acción»" in mensaje
    assert mensaje.count("«Identificador, orden, parte, minuto y segundo»") == 1


@pytest.mark.parametrize(
    "alineaciones",
    [b'["no soy un equipo"]', b'[{"team_id": "1", "team_name": "A", "lineup": []}]'],
)
def test_una_alineacion_que_no_es_un_equipo_de_statsbomb_se_rechaza(vacia, alineaciones):
    with pytest.raises(subida.ErrorSubida, match="cada equipo necesita"):
        subir(vacia, EVENTOS, alineaciones)


def test_los_metadatos_se_comprueban_y_se_limpian():
    hoy = subida._metadatos(None)
    assert hoy["local"] == hoy["visitante"] == "" and hoy["competicion"] == "Partido subido"
    assert subida._metadatos({"fecha": date(2024, 7, 14)})["fecha"] == "2024-07-14"
    assert subida._metadatos({"fecha": " 2024-07-14 ", "local": "  Spain "})["local"] == "Spain"
    assert subida._metadatos({"competicion": "   "})["competicion"] == "Partido subido"
    with pytest.raises(subida.ErrorSubida, match="`local` debe ser un texto"):
        subida._metadatos({"local": 5})
    with pytest.raises(subida.ErrorSubida, match="AAAA-MM-DD"):
        subida._metadatos({"fecha": 20240714})  # no es un texto


def test_un_fallo_de_silver_fuera_de_pandera_se_explica_en_espanol(vacia, monkeypatch):
    def rompe(eventos):
        raise KeyError("period")

    monkeypatch.setattr(subida, "silver_de_eventos", rompe)

    with pytest.raises(subida.ErrorSubida, match=r"estructura de StatsBomb \(KeyError: 'period'\)"):
        subir(vacia)
    assert contar(vacia, modelo.partido) == 0


def _alineacion_de(*equipos):
    return pd.DataFrame(
        [{"seleccion_id": i, "seleccion": n} for i, n in equipos for _ in range(2)]
    )


def test_los_equipos_salen_de_los_onces_y_se_comprueban():
    alineacion = _alineacion_de((1, "Spain"), (2, "England"))
    eventos = pd.DataFrame({"team_id": [1, 2, None]})
    alineaciones = [{"team_id": 1}, {"team_id": 2}]
    metadatos = {"local": "", "visitante": ""}

    assert subida._equipos(eventos, alineacion, alineaciones, metadatos) == [
        (1, "Spain"),
        (2, "England"),
    ]
    al_reves = {"local": "ENGLAND", "visitante": "spain"}
    assert subida._equipos(eventos, alineacion, alineaciones, al_reves)[0] == (2, "England")

    with pytest.raises(subida.ErrorSubida, match="y hay 1"):
        subida._equipos(eventos, _alineacion_de((1, "Spain")), alineaciones, metadatos)
    with pytest.raises(subida.ErrorSubida, match="y hay 3"):
        subida._equipos(
            eventos, _alineacion_de((1, "A"), (2, "B"), (3, "C")), alineaciones, metadatos
        )
    with pytest.raises(subida.ErrorSubida, match="equipo que no tiene once inicial"):
        subida._equipos(pd.DataFrame({"team_id": [1, 9]}), alineacion, alineaciones, metadatos)
    with pytest.raises(subida.ErrorSubida, match="no son del mismo partido"):
        subida._equipos(eventos, alineacion, [{"team_id": 1}, {"team_id": 3}], metadatos)


def test_el_marcador_cuenta_goles_y_propias_puertas_pero_no_la_tanda():
    eventos = pd.DataFrame(
        {
            "period": [1, 2, 2, 3, 5, 5],
            "team_id": [1, 1, 2, 2, 1, 1],
            "tipo": ["Shot", "Shot", "Own Goal For", "Shot", "Shot", "Own Goal For"],
            "shot_outcome": ["Goal", "Saved", None, "Goal", "Goal", None],
        }
    )

    assert subida._marcador(eventos, 1) == 1  # un gol de juego; la tanda no cuenta
    assert subida._marcador(eventos, 2) == 2  # su gol y la propia puerta del rival


def test_el_marcador_sin_columna_de_resultado_solo_cuenta_propias_puertas():
    eventos = pd.DataFrame(
        {"period": [1, 1], "team_id": [1, 2], "tipo": ["Pass", "Own Goal For"]}
    )

    assert subida._marcador(eventos, 1) == 0
    assert subida._marcador(eventos, 2) == 1


def test_sin_ids_libres_no_se_puede_subir(vacia, monkeypatch):
    monkeypatch.setattr(subida, "ID_MAXIMO", subida.ID_INICIAL - 1)

    with modelo.preparar_engine(vacia).begin() as conexion:
        with pytest.raises(subida.ErrorSubida, match="No quedan identificadores libres"):
            subida._siguiente_id(conexion)
    with pytest.raises(subida.ErrorSubida, match="No quedan identificadores libres"):
        subir(vacia)
    assert contar(vacia, modelo.partido) == 0


def test_los_ids_de_evento_se_renombran_igual_en_eventos_alineacion_y_cambios():
    eventos = pd.DataFrame({"id": ["a", "b"]})
    alineacion = pd.DataFrame({"evento_id": ["a", "a"], "x": [1, 2]})
    cambios = pd.DataFrame({"evento_id": ["b"]})

    ev, al, ca = subida._renombrar_eventos(7, eventos, alineacion, cambios)
    otra, _, _ = subida._renombrar_eventos(8, eventos, alineacion, cambios)

    assert set(ev["id"]).isdisjoint({"a", "b"}) and ev["id"].nunique() == 2
    assert list(al["evento_id"]) == [ev["id"][0]] * 2
    assert list(ca["evento_id"]) == [ev["id"][1]]
    assert list(ev["id"]) == list(subida._renombrar_eventos(7, eventos, alineacion, cambios)[0]["id"])
    assert set(ev["id"]).isdisjoint(otra["id"])  # cada partido, ids propios
    assert list(eventos["id"]) == ["a", "b"]  # no toca lo recibido


def test_renombrar_sin_columna_evento_id_deja_las_tablas_como_estan():
    eventos = pd.DataFrame({"id": ["a"]})
    alineacion = pd.DataFrame({"x": [1]})
    cambios = pd.DataFrame({"y": [2]})

    _, al, ca = subida._renombrar_eventos(7, eventos, alineacion, cambios)

    assert al.equals(alineacion) and ca.equals(cambios)


def test_de_wyscout_devuelve_eventos_y_alineaciones_de_statsbomb():
    eventos, alineaciones = subida.de_wyscout(
        _wyscout("eventos.json"), _wyscout("partido.json"), _wyscout("jugadores.json")
    )
    como_lista, _ = subida.de_wyscout(
        json.dumps(_wyscout("eventos.json")),
        [_wyscout("partido.json")],
        json.dumps(_wyscout("jugadores.json")).encode(),
    )

    assert eventos and all("type" in e and "period" in e for e in eventos)
    assert len(alineaciones) == 2 and all(a["lineup"] for a in alineaciones)
    assert como_lista == eventos


@pytest.mark.parametrize(
    ("eventos", "partido", "jugadores", "motivo"),
    [
        ({"no": "lista"}, {}, [], "deben ser una lista"),
        ([], {}, "{}", "deben ser una lista"),
        ([], [{}, {}], [], "entrada de `matches`"),
        ([], b'"texto"', [], "entrada de `matches`"),
        ([], 5, [], "partido no es un JSON"),
        ([{"x": 1}], {}, [], "no parecen de Wyscout"),
    ],
)
def test_de_wyscout_rechaza_ficheros_que_no_lo_son(eventos, partido, jugadores, motivo):
    with pytest.raises(subida.ErrorSubida, match=motivo):
        subida.de_wyscout(eventos, partido, jugadores)


@pytest.mark.parametrize(
    ("eventos", "formato"),
    [
        ([{"eventName": "Pass", "matchPeriod": "1H"}], "wyscout"),
        ([{"type": {"name": "Pass"}, "period": 1}], "statsbomb"),
        ([{"type": "Pass", "period": 1}], None),
        ([{"eventName": "Pass"}], None),
        (["texto"], None),
        ([], None),
        ({"eventName": "Pass", "matchPeriod": "1H"}, None),
    ],
)
def test_detectar_formato_por_el_primer_evento(eventos, formato):
    assert subida._detectar_formato(eventos) == formato


def test_valor_y_tiene_recorren_diccionarios_sin_romperse():
    evento = {"duel": {"type": {"name": "Tackle"}}, "pass": None, "texto": "x"}

    assert subida._valor(evento, "duel", "type", "name") == "Tackle"
    assert subida._valor(evento, "pass", "outcome") is None
    assert subida._valor(evento, "texto", "name") is None  # un texto no es un diccionario
    assert subida._valor(evento, "falta") is None
    assert subida._valor(5, "a") is None
    assert subida._tiene(evento, "duel") and not subida._tiene(evento, "pass")


def _por_nombre(metricas):
    return {m["metrica"]: m for m in metricas}


def test_sin_eventos_ninguna_metrica_es_calculable_y_dice_por_que():
    metricas = subida._metricas_calculables([])

    assert [m["metrica"] for m in metricas] == [
        "PPDA",
        "Field tilt",
        "xT",
        "xG",
        "Red de pases",
        "Altura de recuperación",
    ]
    assert not any(m["calculable"] for m in metricas)
    assert [m["motivo"] for m in metricas] == [
        "sin pases o sin acciones defensivas con posición",
        "sin pases completados con posición",
        "sin pases ni conducciones con posición final",
        "sin tiros",
        "sin receptor del pase",
        "sin recuperaciones con posición",
    ]


def test_con_todo_lo_necesario_todas_las_metricas_son_calculables():
    eventos = [
        {
            "type": {"name": "Pass"},
            "location": [10, 10],
            "pass": {"end_location": [20, 20], "recipient": {"name": "X"}},
        },
        {"type": {"name": "Carry"}, "location": [20, 20], "carry": {"end_location": [30, 30]}},
        {"type": {"name": "Interception"}, "location": [60, 40]},
        {"type": {"name": "Ball Recovery"}, "location": [50, 40]},
        {"type": {"name": "Shot"}, "shot": {"statsbomb_xg": 0.1}},
    ]

    metricas = subida._metricas_calculables(eventos)

    assert all(m["calculable"] and m["motivo"] is None for m in metricas)


def test_cada_metrica_depende_de_sus_propios_datos():
    pase_fallado = {
        "type": {"name": "Pass"},
        "location": [10, 10],
        "pass": {"outcome": {"name": "Incomplete"}},
    }
    placaje = {
        "type": {"name": "Duel"},
        "location": [60, 40],
        "duel": {"type": {"name": "Tackle"}},
    }
    otro_duelo = {"type": {"name": "Duel"}, "location": [60, 40], "duel": {"type": {"name": "Aerial"}}}
    tiro_sin_xg = {"type": {"name": "Shot"}, "shot": {}}

    por = _por_nombre(subida._metricas_calculables([pase_fallado, placaje, tiro_sin_xg]))
    assert por["PPDA"]["calculable"]  # un pase con posición y un placaje
    assert not por["Field tilt"]["calculable"]  # el único pase falló
    assert not por["xT"]["calculable"]  # sin posición final
    assert por["xG"] == {"metrica": "xG", "calculable": False, "motivo": "sin xG"}
    assert not por["Red de pases"]["calculable"]
    assert not por["Altura de recuperación"]["calculable"]

    sin_defensa = _por_nombre(subida._metricas_calculables([pase_fallado, otro_duelo]))
    assert not sin_defensa["PPDA"]["calculable"]  # un duelo aéreo no es una acción defensiva


def test_comprobar_un_partido_de_statsbomb_no_guarda_nada(vacia):
    resultado = subida.comprobar_subido(EVENTOS, ALINEACIONES)

    assert resultado["formato"] == "statsbomb"
    assert sorted(resultado["equipos"]) == ["England", "Spain"]
    assert resultado["eventos"] == 3304
    por = _por_nombre(resultado["metricas"])
    assert len(por) == 6 and por["xG"]["calculable"] and por["PPDA"]["motivo"] is None
    assert contar(vacia, modelo.partido) == 0


def test_comprobar_un_partido_de_wyscout_no_trae_xg():
    resultado = subida.comprobar_subido(
        _wyscout("eventos.json"),
        partido=_wyscout("partido.json"),
        jugadores=_wyscout("jugadores.json"),
    )

    assert resultado["formato"] == "wyscout"
    assert len(resultado["equipos"]) == 2
    assert not _por_nombre(resultado["metricas"])["xG"]["calculable"]


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        ({"eventos": b'[{"a": 1}]'}, "ningún formato conocido"),
        ({"eventos": b"[]"}, "ningún formato conocido"),
        ({"eventos": EVENTOS}, "falta el fichero de alineaciones"),
        (
            {"eventos": json.dumps([{"eventName": "Pass", "matchPeriod": "1H"}])},
            "falta el fichero de partido, jugadores",
        ),
        (
            {
                "eventos": json.dumps([{"eventName": "Pass", "matchPeriod": "1H"}]),
                "partido": {},
            },
            "falta el fichero de jugadores",
        ),
    ],
)
def test_comprobar_dice_que_falta(argumentos, motivo):
    with pytest.raises(subida.ErrorSubida, match=motivo):
        subida.comprobar_subido(**argumentos)


def test_comprobar_exige_dos_onces_iniciales(monkeypatch):
    una = pd.DataFrame({"seleccion": ["Spain", "Spain", None]})
    monkeypatch.setattr(subida, "_silver", lambda eventos: (None, una, None))

    with pytest.raises(subida.ErrorSubida, match="y hay 1"):
        subida.comprobar_subido(EVENTOS, ALINEACIONES)


def test_si_no_se_puede_escribir_el_silver_se_deshace_la_subida(engine, monkeypatch, tmp_path):
    antes = filas(engine)

    def sin_disco(self, *args, **kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(pd.DataFrame, "to_pickle", sin_disco)

    with pytest.raises(subida.ErrorSubida, match="guardar el partido en el disco"):
        subir(engine, base=tmp_path)

    assert filas(engine) == antes
    assert not list(tmp_path.rglob("*.pkl"))


def test_si_la_base_no_deja_borrar_el_error_lo_dice(engine, monkeypatch):
    def rompe(engine, partido_id):
        raise subida.SQLAlchemyError("solo lectura")

    monkeypatch.setattr(subida, "_borrar_de_gold", rompe)

    with pytest.raises(subida.ErrorSubida, match="PIZARRA_DB_URL_ESCRITURA") as error:
        subida.borrar_subido(engine, subida.ID_INICIAL)

    assert isinstance(error.value.__cause__, subida.SQLAlchemyError)
