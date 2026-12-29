"""Seguimiento de PFF FC (ADR 0020): lectura, coordenadas, cruce, Gold y métricas."""

import bz2
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import modelo
from pizarra.ingesta import pff
from pizarra.metricas import seguimiento as s

CARPETA = Path(__file__).parent / "fixtures" / "pff"


@pytest.fixture(scope="module")
def meta():
    return pff.leer_metadata(CARPETA / "metadata_3812.json")


@pytest.fixture(scope="module")
def todos():
    return pff.leer_partido(CARPETA / "3812.jsonl", cada=1)


# --- lectura ---


def test_metadata_y_rosters(meta):
    assert meta["id"] == 3812 and meta["fecha"] == "2022-11-21"
    assert (meta["local"], meta["visitante"]) == ("Senegal", "Netherlands")
    assert meta["local_empieza_izquierda"] is False
    rosters = pff.leer_rosters(CARPETA / "rosters_3812.json")
    dia = next(j for j in rosters if j["nombre"] == "Boulaye Dia")
    assert (dia["equipo_id"], dia["dorsal"], dia["portero"]) == ("372", 9, False)
    assert any(j["portero"] for j in rosters)


def test_se_queda_uno_de_cada_n_y_se_lee_bz2(tmp_path, todos):
    comprimido = tmp_path / "3812.jsonl.bz2"
    comprimido.write_bytes(bz2.compress((CARPETA / "3812.jsonl").read_bytes()))
    cada_seis = pff.leer_partido(comprimido)
    assert len(todos) == 30
    assert [f["frameNum"] for f in cada_seis] == [f["frameNum"] for f in todos[::6]]


def test_lineas_vacias_y_sin_periodo_se_saltan():
    lineas = ['{"period": null}', "", '{"period": 1, "frameNum": 3}']
    assert [f["frameNum"] for f in pff.fotogramas(lineas, cada=1)] == [3]


# --- coordenadas ---


def test_a_statsbomb_en_los_dos_sentidos():
    assert pff.a_statsbomb(0, 0, True) == (60.0, 40.0)
    assert pff.a_statsbomb(52.5, 34, True) == (120.0, 0.0)  # esquina rival, banda izquierda
    assert pff.a_statsbomb(52.5, 34, False) == (0.0, 80.0)  # para el otro, su esquina


@pytest.mark.parametrize(
    "inicio, prorroga, esperado",
    [
        (False, None, [False, True, False, True]),
        (True, None, [True, False, True, False]),
        (True, False, [True, False, False, True]),
    ],
)
def test_sentido_de_ataque_por_periodo(inicio, prorroga, esperado):
    meta = {"local_empieza_izquierda": inicio, "local_empieza_izquierda_prorroga": prorroga}
    assert [pff.local_ataca_derecha(meta, p) for p in (1, 2, 3, 4)] == esperado


def test_filas_con_cada_seleccion_en_sus_coordenadas(meta, todos):
    filas = pff.filas_de_seguimiento(meta, 7, todos)
    saque = filas[0]
    assert saque["t"] == 0.0 and saque["periodo"] == 1 and saque["partido_id"] == 7
    assert len(saque["local"]) == 11 and len(saque["visitante"]) == 11
    # Al saque cada selección está en su campo: x < 60 en sus coordenadas.
    assert all(x <= 63 for _, x, _ in saque["local"] + saque["visitante"])
    assert min(x for _, x, _ in saque["local"]) < 20  # su portero, junto a su portería
    assert saque["balon_x"] == pytest.approx(60, abs=4)  # el balón, en el centro
    segunda = next(f for f in filas if f["periodo"] == 2)
    assert segunda["t"] >= 2700


def test_invertido_cambia_local_y_visitante(meta, todos):
    normal = pff.filas_de_seguimiento(meta, 7, todos[:1])[0]
    al_reves = pff.filas_de_seguimiento(meta, 7, todos[:1], invertido=True)[0]
    assert al_reves["local"] == normal["visitante"]
    assert (al_reves["balon_x"], al_reves["balon_y"]) == (
        pytest.approx(120 - normal["balon_x"]),
        pytest.approx(80 - normal["balon_y"]),
    )


def test_sin_balon_ni_suavizado_y_un_instante_repetido():
    meta = {"local_empieza_izquierda": True, "local_empieza_izquierda_prorroga": None}
    fotograma = {
        "period": 1,
        "periodGameClockTime": 10.0,
        "homePlayers": [{"jerseyNum": "7", "x": 0, "y": 0}, {"jerseyNum": "", "x": 1, "y": 1}],
        "awayPlayers": [],
        "balls": {"x": None},
    }
    filas = pff.filas_de_seguimiento(meta, 1, [fotograma, dict(fotograma)])
    assert len(filas) == 1
    assert filas[0]["local"] == [[7, 60.0, 40.0]]
    assert (filas[0]["balon_x"], filas[0]["balon_y"]) == (None, None)


# --- cruce con StatsBomb ---


def test_el_partido_de_statsbomb_por_fecha_y_selecciones(meta):
    partidos = [
        {"id": 1, "fecha": "2022-11-21", "local": "England", "visitante": "Iran"},
        {"id": 2, "fecha": "2022-11-21", "local": "Senegal", "visitante": "Netherlands"},
    ]
    assert pff.partido_de_statsbomb(meta, partidos) == (2, False)
    al_reves = [{"id": 3, "fecha": "2022-11-21", "local": "Netherlands", "visitante": "Senegal"}]
    assert pff.partido_de_statsbomb(meta, al_reves) == (3, True)
    assert pff.partido_de_statsbomb(meta, [{**partidos[1], "fecha": "2022-11-22"}]) is None


def test_los_alias_y_las_tildes_cuadran():
    meta = {"fecha": "2022-12-05", "local": "Japan", "visitante": "Korea Republic"}
    partidos = [{"id": 9, "fecha": "2022-12-05", "local": "Japan", "visitante": "South Korea"}]
    assert pff.partido_de_statsbomb(meta, partidos) == (9, False)
    assert pff._normal("Côte d'Ivoire") == "cote d'ivoire"


def test_jugadores_con_su_seleccion_y_su_id_de_statsbomb(meta):
    rosters = pff.leer_rosters(CARPETA / "rosters_3812.json")
    rosters.append(dict(rosters[0]))  # repetido: se queda uno
    rosters.append({"equipo_id": "999", "dorsal": 1, "nombre": "Otro", "portero": False})
    alineacion = [{"seleccion_id": 10, "dorsal": 9, "jugador_id": 5555}]
    filas = pff.jugadores_de_seguimiento(meta, rosters, 7, (10, 20), False, alineacion)
    dia = next(f for f in filas if f["nombre"] == "Boulaye Dia")
    assert (dia["seleccion_id"], dia["dorsal"], dia["jugador_id"]) == (10, 9, 5555)
    assert len(filas) == len({(f["seleccion_id"], f["dorsal"]) for f in filas}) == len(rosters) - 2
    invertido = pff.jugadores_de_seguimiento(meta, rosters, 7, (10, 20), True)
    assert next(f for f in invertido if f["nombre"] == "Boulaye Dia")["seleccion_id"] == 20


def test_guardar_sustituye_el_seguimiento(meta, todos):
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    with engine.begin() as conexion:
        conexion.execute(modelo.seleccion.insert(), [{"id": 10, "nombre": "Senegal"}, {"id": 20, "nombre": "Netherlands"}])
        conexion.execute(
            modelo.partido.insert(),
            [{"id": 7, "fecha": date(2022, 11, 21), "fase": "Group Stage", "local_id": 10, "visitante_id": 20, "goles_local": 0, "goles_visitante": 2}],
        )
    filas = pff.filas_de_seguimiento(meta, 7, todos)
    jugadores = pff.jugadores_de_seguimiento(meta, pff.leer_rosters(CARPETA / "rosters_3812.json"), 7, (10, 20), False)
    pff.guardar_seguimiento(engine, 7, filas, jugadores, lote=7)
    pff.guardar_seguimiento(engine, 7, filas, jugadores)
    with engine.connect() as conexion:
        assert conexion.scalar(select(func.count()).select_from(modelo.seguimiento)) == len(filas)
        assert conexion.scalar(select(func.count()).select_from(modelo.seguimiento_jugador)) == len(jugadores)
        guardada = conexion.execute(select(modelo.seguimiento).order_by(modelo.seguimiento.c.t)).first()
    assert guardada.local == filas[0]["local"]
    pff.guardar_seguimiento(engine, 7, [], [])


# --- métricas ---


def test_forma_sin_el_portero():
    jugadores = [[1, 5, 40], [4, 30, 10], [5, 32, 30], [6, 31, 50], [3, 29, 70], [8, 50, 40], [9, 70, 40]]
    bloque = s.forma(jugadores, porteros={1})
    assert bloque["largo"] == pytest.approx((70 - 29) * 105 / 120, abs=0.05)
    assert bloque["ancho"] == pytest.approx(60 * 68 / 80, abs=0.05)
    assert bloque["linea"] == pytest.approx((29 + 30 + 31 + 32) / 4 * 105 / 120, abs=0.05)
    assert (bloque["x_min"], bloque["y_max"]) == (29, 70)
    # Sin saber quién es el portero, se quita al más retrasado.
    assert s.forma(jugadores) == bloque


def test_forma_con_pocos_jugadores_es_none():
    assert s.forma([[1, 5, 40], [2, 30, 40], [3, 40, 40], [4, 50, 40]], porteros={1}) is None
    assert s.forma([]) is None


def test_presion_al_que_lleva_el_balon():
    local = [[10, 60, 40], [8, 80, 40]]
    # El visitante, en sus coordenadas: (57, 38) es (63, 42) en las del local.
    visitante = [[4, 57, 38], [5, 20, 20]]
    assert s.presion(local, visitante, (60.5, 40)) == {"lado": "local", "dorsal": 10, "rivales": 1}
    assert s.presion(local, visitante, (40, 40)) is None  # nadie a menos de 2 m
    assert s.presion(local, visitante, (None, None)) is None
    assert s.presion([], [], (60, 40)) is None
    assert s.presion(local, visitante, None) is None


# --- carpeta de PFF ---


def _carpeta(tmp_path):
    import shutil

    (tmp_path / "tracking").mkdir()
    (tmp_path / "metadata").mkdir()
    (tmp_path / "roster").mkdir()  # como en la carpeta de Gradient Sports
    datos = (CARPETA / "3812.jsonl").read_bytes()
    (tmp_path / "tracking" / "3812.jsonl.bz2").write_bytes(bz2.compress(datos))
    shutil.copy(CARPETA / "metadata_3812.json", tmp_path / "metadata" / "3812.json")
    shutil.copy(CARPETA / "rosters_3812.json", tmp_path / "roster" / "3812.json")
    # Otro partido sin rosters (no sale) y otro que no está en Gold.
    (tmp_path / "tracking" / "1.jsonl").write_bytes(datos)
    (tmp_path / "tracking" / "2.jsonl").write_bytes(datos)
    (tmp_path / "metadata_2.json").write_text(
        (CARPETA / "metadata_3812.json").read_text().replace("2022-11-21", "2022-12-01")
    )
    shutil.copy(CARPETA / "rosters_3812.json", tmp_path / "rosters_2.json")
    (tmp_path / "tracking" / "notas.jsonl").write_text("")
    return tmp_path


def test_los_ficheros_de_cada_partido(tmp_path):
    carpeta = _carpeta(tmp_path)
    encontrados = pff.ficheros(carpeta)
    assert [p for p, *_ in encontrados] == [2, 3812]
    assert encontrados[1][2].name == "3812.json"


def test_cargar_la_carpeta_cruza_con_gold(tmp_path):
    carpeta = _carpeta(tmp_path)
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    with engine.begin() as conexion:
        conexion.execute(modelo.seleccion.insert(), [{"id": 10, "nombre": "Senegal"}, {"id": 20, "nombre": "Netherlands"}])
        conexion.execute(
            modelo.partido.insert(),
            [{"id": 7, "fecha": date(2022, 11, 21), "fase": "Group Stage", "local_id": 10, "visitante_id": 20,
              "goles_local": 0, "goles_visitante": 2, "origen": "mundial2022"}],
        )
    avisos = []
    assert pff.cargar_carpeta(engine, carpeta, "mundial2022", aviso=avisos.append) == [7]
    assert any("no está en Gold" in a for a in avisos)
    with engine.connect() as conexion:
        assert conexion.scalar(select(func.count()).select_from(modelo.seguimiento)) == 5
        porteros = conexion.scalar(
            select(func.count()).select_from(modelo.seguimiento_jugador).where(modelo.seguimiento_jugador.c.portero)
        )
    assert porteros >= 2


# --- consulta y API ---


def test_la_consulta_de_seguimiento(tmp_path):
    from pizarra.consultas import SIN_SEGUIMIENTO, Consultas

    carpeta = _carpeta(tmp_path)
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    with engine.begin() as conexion:
        conexion.execute(modelo.seleccion.insert(), [{"id": 10, "nombre": "Senegal"}, {"id": 20, "nombre": "Netherlands"}, {"id": 30, "nombre": "Qatar"}])
        conexion.execute(
            modelo.partido.insert(),
            [
                {"id": 7, "fecha": date(2022, 11, 21), "fase": "Group Stage", "local_id": 10, "visitante_id": 20,
                 "goles_local": 0, "goles_visitante": 2, "origen": "mundial2022"},
                {"id": 8, "fecha": date(2022, 11, 20), "fase": "Group Stage", "local_id": 30, "visitante_id": 20,
                 "goles_local": 0, "goles_visitante": 2, "origen": "mundial2022"},
            ],
        )
    pff.cargar_carpeta(engine, carpeta, "mundial2022", aviso=lambda _: None)
    with engine.begin() as conexion:  # un dorsal de otra selección no se cuenta
        conexion.execute(modelo.seguimiento_jugador.insert(), [{"partido_id": 7, "seleccion_id": 30, "dorsal": 1, "nombre": "X", "portero": False}])
    consultas = Consultas(engine)
    respuesta = consultas.seguimiento(7, 1, 0, 300)
    datos = respuesta["datos"]
    assert respuesta["fuente"]["tabla"] == "gold.seguimiento, gold.seguimiento_jugador"
    assert datos["periodos"]["1"][0] == 0.0 and datos["periodos"]["2"][1] > 2700
    assert len(datos["jugadores"]["local"]) > 11 and datos["jugadores"]["local"]["9"]["nombre"] == "Boulaye Dia"
    primero = datos["fotogramas"][0]
    assert set(primero) == {"t", "periodo", "balon", "local", "visitante", "forma", "presion"}
    assert primero["forma"]["local"]["largo"] > 0
    assert [f["t"] for f in datos["fotogramas"]] == sorted(f["t"] for f in datos["fotogramas"])
    sin = consultas.seguimiento(8, 1, 0, 60)
    segunda = consultas.seguimiento(7, 2, 5800, 6100)["datos"]["fotogramas"]
    assert segunda and all(f["periodo"] == 2 for f in segunda)
    assert sin["aviso"] == SIN_SEGUIMIENTO and sin["datos"]["fotogramas"] == []
    with pytest.raises(ValueError):
        consultas.seguimiento(7, 1, 100, 50)
    with pytest.raises(ValueError):
        consultas.seguimiento(7, 1, 0, 301)
