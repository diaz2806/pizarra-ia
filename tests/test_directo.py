"""Modo directo (ADR 0015): grabar lecturas de un partido en Bronze, Silver y Gold."""

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import modelo
from pizarra.ingesta import directo
from pizarra.ingesta.pipeline import leer_eventos_silver

GRABADA = Path(__file__).parent / "fixtures" / "api_football" / "fixture_1557527_FT.json"
FIXTURE = 1557527
INICIO = datetime(2026, 12, 26, 12, 30)


@pytest.fixture(scope="module")
def completa():
    return json.loads(GRABADA.read_text(encoding="utf-8"))["response"][0]


@pytest.fixture
def engine():
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def lectura(completa, hasta, estado):
    """La respuesta recortada: solo los eventos hasta el minuto `hasta`."""
    respuesta = copy.deepcopy(completa)
    respuesta["events"] = [e for e in completa["events"] if e["time"]["elapsed"] <= hasta]
    respuesta["fixture"]["status"] = {"short": estado, "elapsed": min(hasta, 90), "extra": None}
    return respuesta


def contar(engine, tabla, **filtros):
    consulta = select(func.count()).select_from(tabla)
    for columna, valor in filtros.items():
        consulta = consulta.where(tabla.c[columna] == valor)
    with engine.connect() as conexion:
        return conexion.execute(consulta).scalar()


def fila_partido(engine):
    with engine.connect() as conexion:
        return conexion.execute(
            select(modelo.partido).where(modelo.partido.c.id == directo.partido_id_de(FIXTURE))
        ).one()


def test_tres_lecturas_seguidas(engine, tmp_path, completa):
    lecturas = [(20, "1H"), (60, "2H"), (90, "FT")]
    resumenes = []
    for n, (minuto, estado) in enumerate(lecturas):
        resumenes.append(
            directo.grabar_lectura(
                engine, tmp_path, lectura(completa, minuto, estado), INICIO + timedelta(minutes=n)
            )
        )
    partido_id = directo.partido_id_de(FIXTURE)
    assert partido_id == 2_100_000_000 + FIXTURE

    # Los eventos crecen con el partido; el último coincide con la grabada completa.
    eventos = [r.eventos for r in resumenes]
    assert eventos == sorted(eventos) and eventos[0] < eventos[-1]
    assert contar(engine, modelo.evento, partido_id=partido_id) == eventos[-1]
    assert [r.estado for r in resumenes] == ["1H", "2H", "FT"]

    # Un solo partido y una sola fila de estado, con el último.
    assert contar(engine, modelo.partido) == 1
    assert contar(engine, modelo.partido_directo) == 1
    with engine.connect() as conexion:
        estado = conexion.execute(select(modelo.partido_directo)).one()
    assert (estado.estado, estado.minuto, estado.fixture_id) == ("FT", 90, FIXTURE)

    # Marcador de la grabada: 2-0 y el origen es el directo.
    partido = fila_partido(engine)
    assert (partido.goles_local, partido.goles_visitante) == (2, 0)
    assert partido.origen == modelo.ORIGEN_DIRECTO
    assert partido.fase == "Regular Season - 17"
    assert str(partido.fecha) == "2026-12-26"
    assert resumenes[0].goles_local <= resumenes[-1].goles_local

    # Las estadísticas se acumulan: una tanda por lectura. «55%» sale como 55.0 y sin valor no se guarda.
    por_lectura = resumenes[0].estadisticas
    assert por_lectura > 0
    assert contar(engine, modelo.estadistica_directo) == por_lectura * 3
    with engine.connect() as conexion:
        posesion = conexion.execute(
            select(modelo.estadistica_directo.c.valor).where(
                modelo.estadistica_directo.c.clave == "posesion",
                modelo.estadistica_directo.c.instante == INICIO,
            )
        ).scalars().all()
    assert sorted(posesion) == [43.0, 57.0]

    # Bronze: una respuesta por lectura; Silver donde lo busca la API.
    assert [f.name for f in sorted((tmp_path / "directo" / str(FIXTURE)).glob("*.json"))] == [
        "1.json",
        "2.json",
        "3.json",
    ]
    assert len(leer_eventos_silver(tmp_path, partido_id)) == eventos[-1]


def test_grabar_dos_veces_lo_mismo_deja_gold_igual(engine, tmp_path, completa):
    respuesta = lectura(completa, 90, "FT")
    directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    antes = {
        tabla.name: contar(engine, tabla)
        for tabla in (modelo.partido, modelo.evento, modelo.alineacion, modelo.partido_directo)
    }
    directo.grabar_lectura(engine, tmp_path, respuesta, INICIO + timedelta(minutes=1))
    despues = {nombre: contar(engine, modelo.metadata.tables[f"gold.{nombre}"]) for nombre in antes}
    assert despues == antes
    # Solo las estadísticas crecen, porque llevan `instante`.
    assert contar(engine, modelo.estadistica_directo) > 0


def test_estadistica_sin_valor_no_se_guarda(engine, tmp_path, completa):
    respuesta = lectura(completa, 20, "1H")
    respuesta["statistics"][0]["statistics"] = [
        {"type": "Ball Possession", "value": None},
        {"type": "Fouls", "value": 4},
    ]
    respuesta["statistics"][1]["statistics"] = []
    resumen = directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    assert resumen.estadisticas == 1
    with engine.connect() as conexion:
        claves = conexion.execute(select(modelo.estadistica_directo.c.clave)).scalars().all()
    assert claves == ["faltas"]


def test_una_respuesta_sin_alineaciones_no_deja_nada_en_gold(engine, tmp_path, completa):
    respuesta = lectura(completa, 0, "NS")
    respuesta["lineups"] = []
    with pytest.raises(ValueError):
        directo.grabar_lectura(engine, tmp_path, respuesta, INICIO)
    assert contar(engine, modelo.partido) == 0
    assert contar(engine, modelo.partido_directo) == 0


# --- El bucle con presupuesto (T2804): sin red ni esperas ---


class Reloj:
    """`ahora` y `dormir` falsos: dormir adelanta el reloj y apunta cuánto."""

    def __init__(self, inicio=INICIO):
        self.momento = inicio
        self.esperas = []

    def ahora(self):
        return self.momento

    def dormir(self, segundos):
        self.esperas.append(segundos)
        self.momento += timedelta(seconds=segundos)


class Falsa:
    """Un `pedir` falso: devuelve en orden respuestas, o lanza las excepciones que se le den."""

    def __init__(self, *pasos, quedan="50"):
        self.pasos = list(pasos)
        self.quedan = quedan
        self.llamadas = []

    def __call__(self, ruta, parametros):
        self.llamadas.append((ruta, parametros))
        paso = self.pasos.pop(0)
        if isinstance(paso, Exception):
            raise paso
        return {"response": [paso] if paso is not None else []}, self.quedan


def correr(engine, base, pedir, reloj, **extra):
    return directo.bucle(
        engine, base, FIXTURE, pedir=pedir, dormir=reloj.dormir, ahora=reloj.ahora,
        avisar=lambda *_: None, **extra,
    )


def test_el_bucle_para_en_ft(engine, tmp_path, completa):
    reloj = Reloj()
    pedir = Falsa(lectura(completa, 20, "1H"), lectura(completa, 45, "HT"),
                  lectura(completa, 60, "2H"), lectura(completa, 90, "FT"))
    resumen = correr(engine, tmp_path, pedir, reloj)
    assert resumen.motivo == "final"
    assert (resumen.peticiones, resumen.lecturas, resumen.estado) == (4, 4, "FT")
    assert pedir.pasos == []
    # 80 s en juego, 300 s en el descanso, y no duerme tras el final.
    assert reloj.esperas == [80, 300, 80]
    assert contar(engine, modelo.partido_directo) == 1
    cupo = json.loads((tmp_path / "directo" / "cupo-2026-12-26.json").read_text(encoding="utf-8"))
    assert cupo == {"peticiones": 4}


def test_cada_tiene_un_minimo_de_60_segundos(engine, tmp_path, completa):
    reloj = Reloj()
    pedir = Falsa(lectura(completa, 20, "1H"), lectura(completa, 90, "FT"))
    correr(engine, tmp_path, pedir, reloj, cada=10)
    assert reloj.esperas == [60]


def test_el_bucle_respeta_el_cupo(engine, tmp_path, completa):
    reloj = Reloj()
    pedir = Falsa(*[lectura(completa, 20, "1H")] * 5)
    resumen = correr(engine, tmp_path, pedir, reloj, max_dia=3)
    assert resumen.motivo == "cupo"
    assert len(pedir.llamadas) == 3
    # El contador está en disco: otra ejecución el mismo día no pide nada más.
    otra = Falsa(lectura(completa, 20, "1H"))
    assert correr(engine, tmp_path, otra, reloj, max_dia=3).motivo == "cupo"
    assert otra.llamadas == []
    # Al día siguiente (UTC) el contador empieza de cero.
    reloj.momento += timedelta(days=1)
    assert correr(engine, tmp_path, Falsa(lectura(completa, 90, "FT")), reloj, max_dia=3).motivo == "final"


def test_el_bucle_para_si_la_api_dice_que_no_quedan(engine, tmp_path, completa):
    pedir = Falsa(lectura(completa, 20, "1H"), lectura(completa, 90, "FT"), quedan="0")
    resumen = correr(engine, tmp_path, pedir, Reloj())
    assert resumen.motivo == "cupo"
    assert len(pedir.llamadas) == 1


def test_el_bucle_sobrevive_a_un_error_de_red(engine, tmp_path, completa):
    reloj = Reloj()
    pedir = Falsa(directo.ErrorRed("HTTP 503"), directo.ErrorRed("timeout"), lectura(completa, 90, "FT"))
    resumen = correr(engine, tmp_path, pedir, reloj)
    assert (resumen.motivo, resumen.fallos, resumen.lecturas) == ("final", 2, 1)
    assert reloj.esperas == [directo.ESPERA_TRAS_FALLO] * 2


def test_antes_del_partido_espera_sin_gastar_peticiones(engine, tmp_path, completa):
    reloj = Reloj(INICIO - timedelta(hours=2))
    previa = lectura(completa, 0, "NS")
    previa["fixture"]["date"] = "2026-12-26T12:30:00+00:00"
    pedir = Falsa(previa, lectura(completa, 90, "FT"))
    resumen = correr(engine, tmp_path, pedir, reloj)
    assert resumen.motivo == "final"
    assert reloj.esperas == [7200]  # hasta la hora de inicio, de una vez
    assert len(pedir.llamadas) == 2
    assert resumen.lecturas == 1  # la lectura previa (NS) no se graba


def test_un_partido_que_no_existe_para_el_bucle(engine, tmp_path):
    resumen = correr(engine, tmp_path, Falsa(None), Reloj())
    assert resumen.motivo == "no_existe"


def partido_en_juego(id_, local, visitante):
    return {"fixture": {"id": id_}, "teams": {"home": {"name": local}, "away": {"name": visitante}}}


def test_buscar_elige_el_unico_partido(tmp_path):
    cupo = directo.Cupo(tmp_path, Reloj().ahora)

    def respuesta(ruta, parametros):
        assert (ruta, parametros) == ("fixtures", {"live": "all"})
        return {"response": [partido_en_juego(1, "Atlético Madrid", "Sevilla"),
                             partido_en_juego(2, "Roma", "Lazio")]}, "90"
    assert directo.buscar_partido("atletico", respuesta, cupo) == 1
    assert cupo.usadas() == 1


def test_buscar_con_varios_o_ninguno_lo_dice(tmp_path):
    cupo = directo.Cupo(tmp_path, Reloj().ahora)

    def respuesta(ruta, parametros):
        return {"response": [partido_en_juego(1, "Real Madrid", "Getafe"),
                             partido_en_juego(2, "Real Sociedad", "Betis")]}, "90"

    with pytest.raises(directo.ErrorBusqueda, match="varios"):
        directo.buscar_partido("real", respuesta, cupo)
    with pytest.raises(directo.ErrorBusqueda, match="Ningún"):
        directo.buscar_partido("juventus", respuesta, cupo)


# --- revisión antes de la prueba en directo ---


def test_la_ultima_lectura_da_los_conteos_como_enteros(engine, tmp_path, completa):
    """En Gold `valor` es Float: si llegaba 10.0, `range()` del Observador reventaba en la
    segunda lectura y se caían el flujo y los avisos."""
    from pizarra.agentes.observador import Observador
    from pizarra.consultas import Consultas

    directo.grabar_lectura(engine, tmp_path, lectura(completa, 20, "1H"), INICIO)
    consultas = Consultas(engine)
    partido_id = directo.partido_id_de(FIXTURE)
    primera = consultas.ultima_lectura_directo(partido_id)
    directo.grabar_lectura(engine, tmp_path, completa, INICIO + timedelta(minutes=95))
    segunda = consultas.ultima_lectura_directo(partido_id)

    tiros = {nombre: datos["tiros"] for nombre, datos in segunda["por_seleccion"].items()}
    assert tiros == {"Aston Villa": 19, "Leeds": 9}
    assert all(type(valor) is int for valor in tiros.values())
    posesion = segunda["por_seleccion"]["Aston Villa"]["posesion"]
    assert posesion == 57

    observador = Observador()
    observador.procesar_estadisticas(primera)
    observador.procesar_estadisticas(segunda)  # antes: TypeError


def test_un_fallo_inesperado_al_grabar_no_para_el_directo(engine, tmp_path, completa, monkeypatch):
    reloj = Reloj()
    original = directo.grabar_lectura
    llamadas = {"n": 0}

    def grabar(*args, **kwargs):
        llamadas["n"] += 1
        if llamadas["n"] == 1:
            raise KeyError("algo raro en la respuesta")
        return original(*args, **kwargs)

    monkeypatch.setattr(directo, "grabar_lectura", grabar)
    pedir = Falsa(lectura(completa, 20, "1H"), lectura(completa, 90, "FT"))
    resumen = correr(engine, tmp_path, pedir, reloj)
    assert (resumen.motivo, resumen.lecturas) == ("final", 1)


@pytest.mark.parametrize(
    ("error", "clase"),
    [
        ("ssl", directo.ErrorRed),
        ("429", directo.ErrorRed),
        ("limite", directo.ErrorRed),
        ("403", directo.ErrorApi),
    ],
)
def test_pedir_distingue_lo_pasajero(monkeypatch, error, clase):
    import io
    import ssl
    import urllib.error

    monkeypatch.setenv("API_FOOTBALL_KEY", "x")

    def abrir(peticion, timeout):
        if error == "ssl":
            raise ssl.SSLEOFError("EOF occurred in violation of protocol")
        if error in ("429", "403"):
            raise urllib.error.HTTPError(peticion.full_url, int(error), "", {}, io.BytesIO())

        class Respuesta(io.BytesIO):
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        return Respuesta(b'{"errors": {"rateLimit": "Too many requests"}, "response": []}')

    monkeypatch.setattr(directo.urllib.request, "urlopen", abrir)
    with pytest.raises(clase):
        directo.pedir("fixtures", {"id": 1})


def test_el_silver_se_cambia_de_una_vez(tmp_path):
    import pandas as pd

    ruta = tmp_path / "x.pkl"
    directo._guardar_atomico(pd.DataFrame({"a": [1]}), ruta)
    directo._guardar_atomico(pd.DataFrame({"a": [2]}), ruta)
    assert pd.read_pickle(ruta)["a"].tolist() == [2]
    assert not (tmp_path / "x.pkl.tmp").exists()
