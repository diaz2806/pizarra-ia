"""Consultas sobre Gold con la final de la Euro 2024 (SQLite, sin red)."""

import json
import shutil
from pathlib import Path

import pytest
import yaml
from sqlalchemy import create_engine, event, select

from pizarra.consultas import ESTADISTICAS_JUGADOR, MAX_JUGADORES, Consultas
from pizarra.gold import metricas, modelo
from pizarra.herramientas import ejecutar, validar
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.silver import eventos_silver
from pizarra.metricas.calcular import cargar_rejilla
from pizarra.metricas.xt import rejilla_xt

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043
PREGUNTAS = FIXTURES.parents[1] / "eval" / "regresion" / "preguntas.yaml"


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    base = tmp_path_factory.mktemp("data")
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(base, tipo, identificador)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / fixture, destino)
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)
    pipeline.cargar_metricas_silver(engine, base, FINAL)
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def consultas(engine):
    return Consultas(engine)


@pytest.mark.parametrize(
    "funcion, argumentos, tabla",
    [
        ("listar_partidos", (), "gold.partido"),
        ("partido", (FINAL,), "gold.partido, gold.evento"),
        ("resumen_partido", (FINAL,), "gold.evento, gold.cambio_tactico"),
        ("metricas_partido", (FINAL,), "gold.metrica_partido"),
        ("metricas_tramos", (FINAL,), "gold.metrica_tramo"),
        ("eventos", (FINAL,), "gold.evento"),
        ("buscar_jugador", ("Oyarzabal",), "gold.jugador"),
        (
            "red_pases",
            (FINAL, "Spain"),
            "gold.red_pases_nodo, gold.red_pases_arista",
        ),
        ("cambios_tacticos", (FINAL,), "gold.cambio_tactico, gold.alineacion"),
        ("alineaciones", (FINAL, "Spain"), "gold.alineacion, gold.evento"),
        ("xt_zonas", (FINAL,), "gold.evento, gold.xt_rejilla"),
    ],
)
def test_cada_funcion_devuelve_datos_y_fuente(consultas, funcion, argumentos, tabla):
    respuesta = getattr(consultas, funcion)(*argumentos)

    # `lectura`, solo en las métricas que traen su interpretación calculada.
    assert {"datos", "fuente"} <= set(respuesta) <= {"datos", "fuente", "lectura"}
    assert respuesta["datos"]
    assert respuesta["fuente"]["tabla"] == tabla
    assert isinstance(respuesta["fuente"]["filtros"], dict)
    json.dumps(respuesta)  # el servidor MCP y los agentes lo envían como JSON


def test_partidos(consultas):
    final = consultas.partido(FINAL)["datos"]

    assert (final["local"], final["visitante"]) == ("Spain", "England")
    assert (final["goles_local"], final["goles_visitante"]) == (2, 1)
    # Sin tanda: los penaltis son nulos y el listado no los trae.
    assert (final["penaltis_local"], final["penaltis_visitante"]) == (None, None)
    [listado] = consultas.listar_partidos(fase="final")["datos"]
    assert listado == {
        k: v for k, v in final.items() if not k.startswith("penaltis_")
    }
    assert consultas.listar_partidos(fase="Group Stage")["datos"] == []


def test_partido_con_tanda_cuenta_los_penaltis_aparte(engine):
    base = Consultas(engine)
    antes = base.partido(FINAL)["datos"]
    resumen_antes = base.resumen_partido(FINAL)["datos"]
    local, visitante = antes["local_id"], antes["visitante_id"]
    # Tanda escrita a mano: España 4 (un fallo), Inglaterra 3 (una parada).
    lanzamientos = [
        (local, "Goal"), (visitante, "Goal"), (local, "Goal"), (visitante, "Goal"),
        (local, "Goal"), (visitante, "Goal"), (local, "Missed"), (visitante, "Saved"),
        (local, "Goal"),
    ]
    tabla = modelo.evento
    filas = [
        {
            "id": f"tanda-{n}", "partido_id": FINAL, "indice": 90000 + n, "periodo": 5,
            "minuto": 120, "segundo": 0, "tipo": "Shot", "seleccion_id": equipo,
            "resultado": resultado,
        }
        for n, (equipo, resultado) in enumerate(lanzamientos)
    ]
    escritura = modelo.preparar_engine(engine)
    with escritura.begin() as conexion:
        conexion.execute(tabla.insert(), filas)
    try:
        con_tanda = Consultas(engine).partido(FINAL)
        datos = con_tanda["datos"]
        assert (datos["penaltis_local"], datos["penaltis_visitante"]) == (4, 3)
        assert "gold.evento" in con_tanda["fuente"]["tabla"]
        # La tanda no cambia el resultado ni las métricas.
        assert (datos["goles_local"], datos["goles_visitante"]) == (2, 1)
        assert Consultas(engine).resumen_partido(FINAL)["datos"] == resumen_antes
    finally:
        with escritura.begin() as conexion:
            conexion.execute(tabla.delete().where(tabla.c.id.like("tanda-%")))


@pytest.mark.parametrize(
    "funcion, argumentos",
    [
        ("partido", ()),
        ("resumen_partido", ()),
        ("metricas_partido", ()),
        ("metricas_tramos", ()),
        ("eventos", ()),
        ("red_pases", ("Spain",)),
        ("cambios_tacticos", ()),
        ("alineaciones", ("Spain",)),
    ],
)
def test_un_partido_inexistente_es_un_error(consultas, funcion, argumentos):
    with pytest.raises(ValueError, match="No existe el partido 123"):
        getattr(consultas, funcion)(123, *argumentos)


def test_los_corners_de_espana_en_la_final(consultas):
    respuesta = consultas.eventos(
        FINAL, tipo="Pass", subtipo="Corner", seleccion="Spain"
    )

    assert len(respuesta["datos"]) == ESPERADAS["D20"]
    assert {(f["seleccion"], f["subtipo"]) for f in respuesta["datos"]} == {
        ("Spain", "Corner")
    }
    assert respuesta["fuente"]["filtros"]["subtipo"] == "Corner"
    assert respuesta["fuente"]["filtros"]["seleccion_id"]


def test_eventos_filtra_por_jugador_y_periodo(consultas):
    [jugador] = consultas.buscar_jugador("Oyarzabal")["datos"]

    respuesta = consultas.eventos(FINAL, jugador=jugador["id"], periodo=2)

    assert respuesta["datos"]
    assert {(f["jugador_id"], f["periodo"]) for f in respuesta["datos"]} == {
        (jugador["id"], 2)
    }
    assert consultas.eventos(FINAL, jugador=jugador["id"], periodo=1)["datos"] == []


def test_la_seleccion_se_pide_por_nombre_o_por_id(consultas):
    por_nombre = consultas.metricas_partido(FINAL, "spain")
    [fila] = por_nombre["datos"]
    seleccion_id = fila["seleccion_id"]

    assert fila["seleccion"] == "Spain"
    assert por_nombre["fuente"]["filtros"] == {
        "partido_id": FINAL,
        "seleccion_id": seleccion_id,
    }
    assert consultas.metricas_partido(FINAL, seleccion_id) == por_nombre
    assert consultas.metricas_partido(FINAL, str(seleccion_id)) == por_nombre


def test_seleccion_desconocida(consultas):
    with pytest.raises(ValueError, match="No existe la selección"):
        consultas.metricas_partido(FINAL, "Narnia")
    with pytest.raises(ValueError):
        consultas.red_pases(FINAL, None)


def test_red_de_pases_con_dorsales(consultas):
    sin = consultas.red_pases(FINAL, "Spain")
    con = consultas.red_pases(FINAL, "Spain", dorsales=True)

    assert all("dorsal" not in nodo for nodo in sin["datos"]["nodos"])
    assert len(con["datos"]["nodos"]) == len(sin["datos"]["nodos"])
    assert con["datos"]["aristas"] == sin["datos"]["aristas"]
    assert all(isinstance(nodo["dorsal"], int) for nodo in con["datos"]["nodos"])
    assert con["fuente"]["tabla"].endswith("gold.alineacion")


# Preguntas del set de regresión que piden un total: (campo, selección, periodo).
# D28 es del partido entero: sirve la fila de cualquiera de las dos selecciones.
TOTALES = {
    "D01": ("tiros", "Spain", None),
    "D02": ("tiros", "England", None),
    "D03": ("goles", "Spain", None),
    "D04": ("goles", "England", None),
    "D06": ("xg", "Spain", None),
    "D07": ("xg", "England", None),
    "D18": ("pases_completados", "Spain", None),
    "D19": ("pases_completados", "England", None),
    "D20": ("corners", "Spain", None),
    "D21": ("corners", "England", None),
    "D22": ("faltas_cometidas", "Spain", None),
    "D23": ("faltas_cometidas", "England", None),
    "D24": ("tiros", "Spain", 2),
    "D25": ("tiros", "England", 1),
    "D27": ("sustituciones", "England", None),
    "D28": ("cambios_de_sistema_partido", "Spain", None),
}
ESPERADAS = {
    pregunta["id"]: pregunta.get("respuesta_esperada")
    for pregunta in yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))
}


@pytest.mark.parametrize("pregunta", TOTALES)
def test_el_resumen_responde_los_totales_del_set_de_regresion(consultas, pregunta):
    campo, seleccion, periodo = TOTALES[pregunta]

    [fila] = consultas.resumen_partido(FINAL, seleccion, periodo)["datos"]

    assert fila[campo] == ESPERADAS[pregunta]


def test_resumen_de_la_final(engine, consultas):
    spain, england = (
        consultas.resumen_partido(FINAL, nombre)["datos"][0]
        for nombre in ("Spain", "England")
    )

    # Contado a mano en el JSON: 4 faltas con amarilla y un pase en fuera de juego.
    assert spain["tarjetas_amarillas"] + england["tarjetas_amarillas"] == 4
    assert spain["tarjetas_rojas"] == england["tarjetas_rojas"] == 0
    assert spain["fueras_de_juego"] + england["fueras_de_juego"] == 1
    for fila in (spain, england):
        assert fila["goles"] <= fila["tiros_a_puerta"] <= fila["tiros"]
        assert fila["pases_completados"] <= fila["pases"]


def test_resumen_trae_acierto_de_pase_y_field_tilt_del_partido(consultas):
    datos = consultas.resumen_partido(FINAL)["datos"]

    assert {fila["seleccion"] for fila in datos} == {"Spain", "England"}
    assert round(sum(fila["field_tilt"] for fila in datos)) == 100
    for fila in datos:
        assert 0 < fila["pases_ultimo_tercio"] <= fila["pases_completados"]
        assert fila["acierto_pase"] == round(
            100 * fila["pases_completados"] / fila["pases"], 1
        )
    # Con una sola selección no hay con quién comparar.
    sola = consultas.resumen_partido(FINAL, "Spain")["datos"][0]
    assert sola["field_tilt"] is None
    assert sola["acierto_pase"] is not None


def test_resumen_por_partes(consultas):
    entero = consultas.resumen_partido(FINAL)["datos"]
    partes = [consultas.resumen_partido(FINAL, periodo=p) for p in (1, 2)]

    assert partes[0]["fuente"]["filtros"] == {"partido_id": FINAL, "periodo": 1}
    for total, primera, segunda in zip(entero, *(p["datos"] for p in partes)):
        for campo in ("goles", "tiros", "pases", "sustituciones"):
            assert primera[campo] + segunda[campo] == total[campo]
    # La final no tuvo prórroga: sin filas, no una fila de ceros.
    assert consultas.resumen_partido(FINAL, periodo=3)["datos"] == []


@pytest.fixture(scope="module")
def crudo():
    ruta = FIXTURES / f"eventos_{FINAL}.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def _de_tipo(crudo, tipo, seleccion=None):
    return [
        e
        for e in crudo
        if e["type"]["name"] == tipo and seleccion in (None, e["team"]["name"])
    ]


def test_cambios_tacticos_de_la_final(consultas, crudo):
    datos = consultas.cambios_tacticos(FINAL)["datos"]

    assert [fila["evento_id"] for fila in datos] == [
        e["id"] for e in _de_tipo(crudo, "Tactical Shift")
    ]
    assert [
        (f["seleccion"], f["minuto"], f["formacion"], f["cambia_dibujo"])
        for f in datos
    ] == [
        # StatsBomb registra cambios en los que el 4-2-3-1 no se mueve.
        ("England", 69, "4-2-3-1", False),
        ("England", 89, "4-1-2-1-2", True),
        ("Spain", 89, "4-2-3-1", False),
    ]
    england = consultas.cambios_tacticos(FINAL, "England")["datos"]
    assert england == [f for f in datos if f["seleccion"] == "England"]


@pytest.mark.parametrize("seleccion", ["Spain", "England"])
def test_alineaciones_de_la_final(consultas, crudo, seleccion):
    datos = consultas.alineaciones(FINAL, seleccion)["datos"]
    [inicial] = _de_tipo(crudo, "Starting XI", seleccion)

    assert datos["formacion_inicial"] == "4-2-3-1"
    assert len(datos["titulares"]) == 11
    assert {
        (f["jugador_id"], f["dorsal"], f["nombre"], f["posicion"])
        for f in datos["titulares"]
    } == {
        (
            t["player"]["id"],
            t["jersey_number"],
            t["player"]["name"],
            t["position"]["name"],
        )
        for t in inicial["tactics"]["lineup"]
    }
    assert datos["suplentes"]
    assert [
        (f["jugador_id"], f["nombre"], f["minuto"], f["sustituye_a"])
        for f in datos["suplentes"]
    ] == [
        (
            e["substitution"]["replacement"]["id"],
            e["substitution"]["replacement"]["name"],
            e["minute"],
            e["player"]["name"],
        )
        for e in _de_tipo(crudo, "Substitution", seleccion)
    ]


def test_alineaciones_necesita_una_seleccion(consultas):
    with pytest.raises(ValueError):
        consultas.alineaciones(FINAL, None)


def test_tramos_en_orden_de_juego(consultas):
    datos = consultas.metricas_tramos(FINAL, "Spain")["datos"]

    assert [fila["tramo"] for fila in datos] == [
        "0-15",
        "15-30",
        "30-45+",
        "45-60",
        "60-75",
        "75-90+",
    ]
    assert sum(fila["tiros"] for fila in datos) == 16


def test_eventos_de_tipo_tiro_de_la_final(consultas):
    respuesta = consultas.eventos(FINAL, tipo="Shot")

    assert len(respuesta["datos"]) == 25
    assert {fila["tipo"] for fila in respuesta["datos"]} == {"Shot"}
    assert respuesta["fuente"]["truncado"] is False


@pytest.mark.parametrize("limite, filas", [(10, 10), (0, 0), (-1, 0)])
def test_eventos_no_supera_el_limite(consultas, limite, filas):
    respuesta = consultas.eventos(FINAL, limite=limite)

    assert len(respuesta["datos"]) == filas
    assert respuesta["fuente"]["truncado"] is True


def test_eventos_filtra_por_minutos(consultas):
    datos = consultas.eventos(
        FINAL, minuto_desde=46, minuto_hasta=46, tipo="Shot"
    )["datos"]

    assert datos
    assert all(fila["minuto"] == 46 for fila in datos)


def test_buscar_jugador(consultas):
    [jugador] = consultas.buscar_jugador("Oyarzabal")["datos"]

    assert "Oyarzabal" in jugador["nombre"]
    assert jugador["seleccion"] == "Spain"
    assert consultas.buscar_jugador("OYARZÁBAL")["datos"] == [jugador]
    assert consultas.buscar_jugador("  ")["datos"] == []


def test_buscar_jugador_recorta_las_listas_largas(consultas):
    respuesta = consultas.buscar_jugador("a")

    assert len(respuesta["datos"]) == MAX_JUGADORES
    assert respuesta["fuente"]["truncado"] is True


def test_el_texto_malicioso_es_solo_un_valor(consultas):
    ataque = "x'; DROP TABLE partido; --"

    assert consultas.listar_partidos(fase=ataque)["datos"] == []
    assert consultas.eventos(FINAL, tipo=ataque)["datos"] == []
    assert consultas.buscar_jugador(ataque)["datos"] == []
    with pytest.raises(ValueError):
        consultas.red_pases(FINAL, ataque)
    assert consultas.partido(FINAL)["datos"]


def test_solo_hace_select(engine, consultas):
    sentencias = []

    def apuntar(conexion, cursor, sentencia, *resto):
        sentencias.append(sentencia)

    event.listen(engine, "before_cursor_execute", apuntar)
    try:
        consultas.listar_partidos()
        consultas.partido(FINAL)
        consultas.resumen_partido(FINAL, "Spain", 1)
        consultas.metricas_partido(FINAL, "Spain")
        consultas.metricas_tramos(FINAL)
        consultas.eventos(FINAL)
        consultas.buscar_jugador("Kane")
        consultas.red_pases(FINAL, "England")
        consultas.cambios_tacticos(FINAL, "England")
        consultas.alineaciones(FINAL, "Spain")
        consultas.xt_jugadores(FINAL)
        consultas.xt_selecciones(FINAL)
        consultas.estilo_juego("Spain")
    finally:
        event.remove(engine, "before_cursor_execute", apuntar)

    assert sentencias
    assert all(s.lstrip().upper().startswith("SELECT") for s in sentencias)


def test_xt_de_jugadores_y_selecciones(consultas):
    jugadores = consultas.xt_jugadores(FINAL)
    selecciones = consultas.xt_selecciones(FINAL)

    assert jugadores["fuente"]["tabla"] == "gold.xt_jugador"
    assert selecciones["fuente"]["tabla"] == "gold.xt_seleccion"
    xts = [f["xt"] for f in jugadores["datos"]]
    assert xts == sorted(xts, reverse=True)
    assert {f["seleccion"] for f in selecciones["datos"]} == {"Spain", "England"}
    # El xT de una selección es la suma del de sus jugadores.
    completo = consultas.xt_jugadores(FINAL, limite=1000)["datos"]
    for fila in selecciones["datos"]:
        suma = sum(f["xt"] for f in completo if f["seleccion"] == fila["seleccion"])
        assert suma == pytest.approx(fila["xt"])
    json.dumps(jugadores)


def test_xt_filtra_por_seleccion_y_recorta(consultas):
    espana = consultas.xt_jugadores(FINAL, "spain", limite=3)

    assert len(espana["datos"]) == 3
    assert {f["seleccion"] for f in espana["datos"]} == {"Spain"}
    assert espana["fuente"]["truncado"] is True
    [fila] = consultas.xt_selecciones(FINAL, "England")["datos"]
    assert fila["seleccion"] == "England"


def test_xt_con_dorsales_no_cambia_el_orden_ni_las_cifras(consultas):
    sin = consultas.xt_jugadores(FINAL, "Spain", limite=5)
    con = consultas.xt_jugadores(FINAL, "Spain", limite=5, dorsales=True)

    assert all("dorsal" not in f for f in sin["datos"])
    assert [f["jugador_id"] for f in con["datos"]] == [f["jugador_id"] for f in sin["datos"]]
    assert [f["xt"] for f in con["datos"]] == [f["xt"] for f in sin["datos"]]
    assert all({"apodo", "dorsal"} <= set(f) for f in con["datos"])
    assert con["fuente"]["tabla"] == "gold.xt_jugador, gold.alineacion"


def test_ranking_de_xt_del_partido(consultas):
    ranking = consultas.xt_ranking(FINAL)
    filas = ranking["datos"]
    [partido] = [consultas.partido(FINAL)["datos"]]

    # Cinco por selección, la local primero y cada grupo de más a menos xT.
    assert [f["seleccion"] for f in filas] == (
        [partido["local"]] * 5 + [partido["visitante"]] * 5
    )
    for grupo in (filas[:5], filas[5:]):
        xts = [f["xt"] for f in grupo]
        assert xts == sorted(xts, reverse=True)
    # Son los mismos que da `xt_jugadores` seleccion a seleccion.
    espana = consultas.xt_jugadores(FINAL, "Spain", limite=5, dorsales=True)["datos"]
    assert [f for f in filas if f["seleccion"] == "Spain"] == espana
    assert ranking["fuente"]["filtros"] == {"partido_id": FINAL, "por_seleccion": 5}
    assert ranking["fuente"]["truncado"] is True
    json.dumps(ranking)


def test_ranking_de_xt_de_un_partido_inexistente_es_un_error(consultas):
    with pytest.raises(ValueError, match="No existe el partido 123"):
        consultas.xt_ranking(123)


@pytest.mark.parametrize("funcion", ["xt_jugadores", "xt_selecciones"])
def test_xt_de_un_partido_o_seleccion_inexistente_es_un_error(consultas, funcion):
    with pytest.raises(ValueError, match="No existe el partido 123"):
        getattr(consultas, funcion)(123)
    with pytest.raises(ValueError, match="No existe la selección"):
        getattr(consultas, funcion)(FINAL, "Atlantis")


def test_estilo_de_juego_de_una_seleccion(consultas):
    assert consultas.estilo_juego("Spain")["datos"] == {}  # aún sin estilos
    ids = {f["nombre"]: f["id"] for f in consultas._filas(select(modelo.seleccion))}
    tabla = metricas.estilo_seleccion
    rasgos = {
        "partidos": 1,
        "ppda": 8.0,
        "altura_recuperacion": 50.0,
        "field_tilt": 55.0,
    }
    escritura = consultas._engine  # el mismo motor, con el esquema `gold` preparado
    with escritura.begin() as conexion:
        conexion.execute(
            tabla.insert(),
            [
                {"seleccion_id": ids["Spain"], "grupo": 0, "etiqueta": "Presión",
                 "pases": 500.0, **rasgos},
                {"seleccion_id": ids["England"], "grupo": 0, "etiqueta": "Presión",
                 "pases": 400.0, **{**rasgos, "ppda": 12.0, "field_tilt": None}},
            ],
        )
    try:
        respuesta = consultas.estilo_juego("Spain")
        datos = respuesta["datos"]

        assert respuesta["fuente"]["tabla"] == "gold.estilo_seleccion"
        assert (datos["seleccion"], datos["etiqueta"]) == ("Spain", "Presión")
        assert datos["similares"] == ["England"]
        assert datos["pases"] == 500.0
        assert datos["media_torneo"] == {
            "ppda": 10.0,
            "altura_recuperacion": 50.0,
            "field_tilt": 55.0,  # el nulo no cuenta
            "pases": 450.0,
        }
        assert datos["rango_torneo"]["ppda"] == {"min": 8.0, "max": 12.0}
        assert datos["rango_torneo"]["pases"] == {"min": 400.0, "max": 500.0}
        assert datos["rango_torneo"]["field_tilt"] == {"min": 55.0, "max": 55.0}
        json.dumps(respuesta)
        with pytest.raises(ValueError, match="No existe la selección"):
            consultas.estilo_juego("Atlantis")
    finally:
        with escritura.begin() as conexion:
            conexion.execute(tabla.delete())


def test_las_herramientas_de_xt_y_estilos_validan_y_ejecutan(consultas):
    argumentos = validar("xt_jugadores", {"partido_id": str(FINAL), "limite": 999})
    respuesta = ejecutar(consultas, "xt_jugadores", argumentos)
    assert 0 < len(respuesta["datos"]) <= MAX_JUGADORES
    argumentos = validar("xt_selecciones", {"partido_id": FINAL})
    assert ejecutar(consultas, "xt_selecciones", argumentos)["datos"]
    argumentos = validar("estilo_juego", {"seleccion": "Spain"})
    assert ejecutar(consultas, "estilo_juego", argumentos)["datos"] == {}
    with pytest.raises(ValueError, match="Falta el argumento `seleccion`"):
        validar("estilo_juego", {})
    with pytest.raises(ValueError, match="Sobra el argumento"):
        validar("xt_selecciones", {"partido_id": FINAL, "jugador": 1})


def test_goles_y_ocasiones_de_la_final(consultas):
    respuesta = consultas.goles_y_ocasiones(FINAL)
    goles = respuesta["datos"]["goles"]
    assert [(g["minuto"], g["seleccion"], g["marcador"]) for g in goles] == [
        (46, "Spain", "1-0"),
        (72, "England", "1-1"),
        (85, "Spain", "2-1"),
    ]
    assert [g["gol_de_la_victoria"] for g in goles] == [False, False, True]
    assert "Williams" in goles[0]["jugador"]
    assert "Palmer" in goles[1]["jugador"]
    assert "Oyarzabal" in goles[2]["jugador"]
    assert "Cucurella" in goles[2]["asistente"]
    ocasiones = respuesta["datos"]["ocasiones"]
    assert len(ocasiones) == 5
    assert ocasiones[0]["xg"] == max(o["xg"] for o in ocasiones)
    assert respuesta["fuente"]["truncado"] is True


def test_goles_de_una_seleccion(consultas):
    goles = consultas.goles_y_ocasiones(FINAL, seleccion="England")["datos"]["goles"]
    assert [g["minuto"] for g in goles] == [72]


def test_tiros_de_la_final(consultas):
    respuesta = consultas.tiros(FINAL)
    tiros = respuesta["datos"]

    assert respuesta["fuente"]["filtros"] == {"partido_id": FINAL}
    goles = [(t["minuto"], t["seleccion"]) for t in tiros if t["es_gol"]]
    assert goles == [(46, "Spain"), (72, "England"), (85, "Spain")]
    assert all(t["x"] is not None and t["y"] is not None for t in tiros)
    assert all(t["periodo"] < 5 for t in tiros)
    # Coincide con las ocasiones de `goles_y_ocasiones` (sin límite).
    ocasiones = consultas.goles_y_ocasiones(FINAL, limite=1000)["datos"]["ocasiones"]
    assert len(tiros) == len(ocasiones)
    assert round(sum(t["xg"] or 0 for t in tiros), 1) == round(
        sum(o["xg"] for o in ocasiones), 1
    )


def test_tiros_de_un_partido_que_no_existe(consultas):
    with pytest.raises(ValueError):
        consultas.tiros(1)


def test_estadisticas_de_un_jugador_por_nombre(consultas):
    [laporte] = consultas.estadisticas_jugadores(FINAL, jugador="laporte")["datos"]
    assert laporte["seleccion"] == "Spain"
    assert laporte["pases_completados"] == 80


def test_estadisticas_ordenadas(consultas):
    filas = consultas.estadisticas_jugadores(
        FINAL, seleccion="England", ordenar_por="faltas_cometidas", limite=3
    )["datos"]
    assert len(filas) == 3
    assert filas[0]["faltas_cometidas"] >= filas[1]["faltas_cometidas"]


def test_estadisticas_con_un_orden_que_no_existe(consultas):
    with pytest.raises(ValueError, match="ordenar"):
        consultas.estadisticas_jugadores(FINAL, ordenar_por="kilometros")


def _goleadores(crudo):
    """Los autores de los tres goles de la final, en orden: Williams, Palmer, Oyarzabal."""
    return [
        e["player"]["id"]
        for e in _de_tipo(crudo, "Shot")
        if e["shot"]["outcome"]["name"] == "Goal" and e["period"] < 5
    ]


def _final_del_partido(crudo):
    return max(e["minute"] for e in crudo if e["period"] < 5)


def test_jugador_titular_sustituido(consultas, crudo):
    titulares = {
        t["player"]["id"]
        for t in _de_tipo(crudo, "Starting XI", "Spain")[0]["tactics"]["lineup"]
    }
    cambio = next(
        e
        for e in _de_tipo(crudo, "Substitution", "Spain")
        if e["player"]["id"] in titulares
    )
    sustituido = cambio["player"]["id"]

    respuesta = consultas.jugador_en_partido(FINAL, sustituido)
    jugador = respuesta["datos"]

    assert jugador["jugador"] == cambio["player"]["name"]
    assert jugador["seleccion"] == "Spain"
    assert jugador["titular"] is True
    assert jugador["dorsal"] == next(
        t["dorsal"]
        for t in consultas.alineaciones(FINAL, "Spain")["datos"]["titulares"]
        if t["jugador_id"] == sustituido
    )
    assert jugador["minutos"] == cambio["minute"] < _final_del_partido(crudo)
    assert respuesta["fuente"]["filtros"] == {"partido_id": FINAL, "jugador_id": sustituido}
    assert "gold.xt_jugador" in respuesta["fuente"]["tabla"]
    json.dumps(respuesta)


def test_jugador_suplente_que_marca(consultas, crudo):
    oyarzabal = _goleadores(crudo)[2]
    entrada = next(
        e["minute"]
        for e in _de_tipo(crudo, "Substitution")
        if e["substitution"]["replacement"]["id"] == oyarzabal
    )

    jugador = consultas.jugador_en_partido(FINAL, oyarzabal)["datos"]

    assert "Oyarzabal" in jugador["jugador"]
    assert jugador["titular"] is False
    assert jugador["minutos"] == _final_del_partido(crudo) - entrada
    assert jugador["estadisticas"]["goles"] == 1
    gol = [a for a in jugador["acciones"] if a["tipo"] == "tiro" and a["resultado"] == "Goal"]
    assert [(a["minuto"], a["periodo"]) for a in gol] == [(85, 2)]


def test_jugador_que_juega_todo_el_partido(consultas, crudo):
    williams = _goleadores(crudo)[0]
    assert williams not in {e["player"]["id"] for e in _de_tipo(crudo, "Substitution")}

    jugador = consultas.jugador_en_partido(FINAL, williams)["datos"]

    assert "Williams" in jugador["jugador"]
    assert jugador["titular"] is True
    assert jugador["minutos"] == _final_del_partido(crudo)
    assert jugador["estadisticas"]["goles"] == 1


def test_las_cifras_del_jugador_son_las_de_las_consultas_existentes(consultas, crudo):
    for jugador_id in _goleadores(crudo):
        datos = consultas.jugador_en_partido(FINAL, jugador_id)["datos"]
        [fila] = consultas.estadisticas_jugadores(FINAL, jugador=jugador_id)["datos"]
        [xt] = [
            f
            for f in consultas.xt_jugadores(FINAL, limite=1000)["datos"]
            if f["jugador_id"] == jugador_id
        ]

        assert datos["jugador"] == fila["jugador"]
        assert datos["estadisticas"] == {
            nombre: fila[nombre] for nombre in ESTADISTICAS_JUGADOR
        }
        assert datos["xt"] == {"xt": xt["xt"], "acciones": xt["acciones"]}
        # El mapa tiene una acción por cada una de las que cuentan sus estadísticas.
        por_tipo = datos["acciones_por_tipo"]
        for tipo, estadistica in (
            ("pase", "pases"),
            ("tiro", "tiros"),
            ("recuperacion", "recuperaciones"),
            ("intercepcion", "intercepciones"),
            ("presion", "presiones"),
            ("falta", "faltas_cometidas"),
        ):
            assert por_tipo[tipo] == fila[estadistica], tipo
        assert por_tipo == {
            tipo: sum(1 for a in datos["acciones"] if a["tipo"] == tipo) for tipo in por_tipo
        }
        assert all(a["x"] is not None and a["y"] is not None for a in datos["acciones"])
        assert all(a["periodo"] < 5 for a in datos["acciones"])


def test_jugador_que_no_jugo_o_partido_que_no_existe(consultas, crudo):
    with pytest.raises(ValueError, match="no jugó"):
        consultas.jugador_en_partido(FINAL, 1)
    with pytest.raises(ValueError, match="No existe el partido"):
        consultas.jugador_en_partido(1, _goleadores(crudo)[0])


def test_xt_zonas_con_rejilla_trae_las_zonas_de_cada_seleccion(consultas):
    crudo = json.loads((FIXTURES / f"eventos_{FINAL}.json").read_text(encoding="utf-8"))
    cargar_rejilla(consultas.engine, rejilla_xt(eventos_silver(crudo)), "prueba")
    try:
        respuesta = consultas.xt_zonas(FINAL)
    finally:
        with consultas.engine.begin() as conexion:
            conexion.execute(metricas.xt_rejilla.delete())

    datos = respuesta["datos"]
    assert (datos["columnas"], datos["filas"]) == (12, 8)
    assert respuesta["fuente"]["tabla"] == "gold.evento, gold.xt_rejilla"
    assert {s["seleccion"] for s in datos["selecciones"]} == {"Spain", "England"}
    for seleccion in datos["selecciones"]:
        assert seleccion["zonas"]
        assert seleccion["maximo"] == max(z["xt"] for z in seleccion["zonas"])
        assert all(
            0 <= z["columna"] < 12 and 0 <= z["fila"] < 8 and z["xt"] > 0
            for z in seleccion["zonas"]
        )
    json.dumps(respuesta)


def test_xt_zonas_sin_rejilla_devuelve_datos_vacios(consultas):
    respuesta = consultas.xt_zonas(FINAL)

    assert respuesta["datos"] == {"columnas": 12, "filas": 8, "selecciones": []}
    assert respuesta["fuente"]["tabla"] == "gold.evento, gold.xt_rejilla"


def test_xt_zonas_de_un_partido_inexistente_es_un_error(consultas):
    with pytest.raises(ValueError, match="No existe el partido 123"):
        consultas.xt_zonas(123)


def test_tiros_y_red_de_pases_traen_el_apodo(consultas):
    tiros = consultas.tiros(FINAL)["datos"]
    assert all("apodo" in tiro for tiro in tiros)
    nodos = consultas.red_pases(FINAL, "Spain", dorsales=True)["datos"]["nodos"]
    assert all({"apodo", "dorsal"} <= set(nodo) for nodo in nodos)
    # Los agentes no lo piden: sin `dorsales`, ni dorsal ni apodo.
    sin = consultas.red_pases(FINAL, "Spain")["datos"]["nodos"]
    assert not any("apodo" in nodo for nodo in sin)


def test_ranking_torneo_de_una_seleccion(consultas):
    todas = consultas.ranking_torneo()["datos"]
    [espana] = consultas.ranking_torneo("Spain")["datos"]

    assert espana == next(fila for fila in todas if fila["seleccion"] == "Spain")
    assert consultas.ranking_torneo("Spain")["fuente"]["filtros"]["seleccion_id"] == espana["seleccion_id"]
