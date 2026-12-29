"""Exportador estático con la final (SQLite en memoria, sin red ni modelo)."""

import json

import pytest
from fastapi.testclient import TestClient

from pizarra import estatico
from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.api.proactivo import clave_alerta
from tests.test_api import FINAL, URL, consultas, datos  # noqa: F401
from tests.test_api import alerta_de_gol  # noqa: F401


def respuesta_verificada(texto="ok"):
    return {"texto": texto, "verificada": True, "modelo": "falso"}


@pytest.fixture
def informes(tmp_path, consultas):  # noqa: F811
    carpeta = tmp_path / "informes"
    (carpeta / "selecciones").mkdir(parents=True)
    espana = consultas.partido(FINAL)["datos"]["local_id"]
    (carpeta / f"{FINAL}.md").write_text("# Informe de la final\n", encoding="utf-8")
    (carpeta / "selecciones" / f"{espana}.md").write_text("# España\n", encoding="utf-8")
    return carpeta


@pytest.fixture
def app(consultas, datos, informes):  # noqa: F811
    return api.crear_app(
        consultas=consultas,
        datos=datos,
        llm=LLMFalso(),  # si el exportador lo llamara, fallaría en vez de colgarse
        informes=informes,
        dormir=lambda segundos: None,
        proactivo=False,
    )


@pytest.fixture
def exportado(app, informes, tmp_path):
    destino = tmp_path / "demo"
    manifiesto = estatico.exportar(app, destino, [FINAL], informes=informes)
    return destino, manifiesto


def test_cada_fichero_es_la_respuesta_del_endpoint(app, exportado):
    destino, _ = exportado
    cliente = TestClient(app)
    ficheros = [f for f in (destino / "api").rglob("*") if f.is_file()]
    comprobados = 0
    for fichero in ficheros:
        relativa = fichero.relative_to(destino).as_posix()
        if relativa.endswith("replay.json"):
            continue
        ruta = "/" + relativa.removesuffix(".json").removesuffix(".md")
        if relativa.startswith("api/torneos/"):  # `api/torneos/<origen>/<cosa>.json`
            origen, cosa = relativa.removeprefix("api/torneos/").removesuffix(".json").split("/")
            ruta = {
                "partidos": "/api/partidos",
                "ranking": "/api/torneo/ranking",
                "goleadores": "/api/torneo/goleadores",
            }[cosa] + f"?torneo={origen}"
        assert fichero.read_bytes() == cliente.get(ruta).content, ruta
        comprobados += 1
    assert comprobados >= 7
    esperados = {
        "api/partidos.json",
        f"api/partidos/{FINAL}.json",
        f"api/partidos/{FINAL}/metricas.json",
        f"api/partidos/{FINAL}/tiros.json",
        f"api/partidos/{FINAL}/xt-jugadores.json",
        f"api/partidos/{FINAL}/xt-zonas.json",
        f"api/partidos/{FINAL}/tactica.json",
        f"api/partidos/{FINAL}/informe.md",
        f"api/partidos/{FINAL}/informe/datos.json",
        f"api/partidos/{FINAL}/red-pases/Spain.json",
        f"api/partidos/{FINAL}/red-pases/England.json",
        "api/selecciones/Spain/informe.md",
        "api/torneo/ranking.json",
        "api/torneo/goleadores.json",
        "api/torneos.json",
        "api/torneos/copa_america2024/partidos.json",
        "api/torneos/copa_america2024/ranking.json",
        "api/torneos/copa_america2024/goleadores.json",
    }
    assert esperados <= {f.relative_to(destino).as_posix() for f in ficheros}
    assert any((destino / f"api/partidos/{FINAL}/jugadores").glob("*.json"))


def test_informe_datos_lleva_el_markdown_guardado(exportado):
    destino, _ = exportado
    datos = json.loads(
        (destino / f"api/partidos/{FINAL}/informe/datos.json").read_text("utf-8")
    )

    assert datos["texto"]["datos"] == "# Informe de la final\n"
    assert {"partido", "resumen", "momentos", "jugadores", "tramos", "texto"} <= set(datos)


def test_informe_datos_sin_informe_generado_se_exporta_con_el_texto_vacio(app, informes, tmp_path):
    # Revisión del 25/12: sin el .md no se exportaba, y la demo decía «Este partido
    # todavía no tiene informe» en los 51 partidos. /informe/datos nunca llama al modelo.
    (informes / f"{FINAL}.md").unlink()
    destino = tmp_path / "demo"

    estatico.exportar(app, destino, [FINAL], informes=informes)

    datos = json.loads((destino / f"api/partidos/{FINAL}/informe/datos.json").read_text("utf-8"))
    assert datos["texto"]["datos"] == ""


def test_replay_con_eventos_y_alertas(exportado):
    destino, _ = exportado
    mensajes = json.loads((destino / f"api/partidos/{FINAL}/replay.json").read_text("utf-8"))

    tipos = {m["evento"] for m in mensajes}
    assert {"evento", "alerta", "fin"} <= tipos
    assert mensajes[-1] == {"evento": "fin", "datos": {}}
    assert any(m["evento"] == "alerta" and m["datos"]["tipo"] == "gol" for m in mensajes)


def test_replay_con_explicaciones_verificadas(app, consultas, informes, tmp_path):  # noqa: F811
    cliente = TestClient(app)
    gol = alerta_de_gol(cliente)
    clave = clave_alerta(type("A", (), gol))
    (informes / "explicaciones").mkdir()
    (informes / "explicaciones" / f"{FINAL}.json").write_text(
        json.dumps(
            {
                clave: respuesta_verificada("explicado"),
                "alerta 1-1 otra Spain": {**respuesta_verificada(), "verificada": False},
            }
        ),
        encoding="utf-8",
    )
    destino = tmp_path / "demo"

    estatico.exportar(app, destino, [FINAL], informes=informes)

    mensajes = json.loads((destino / f"api/partidos/{FINAL}/replay.json").read_text("utf-8"))
    posicion = next(i for i, m in enumerate(mensajes) if m["evento"] == "explicacion")
    assert mensajes[posicion - 1]["evento"] == "alerta"
    assert mensajes[posicion - 1]["datos"] == gol
    assert mensajes[posicion]["datos"]["respuesta"]["texto"] == "explicado"
    assert sum(m["evento"] == "explicacion" for m in mensajes) == 1
    guardado = json.loads((destino / "explicaciones" / f"{FINAL}.json").read_text("utf-8"))
    assert list(guardado) == [clave]


def test_manifiesto_cuadra_con_los_ficheros(exportado):
    destino, manifiesto = exportado
    en_disco = {
        f.relative_to(destino).as_posix(): f.stat().st_size
        for f in destino.rglob("*")
        if f.is_file() and f.name != "manifiesto.json"
    }

    assert manifiesto["ficheros"] == en_disco
    assert manifiesto["tamano_total"] == sum(en_disco.values())
    assert manifiesto["partidos"] == 1
    assert manifiesto["fuente"] == "StatsBomb Open Data"
    assert json.loads((destino / "manifiesto.json").read_text("utf-8")) == manifiesto
    assert manifiesto["fecha"]


def test_lo_que_falta_se_omite_sin_llamar_al_modelo(exportado):
    _, manifiesto = exportado

    omitidos = {o["ruta"]: o["motivo"] for o in manifiesto["omitidos"]}
    assert omitidos["/api/selecciones/England/informe"] == "informe sin generar"
    assert "/api/selecciones/Spain/informe" not in omitidos
    assert "/api/selecciones/Spain/rival" in omitidos


def test_solo_se_copian_las_cachés_verificadas(app, informes, tmp_path):
    (informes / "respuestas").mkdir()
    (informes / "respuestas" / f"{FINAL}.json").write_text(
        json.dumps(
            {
                "una": respuesta_verificada(),
                "otra": {**respuesta_verificada(), "verificada": False},
            }
        ),
        encoding="utf-8",
    )
    (informes / "respuestas" / "0.json").write_text(
        json.dumps({"torneo": respuesta_verificada()}), encoding="utf-8"
    )
    (informes / "respuestas" / "999.json").write_text(
        json.dumps({"ajena": respuesta_verificada()}), encoding="utf-8"
    )
    (informes / "respuestas" / "1.json").write_text(
        json.dumps({"sin": {**respuesta_verificada(), "verificada": False}}),
        encoding="utf-8",
    )
    destino = tmp_path / "demo"

    estatico.exportar(app, destino, [FINAL], informes=informes)

    copiados = sorted(f.name for f in (destino / "respuestas").iterdir())
    assert copiados == ["0.json", f"{FINAL}.json"]
    assert list(json.loads((destino / "respuestas" / f"{FINAL}.json").read_text("utf-8"))) == [
        "una"
    ]


def test_json_compacto(exportado):
    destino, _ = exportado
    for fichero in destino.rglob("*.json"):
        texto = fichero.read_text("utf-8")
        assert "\n" not in texto, fichero
        assert texto == json.dumps(
            json.loads(texto), ensure_ascii=False, separators=(",", ":")
        ), fichero


def test_partido_inexistente(app, informes, tmp_path):
    with pytest.raises(ValueError):
        estatico.exportar(app, tmp_path / "demo", [1], informes=informes)


def _enlaces(datos, partido, jugadores, selecciones, partidos):
    """Recoge las rutas a las que enlazan los datos: jugador, selección y partido."""
    if isinstance(datos, list):
        for elemento in datos:
            _enlaces(elemento, partido, jugadores, selecciones, partidos)
    elif isinstance(datos, dict):
        if isinstance(datos.get("jugador_id"), int):
            jugadores.add((partido, datos["jugador_id"]))
        if isinstance(datos.get("partido_id"), int):
            partidos.add(datos["partido_id"])
        for clave in ("seleccion", "local", "visitante"):
            if isinstance(datos.get(clave), str):
                selecciones.add(datos[clave])
        for valor in datos.values():
            _enlaces(valor, partido, jugadores, selecciones, partidos)


def test_no_hay_enlaces_rotos(exportado):
    destino, _ = exportado
    jugadores, selecciones, partidos = set(), set(), set()
    for fichero in (destino / "api").rglob("*.json"):
        relativa = fichero.relative_to(destino / "api").parts
        # El partido de la página, si el fichero cuelga de uno (`partidos/<id>/...`).
        partido = None
        if relativa[0] == "partidos" and len(relativa) > 2 and relativa[1].isdigit():
            partido = int(relativa[1])
        _enlaces(json.loads(fichero.read_text("utf-8")), partido, jugadores, selecciones, partidos)
    assert jugadores and selecciones and partidos

    for partido, jugador in sorted(jugadores, key=str):
        if partido is None:  # ranking o goleadores: debe tener página en algún partido
            paginas = list((destino / "api" / "partidos").glob(f"*/jugadores/{jugador}.json"))
            assert paginas, f"jugador {jugador} sin página en ningún partido"
        else:
            ruta = destino / "api" / "partidos" / str(partido) / "jugadores" / f"{jugador}.json"
            assert ruta.is_file(), f"falta {ruta.relative_to(destino)}"
    # La página de una selección sale de sus partidos exportados (el estilo y los informes
    # pueden faltar y se anotan en `omitidos`): toda selección enlazada debe jugar en uno.
    exportadas = set()
    for fichero in (destino / "api" / "partidos").glob("*.json"):
        datos = json.loads(fichero.read_text("utf-8"))["datos"]
        if "local" in datos:
            exportadas.update((datos["local"], datos["visitante"]))
    assert selecciones <= exportadas, sorted(selecciones - exportadas)
    for partido in sorted(partidos):
        assert (destino / "api" / "partidos" / f"{partido}.json").is_file(), partido
