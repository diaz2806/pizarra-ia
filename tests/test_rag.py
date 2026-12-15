"""RAG: fichas de los partidos, índice en Gold, búsqueda y herramienta del Analista."""

import json

import pytest

from pizarra import rag
from pizarra.agentes import critico
from pizarra.consultas import Consultas
from pizarra.herramientas import HERRAMIENTAS, ejecutar
from pizarra.ingesta import pipeline
from tests.embebedor_falso import EmbebedorFalso
from tests.test_consultas import FINAL, engine  # noqa: F401  (fixture)


@pytest.fixture(scope="module")
def indice(engine):  # noqa: F811
    embebedor = EmbebedorFalso()
    resumen = pipeline.indexar_rag_gold(engine, embebedor=embebedor)
    return engine, embebedor, resumen


@pytest.fixture
def consultas(indice):
    engine, embebedor, _ = indice
    return Consultas(engine, embebedor=embebedor)


def test_la_ficha_de_la_final_sale_de_gold(consultas):
    fragmentos = {f["seccion"]: f for f in rag.fragmentos_partido(consultas, FINAL)}

    assert set(fragmentos) == {"resultado", "ataque", "presion", "dominio", "sistema"}
    resultado = fragmentos["resultado"]["texto"]
    assert resultado.startswith("Final de la Euro 2024, España contra Inglaterra.")
    assert "Resultado: España 2, Inglaterra 1." in resultado
    assert "en el minuto 85" in resultado and "gol de la victoria" in resultado
    assert "Presionó más España (menor PPDA)." in fragmentos["presion"]["texto"]
    assert "un PPDA de 5,67" in fragmentos["presion"]["texto"]
    assert "Inglaterra cambió a 4-1-2-1-2 en el minuto 89." in fragmentos["sistema"]["texto"]


def test_cada_cifra_de_una_ficha_tiene_respaldo(consultas):
    for fragmento in rag.fragmentos_partido(consultas, FINAL):
        hecho = {
            "datos": [{**fragmento["respaldo"], "texto": fragmento["texto"]}],
            "fuente": {"tabla": "gold.fragmento", "filtros": {}},
        }
        veredicto = critico.verificar(fragmento["texto"], [hecho])
        assert veredicto.ok, (fragmento["seccion"], veredicto.cifras_sin_respaldo)


def test_un_informe_se_trocea_por_secciones():
    informe = "# Informe\n\n## Presión\nEspaña tuvo un PPDA de 5,67 con 4-2-3-1.\n\n## Goles\nGanó 2-1."

    fragmentos = rag.fragmentos_informe(informe, ["Spain", "England"])

    assert [f["seccion"] for f in fragmentos] == ["Presión", "Goles"]
    assert fragmentos[0]["respaldo"]["cifras"] == [5.67]
    assert fragmentos[0]["respaldo"]["formacion"] == ["4-2-3-1"]


def test_indexa_las_fichas_y_los_informes(engine, tmp_path):  # noqa: F811
    (tmp_path / f"{FINAL}.md").write_text("## Lectura\nEspaña dominó.", encoding="utf-8")

    resumen = pipeline.indexar_rag_gold(engine, tmp_path, embebedor=EmbebedorFalso())

    assert resumen == {"fragmentos": 6, "informes": 1, "partidos": 1, "modelo": "falso"}
    # Repetir no duplica: se rehace el índice del modelo.
    assert pipeline.indexar_rag_gold(engine, tmp_path, EmbebedorFalso())["fragmentos"] == 6


def test_busca_por_significado(consultas):
    respuesta = consultas.buscar_en_informes("¿Quién presionó más con el PPDA?", limite=2)

    assert respuesta["datos"][0]["seccion"] == "presion"
    assert respuesta["datos"][0]["fase"] == "Final"
    assert respuesta["fuente"]["tabla"] == "gold.fragmento"
    assert len(respuesta["datos"]) == 2


def test_filtra_por_seleccion_en_espanol_o_en_ingles(consultas):
    assert consultas.buscar_en_informes("goles", seleccion="España")["datos"]
    assert consultas.buscar_en_informes("goles", seleccion="Spain")["datos"]
    with pytest.raises(ValueError):
        consultas.buscar_en_informes("goles", seleccion="Narnia")


def test_lo_que_se_busca_respalda_las_cifras_del_analista(consultas):
    respuesta = ejecutar(
        consultas, "buscar_en_informes", {"pregunta": "presión y PPDA", "limite": 1}
    )
    hecho = {"datos": respuesta["datos"], "fuente": respuesta["fuente"]}

    assert critico.verificar("España tuvo un PPDA de 5,67.", [hecho]).ok
    assert not critico.verificar("España tuvo un PPDA de 3,10.", [hecho]).ok


def test_la_herramienta_esta_en_el_catalogo():
    nombres = {h["nombre"] for h in HERRAMIENTAS}
    assert "buscar_en_informes" in nombres


def test_sin_ollama_no_indexa_pero_no_rompe(engine, monkeypatch):  # noqa: F811
    import httpx

    class SinOllama:
        modelo = "caido"

        def vectores(self, textos, consulta=False):
            import openai

            raise openai.APIConnectionError(request=httpx.Request("POST", "http://x"))

    assert pipeline.indexar_rag_gold(engine, embebedor=SinOllama()) is None


def test_el_vector_se_guarda_y_se_lee_igual():
    tipo = rag.Vector()
    guardado = tipo.process_bind_param([0.5, -1.0, 2.0], None)

    assert guardado == "[0.5,-1.0,2.0]"
    assert tipo.process_result_value(guardado, None) == [0.5, -1.0, 2.0]
    assert json.loads(guardado) == [0.5, -1.0, 2.0]


def test_el_analista_responde_del_torneo_con_el_rag_y_queda_verificado(consultas):
    from pizarra.agentes.analista import Analista
    from pizarra.agentes.llm import LlamadaHerramienta, LLMFalso, RespuestaLLM

    llamada = LlamadaHerramienta(
        "1", "buscar_en_informes", {"pregunta": "presión de España", "seleccion": "España"}
    )
    llm = LLMFalso(
        [RespuestaLLM(llamadas=[llamada]), "En la final, España tuvo un PPDA de 5,67."]
    )

    respuesta = Analista(llm, consultas).responder("¿Cómo presionó España en el torneo?", FINAL)

    assert respuesta.verificada, respuesta.veredicto
    assert respuesta.fuentes[0]["tabla"] == "gold.fragmento"
