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
    assert s.presion(local, visitante, (60.5, 40)) == {"lado": "local", "dorsal": 10, "rivales": 1, "presionan": [4]}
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
    assert set(primero) == {"t", "periodo", "balon", "local", "visitante", "forma", "lineas", "presion"}
    assert primero["forma"]["local"]["largo"] > 0
    assert [f["t"] for f in datos["fotogramas"]] == sorted(f["t"] for f in datos["fotogramas"])
    assert set(primero) >= {"lineas"} and len(primero["lineas"]["local"]) == 3
    colocacion = consultas.colocacion(7, 1, 0, 900)["datos"]
    assert set(colocacion) == {"jugadores", "local", "visitante"}
    assert colocacion["local"]["con"]["fotogramas"] + colocacion["local"]["sin"]["fotogramas"] > 0
    assert consultas.colocacion(8, 1, 0, 900)["aviso"] == SIN_SEGUIMIENTO
    presiones = consultas.presiones(7)
    assert presiones["fuente"]["tabla"] == "gold.seguimiento, gold.seguimiento_jugador"
    assert consultas.presiones(7) == presiones  # de la caché
    for momento in presiones["datos"]:
        assert len(momento["nombres"]) == len(momento["dorsales"])
    assert consultas.presiones(8)["aviso"] == SIN_SEGUIMIENTO
    fisico = consultas.fisico(7)
    assert fisico == consultas.fisico(7)  # de la caché
    filas = fisico["datos"]
    assert filas and [f["distancia"] for f in filas] == sorted((f["distancia"] for f in filas), reverse=True)
    dia = next(f for f in filas if f["nombre"] == "Boulaye Dia")
    assert dia["lado"] == "local" and set(dia) == {"lado", "dorsal", "nombre", "jugador_id", "portero", "distancia", "punta", "sprints"}
    assert any(f["portero"] for f in filas)
    assert consultas.fisico(8)["aviso"] == SIN_SEGUIMIENTO
    with engine.begin() as conexion:  # Boulaye Dia con su id de StatsBomb
        conexion.execute(
            modelo.seguimiento_jugador.update()
            .where(modelo.seguimiento_jugador.c.nombre == "Boulaye Dia")
            .values(jugador_id=4242)
        )
    del consultas._cache_fisico[7]
    suyo = consultas.seguimiento_de_jugador(7, 4242)
    assert suyo == consultas.seguimiento_de_jugador(7, 4242)  # de la caché
    datos = suyo["datos"]
    assert (datos["lado"], datos["dorsal"], datos["nombre"]) == ("local", 9, "Boulaye Dia")
    assert datos["calor"]["fotogramas"] > 0 and datos["fisico"]["distancia"] >= 0
    assert consultas.seguimiento_de_jugador(7, 1)["aviso"] == SIN_SEGUIMIENTO
    with pytest.raises(ValueError):
        consultas.colocacion(7, 1, 0, 1201)
    sin = consultas.seguimiento(8, 1, 0, 60)
    segunda = consultas.seguimiento(7, 2, 5800, 6100)["datos"]["fotogramas"]
    assert segunda and all(f["periodo"] == 2 for f in segunda)
    assert sin["aviso"] == SIN_SEGUIMIENTO and sin["datos"]["fotogramas"] == []
    with pytest.raises(ValueError):
        consultas.seguimiento(7, 1, 100, 50)
    with pytest.raises(ValueError):
        consultas.seguimiento(7, 1, 0, 301)


def test_tres_lineas_por_los_huecos_mas_grandes():
    jugadores = [
        [1, 5, 40],  # portero
        [2, 20, 70], [3, 21, 10], [4, 19, 50], [5, 20, 30],  # defensa
        [6, 40, 60], [8, 42, 20], [10, 41, 40],  # medio
        [9, 70, 45], [11, 68, 15], [7, 69, 75],  # ataque
    ]
    assert s.lineas(jugadores, porteros={1}) == [[3, 5, 4, 2], [8, 10, 6], [11, 9, 7]]
    assert s.lineas([[1, 5, 40], [2, 20, 40], [3, 30, 40]], porteros={1}) is None


def test_dibujo_por_huecos():
    medias = [[1, 5, 40], [2, 20, 70], [3, 21, 10], [4, 19, 50], [5, 20, 30], [6, 38, 60], [8, 40, 20],
              [10, 39, 40], [7, 41, 70], [9, 65, 45], [11, 64, 25]]
    assert s.dibujo(medias, porteros={1}) == "4-4-2"
    # Las medias se juntan: aun así, tres líneas por los dos huecos más grandes.
    juntas = [[1, 10, 40], [2, 40, 70], [3, 41, 10], [4, 40, 50], [5, 41, 30], [6, 46, 60], [8, 47, 20],
              [10, 46, 40], [7, 50, 70], [9, 51, 45], [11, 50, 25]]
    assert s.dibujo(juntas, porteros={1}) == "4-3-3"
    # Un tercer hueco casi como el segundo: cuatro líneas (4-2-3-1).
    cuatro = [[1, 5, 40], [2, 20, 70], [3, 21, 10], [4, 19, 50], [5, 20, 30], [6, 32, 30], [8, 33, 50],
              [10, 44, 40], [7, 45, 70], [11, 44, 10], [9, 56, 40]]
    assert s.dibujo(cuatro, porteros={1}) == "4-2-3-1"
    assert s.dibujo([[1, 5, 40], [2, 20, 40], [3, 30, 40]], porteros={1}) is None


def fotograma(t, local, visitante, balon, periodo=1):
    return {"t": t, "periodo": periodo, "local": local, "visitante": visitante, "balon": balon}


LOCAL = [[1, 5, 40], [4, 30, 40], [10, 60, 40]]
# El visitante, en sus coordenadas: (58, 40) es (62, 40) en las del local, junto al 10.
VISITANTE_PRESIONA = [[1, 5, 40], [5, 58, 40], [6, 57, 42], [8, 57, 38]]


def test_colocacion_con_y_sin_balon():
    fotogramas = [
        fotograma(0, LOCAL, VISITANTE_PRESIONA, (60.5, 40)),  # el local lleva el balón
        fotograma(1, [[1, 7, 40], [4, 32, 40], [10, 62, 40]], VISITANTE_PRESIONA, (62.5, 40)),
        fotograma(2, LOCAL, VISITANTE_PRESIONA, (100, 70)),  # nadie: no cuenta
        fotograma(3, LOCAL, [[1, 5, 40], [9, 20, 20]], (100, 60.5)),  # el visitante (20, 20) lo lleva
    ]
    salida = s.colocacion(fotogramas, {"local": {1}, "visitante": {1}})
    con = salida["local"]["con"]
    assert con["fotogramas"] == 2 and con["jugadores"][0] == [1, 6.0, 40.0, 2]
    assert con["dibujo"] is None  # dos de campo: no hay dibujo
    assert salida["local"]["sin"]["fotogramas"] == 1
    assert salida["visitante"]["con"]["jugadores"] == [[1, 5.0, 40.0, 1], [9, 20.0, 20.0, 1]]


def test_presiones_destacadas_juntan_y_saben_si_recuperan():
    fotogramas = [
        fotograma(9.8, LOCAL, VISITANTE_PRESIONA[:3], (60.5, 40)),  # 2: aún no cuenta
        fotograma(10.0, LOCAL, VISITANTE_PRESIONA, (60.5, 40)),
        fotograma(10.2, LOCAL, VISITANTE_PRESIONA + [[7, 59, 41]], (60.5, 40)),  # 4 a la vez
        fotograma(10.8, LOCAL, VISITANTE_PRESIONA, (60.5, 40)),
        fotograma(12.0, LOCAL, VISITANTE_PRESIONA, (62.1, 40)),  # el 5 visitante se lo queda
        fotograma(30.0, LOCAL, VISITANTE_PRESIONA, (60.5, 40)),  # otra presión, no recupera
        fotograma(36.0, LOCAL, VISITANTE_PRESIONA, (62.1, 40)),  # demasiado tarde
        fotograma(36.0, LOCAL, VISITANTE_PRESIONA, (60.5, 40), periodo=2),
    ]
    momentos = s.presiones_destacadas(fotogramas)
    assert [(m["desde"], m["hasta"], m["periodo"]) for m in momentos] == [(10.0, 10.8, 1), (30.0, 30.0, 1), (36.0, 36.0, 2)]
    primero = momentos[0]
    assert (primero["presiona"], primero["jugadores"], primero["dorsales"], primero["recupera"]) == ("visitante", 4, [5, 6, 7, 8], True)
    assert momentos[1]["recupera"] is False


def _corre(velocidad_ms, segundos, desde=0.0, periodo=1, dorsal=10, x0=10.0):
    """Fotogramas a 5 por segundo de un jugador local corriendo en línea recta por x."""
    paso_x = velocidad_ms * 0.2 / (105 / 120)  # en unidades de StatsBomb
    return [
        fotograma(round(desde + i * 0.2, 1), [[dorsal, x0 + paso_x * i, 40]], [], None, periodo)
        for i in range(int(segundos * 5) + 1)
    ]


def test_fisico_distancia_punta_y_sprints():
    # 10 s a 4 m/s y luego 3 s a 8 m/s (28,8 km/h): 40 + 24 = 64 m, un sprint.
    trote = _corre(4, 10)
    x_fin = trote[-1]["local"][0][1]
    carrera = _corre(8, 3, desde=10.2, x0=x_fin + 8 * 0.2 / (105 / 120))
    datos = s.fisico(trote + carrera)["local"][10]
    assert datos["distancia"] == pytest.approx(0.0656, abs=0.001)  # y 1,6 m entre las dos
    assert datos["punta"] == pytest.approx(28.8, abs=0.5)
    assert datos["sprints"] == 1


def test_fisico_no_suma_saltos_ni_cortes_y_cuenta_dos_sprints():
    primero = _corre(8, 2)  # sprint
    hueco = _corre(8, 2, desde=10.0)  # tras un corte de 8 s: otro sprint, sin sumar el hueco
    salto = [fotograma(20.0, [[10, 10, 40]], [], None), fotograma(20.2, [[10, 110, 40]], [], None)]
    otra_parte = _corre(2, 1, desde=20.4, periodo=2)
    datos = s.fisico(primero + hueco + salto + otra_parte)["local"][10]
    assert datos["sprints"] == 2
    # 16 m + 16 m + nada del salto (imposible) + 2 m de la segunda parte.
    assert datos["distancia"] == pytest.approx(0.034, abs=0.002)
    assert datos["punta"] < 30


def test_fisico_sin_movimiento():
    quieto = [fotograma(i * 0.2, [[1, 5, 40]], [[9, 50, 40]], None) for i in range(10)]
    salida = s.fisico(quieto)
    assert salida["local"][1] == {"distancia": 0.0, "punta": 0.0, "sprints": 0}
    assert set(salida["visitante"]) == {9}


def test_calor_cuenta_el_tiempo_en_cada_celda():
    fotogramas = [
        fotograma(0, [[10, 1, 1], [4, 60, 40]], [], None),
        fotograma(0.2, [[10, 2, 2]], [], None),
        fotograma(0.4, [[10, 119.9, 79.9]], [], None),
        fotograma(0.6, [[10, 125, -3]], [], None),  # fuera del campo: al borde
    ]
    calor = s.calor(fotogramas, "local", 10, columnas=12, filas=8)
    assert calor["fotogramas"] == 4
    assert calor["celdas"][0] == [0, 0, 50.0]
    assert sorted(calor["celdas"][1:]) == [[11, 0, 25.0], [11, 7, 25.0]]
    assert s.calor(fotogramas, "visitante", 10) == {"fotogramas": 0, "celdas": []}


def test_los_cambios_se_cruzan_por_el_nombre(meta):
    rosters = [
        {"equipo_id": "372", "dorsal": 9, "nombre": "Boulaye Dia", "portero": False},
        {"equipo_id": "372", "dorsal": 20, "nombre": "Bamba Dieng", "portero": False},
        {"equipo_id": "372", "dorsal": 22, "nombre": "Abdou Diallo", "portero": False},
        {"equipo_id": "372", "dorsal": 5, "nombre": "Idrissa Gueye", "portero": False},
    ]
    candidatos = [
        {"seleccion_id": 10, "jugador_id": 1, "nombre": "Boulaye Dia", "apodo": None},
        {"seleccion_id": 10, "jugador_id": 2, "nombre": "Bamba Dieng", "apodo": None},
        {"seleccion_id": 10, "jugador_id": 3, "nombre": "Abdou Diallo", "apodo": None},
        {"seleccion_id": 10, "jugador_id": 4, "nombre": "Idrissa Gana Gueye", "apodo": None},
        {"seleccion_id": 10, "jugador_id": 6, "nombre": "Idrissa Gueye Junior", "apodo": None},
        {"seleccion_id": 20, "jugador_id": 7, "nombre": "Abdou Diallo", "apodo": None},  # otra selección
    ]
    alineacion = [{"seleccion_id": 10, "dorsal": 9, "jugador_id": 100}]  # el once manda
    filas = pff.jugadores_de_seguimiento(meta, rosters, 7, (10, 20), False, alineacion, candidatos)
    ids = {f["dorsal"]: f["jugador_id"] for f in filas}
    assert ids == {9: 100, 20: 2, 22: 3, 5: None}  # dos Idrissa Gueye: no se adivina
    assert pff._mismo_jugador("Lionel Messi", {"nombre": "Lionel Andrés Messi Cuccittini", "apodo": None})
    assert pff._mismo_jugador("Pedri", {"nombre": "Pedro González López", "apodo": "Pedri"})
    assert not pff._mismo_jugador("", {"nombre": "X", "apodo": None})
