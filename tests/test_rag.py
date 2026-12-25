"""RAG: fichas de los partidos, índice en Gold, búsqueda y herramienta del Analista."""

import json
from types import SimpleNamespace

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


class _Cliente:
    """Sustituye a `openai.OpenAI`: guarda cómo se crea y qué se le pide."""

    creados = []

    def __init__(self, **opciones):
        self.opciones = opciones
        self.peticiones = []
        _Cliente.creados.append(self)
        self.embeddings = self

    def create(self, model, input):
        self.peticiones.append((model, input))
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[float(len(t)), 1.0]) for t in input]
        )


@pytest.fixture
def cliente_falso(monkeypatch):
    for variable in ("PIZARRA_EMBED_MODELO", "PIZARRA_EMBED_URL", "PIZARRA_LLM_CLAVE"):
        monkeypatch.delenv(variable, raising=False)
    _Cliente.creados = []
    monkeypatch.setattr("openai.OpenAI", _Cliente)
    return _Cliente


def test_el_embebedor_usa_por_defecto_ollama_y_nomic(cliente_falso):
    embebedor = rag.Embebedor()

    assert embebedor.modelo == "nomic-embed-text"
    assert cliente_falso.creados[0].opciones == {
        "base_url": "http://localhost:11434/v1",
        "api_key": "ollama",
        "timeout": 120,
    }


def test_el_embebedor_lee_modelo_url_y_clave_del_entorno(cliente_falso, monkeypatch):
    monkeypatch.setenv("PIZARRA_EMBED_MODELO", "otro-modelo")
    monkeypatch.setenv("PIZARRA_EMBED_URL", "http://docker:11434/v1")
    monkeypatch.setenv("PIZARRA_LLM_CLAVE", "secreta")

    embebedor = rag.Embebedor()

    assert embebedor.modelo == "otro-modelo"
    opciones = cliente_falso.creados[0].opciones
    assert opciones["base_url"] == "http://docker:11434/v1"
    assert opciones["api_key"] == "secreta"
    # Lo que se pasa al constructor manda sobre el entorno.
    assert rag.Embebedor(modelo="m", url="http://x").modelo == "m"
    assert cliente_falso.creados[1].opciones["base_url"] == "http://x"


def test_nomic_distingue_la_pregunta_de_los_documentos(cliente_falso):
    embebedor = rag.Embebedor()

    documentos = embebedor.vectores(["ab", "abc"])
    pregunta = embebedor.vectores(["ab"], consulta=True)

    peticiones = cliente_falso.creados[0].peticiones
    assert peticiones[0] == ("nomic-embed-text", ["search_document: ab", "search_document: abc"])
    assert peticiones[1] == ("nomic-embed-text", ["search_query: ab"])
    assert documentos == [[float(len("search_document: ab")), 1.0], [float(len("search_document: abc")), 1.0]]
    assert pregunta == [[float(len("search_query: ab")), 1.0]]


def test_otros_modelos_no_llevan_prefijo(cliente_falso):
    rag.Embebedor(modelo="bge-m3").vectores(("hola",), consulta=True)

    assert cliente_falso.creados[0].peticiones == [("bge-m3", ["hola"])]


def test_la_similitud_del_coseno():
    assert rag.similitud([1, 0], [1, 0]) == pytest.approx(1.0)
    assert rag.similitud([1, 0], [0, 1]) == pytest.approx(0.0)
    assert rag.similitud([1, 0], [-1, 0]) == pytest.approx(-1.0)
    assert rag.similitud([2, 2], [1, 1]) == pytest.approx(1.0)
    assert rag.similitud([0, 0], [1, 1]) == 0.0  # sin norma no hay sentido


def test_el_vector_nulo_y_los_tipos_de_cada_base():
    tipo = rag.Vector()

    assert tipo.process_bind_param(None, None) is None
    assert tipo.process_result_value(None, None) is None
    assert tipo.process_result_value("[]", None) == []
    assert tipo.process_result_value((1, 2.5), None) == [1.0, 2.5]  # pgvector devuelve listas
    dialecto = SimpleNamespace(name="postgresql", type_descriptor=lambda t: t)
    assert isinstance(tipo.load_dialect_impl(dialecto), rag._Pgvector)
    assert rag._Pgvector().get_col_spec() == "VECTOR"
    dialecto = SimpleNamespace(name="sqlite", type_descriptor=lambda t: t)
    assert isinstance(tipo.load_dialect_impl(dialecto), rag.Text)


class _Motor:
    """Un engine falso de PostgreSQL que apunta lo que se le ejecuta."""

    def __init__(self, filas=()):
        self.dialect = SimpleNamespace(name="postgresql")
        self.ejecutado = []
        self._filas = filas

    def begin(self):
        return self._conexion()

    def connect(self):
        return self._conexion()

    def _conexion(self):
        motor = self

        class Conexion:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def execute(self, sentencia):
                motor.ejecutado.append(sentencia)
                return motor._filas

        return Conexion()


def test_crear_tablas_en_postgres_activa_pgvector_primero(monkeypatch):
    motor = _Motor()
    creadas = []
    monkeypatch.setattr(rag, "preparar_engine", lambda e: e)
    monkeypatch.setattr(rag.metadata_rag, "create_all", creadas.append)

    rag.crear_tablas_rag(motor)

    assert [str(s) for s in motor.ejecutado] == ["CREATE EXTENSION IF NOT EXISTS vector"]
    assert creadas == [motor]


def _engine_vacio():
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    return create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )


def test_crear_tablas_en_sqlite_no_toca_extensiones():
    from sqlalchemy import func, select

    vacio = _engine_vacio()
    rag.crear_tablas_rag(vacio)
    rag.crear_tablas_rag(vacio)  # idempotente

    with rag.preparar_engine(vacio).connect() as conexion:
        assert conexion.execute(select(func.count()).select_from(rag.fragmento)).scalar() == 0


def test_buscar_en_postgres_ordena_por_distancia_del_coseno(monkeypatch):
    from sqlalchemy.dialects import postgresql

    fila = SimpleNamespace(
        _mapping={
            "partido_id": 7,
            "origen": "ficha",
            "seccion": "presion",
            "texto": "Texto.",
            "cifras": json.dumps({"cifras": [5.67], "formacion": [], "tramo": []}),
            "selecciones": json.dumps(["Spain", "England"]),
        }
    )
    motor = _Motor([fila])
    monkeypatch.setattr(rag, "preparar_engine", lambda e: e)

    filas = rag.buscar(motor, EmbebedorFalso(), "presión", partido_ids=(7, 8), limite=3)

    [sentencia] = motor.ejecutado
    sql = str(sentencia.compile(dialect=postgresql.dialect()))
    assert "<=> CAST(" in sql and "ORDER BY" in sql and "LIMIT" in sql
    assert "partido_id IN" in sql
    assert filas == [
        {
            "partido_id": 7,
            "origen": "ficha",
            "seccion": "presion",
            "texto": "Texto.",
            "selecciones": ["Spain", "England"],
            "cifras": [5.67],
            "formacion": [],
            "tramo": [],
        }
    ]


def test_buscar_restringe_a_los_partidos_pedidos(indice):
    engine, embebedor, _ = indice

    todos = rag.buscar(engine, embebedor, "goles", limite=10)
    del_final = rag.buscar(engine, embebedor, "goles", partido_ids=[FINAL], limite=10)
    de_otro = rag.buscar(engine, embebedor, "goles", partido_ids=[FINAL + 1])

    assert {f["partido_id"] for f in todos} == {FINAL}
    assert len(del_final) >= 5 and all(f["partido_id"] == FINAL for f in del_final)
    assert de_otro == []
    assert len(rag.buscar(engine, embebedor, "goles", limite=2)) == 2
    assert "embedding" not in todos[0]


def test_buscar_ordena_del_mas_al_menos_parecido(indice):
    engine, embebedor, _ = indice
    [consulta] = embebedor.vectores(["presión"], consulta=True)

    filas = rag.buscar(engine, embebedor, "presión", limite=5)

    vectores = embebedor.vectores([f["texto"] for f in filas])
    puntuaciones = [rag.similitud(consulta, v) for v in vectores]
    assert len(filas) == 5
    assert puntuaciones == sorted(puntuaciones, reverse=True)


class _Gold:
    """Un `Consultas` mínimo para fichas con casos raros (todo escrito a mano)."""

    def __init__(self, goles=(), resumen=(), xt=None, metricas=None, tramos=None, cambios=()):
        self._d = {
            "goles": list(goles),
            "resumen": list(resumen),
            "xt": xt or {"datos": []},
            "metricas": metricas or {"datos": []},
            "tramos": tramos or {"datos": []},
            "cambios": list(cambios),
        }

    def partido(self, partido_id):
        return {
            "datos": {
                "local": "Spain",
                "visitante": "England",
                "fase": "Fase inventada",
                "goles_local": 0,
                "goles_visitante": 0,
            }
        }

    def goles_y_ocasiones(self, partido_id):
        return {"datos": {"goles": self._d["goles"]}}

    def resumen_partido(self, partido_id):
        return {"datos": self._d["resumen"]}

    def xt_selecciones(self, partido_id):
        return self._d["xt"]

    def metricas_partido(self, partido_id):
        return self._d["metricas"]

    def metricas_tramos(self, partido_id):
        return self._d["tramos"]

    def cambios_tacticos(self, partido_id):
        return {"datos": self._d["cambios"]}


def _ficha(gold):
    return {f["seccion"]: f for f in rag.fragmentos_partido(gold, 1)}


def test_una_ficha_sin_goles_ni_datos_dice_lo_justo():
    fichas = _ficha(_Gold())

    assert fichas["resultado"]["texto"] == (
        "Fase inventada de la Euro 2024, España contra Inglaterra. "
        "Resultado: España 0, Inglaterra 0. No hubo goles."
    )
    assert fichas["sistema"]["texto"].endswith("Ninguna selección cambió de dibujo.")
    assert fichas["resultado"]["selecciones"] == ["Spain", "England"]
    assert fichas["resultado"]["respaldo"]["cifras"] == [0, 0]


def test_los_goles_cuentan_penalti_propia_puerta_asistencia_y_victoria():
    goles = [
        {
            "apodo": "Lamine",
            "seleccion": "Spain",
            "minuto": 10,
            "asistente": "Pedri",
            "penalti": True,
            "gol_de_la_victoria": True,
        },
        {"jugador": "Kane", "seleccion": "England", "minuto": 20, "en_propia_puerta": True},
        {"seleccion": "Spain", "minuto": 30},
    ]

    texto = _ficha(_Gold(goles=goles))["resultado"]["texto"]

    assert (
        "Gol de Lamine (España), de penalti en el minuto 10, asistencia de Pedri, "
        "el gol de la victoria."
    ) in texto
    assert "Gol de Kane (Inglaterra) en propia puerta en el minuto 20." in texto
    assert "Gol de un jugador (España) en el minuto 30." in texto
    assert "No hubo goles" not in texto


def test_el_ataque_cuenta_tiros_xg_xt_y_quien_genero_mas():
    resumen = [
        {"seleccion": "Spain", "xg": None, "tiros": 3, "tiros_a_puerta": 1, "pases_completados": 100},
        {"seleccion": "England", "xg": 0.456, "tiros": 5, "tiros_a_puerta": 2, "pases_completados": 80},
    ]
    xt = {"datos": [{"seleccion": "Spain", "xt": 1.234}], "lectura": {"genera_mas_xt": "Spain"}}

    ficha = _ficha(_Gold(resumen=resumen, xt=xt))["ataque"]

    assert "España tiró 3 veces (1 a puerta) sin xG en los datos de origen y completó 100 pases." in ficha["texto"]
    assert "Inglaterra tiró 5 veces (2 a puerta) con 0,46 de xG y completó 80 pases." in ficha["texto"]
    assert "España generó 1,23 de xT. Generó más amenaza España." in ficha["texto"]
    assert ficha["respaldo"]["cifras"] == [3, 1, 100, 0.46, 5, 2, 80, 1.23]


def test_la_presion_omite_lo_que_no_hay_y_nombra_a_quien_presiona_mas():
    metricas = {
        "datos": [
            {"seleccion": "Spain", "ppda": 5.0, "altura_recuperacion": 45.26},
            {"seleccion": "England", "ppda": None, "altura_recuperacion": None},
        ],
        "lectura": {"presiona_mas": "Spain", "recupera_mas_arriba": "England"},
    }

    texto = _ficha(_Gold(metricas=metricas))["presion"]["texto"]

    assert "España tuvo un PPDA de 5,00 y una altura media de recuperación de 45,3." in texto
    assert "Inglaterra tuvo" not in texto
    assert "Presionó más España (menor PPDA)." in texto
    assert "Recuperó el balón más arriba Inglaterra." in texto


def test_el_dominio_dice_en_que_tramos_subio_y_bajo():
    tramos = {
        "datos": [
            {"seleccion": "Spain", "tramo": "0-15", "field_tilt": 70.0},
            {"seleccion": "Spain", "tramo": "15-30", "field_tilt": 30.0},
            {"seleccion": "Spain", "tramo": "30-45", "field_tilt": 50.0},
        ],
        "lectura": {
            "Spain": {
                "mas_dominio": "0-15",
                "menos_dominio": "15-30",
                "tendencia": {"0-15": "sube", "15-30": "baja", "30-45": "estable"},
            }
        },
    }

    ficha = _ficha(_Gold(tramos=tramos))["dominio"]

    assert (
        "España dominó más en el tramo 0-15 (70 % de field tilt) y menos en el 15-30 (30 %)."
    ) in ficha["texto"]
    assert "Su dominio subió en los tramos 0-15." in ficha["texto"]
    assert "Su dominio bajó en los tramos 15-30." in ficha["texto"]
    assert "estable" not in ficha["texto"]
    assert ficha["respaldo"]["tramo"] == ["0-15", "15-30", "15-30", "0-15"]
    assert ficha["respaldo"]["cifras"] == [70, 30]


def test_el_sistema_cuenta_formaciones_y_solo_los_cambios_de_dibujo():
    metricas = {
        "datos": [
            {"seleccion": "Spain", "formacion_inicial": "4-3-3"},
            {"seleccion": "England", "formacion_inicial": None},
        ]
    }
    cambios = [
        {"cambia_dibujo": True, "seleccion": "England", "formacion": "3-4-3", "minuto": 60},
        {"cambia_dibujo": False, "seleccion": "Spain", "formacion": "4-4-2", "minuto": 70},
    ]

    ficha = _ficha(_Gold(metricas=metricas, cambios=cambios))["sistema"]

    assert "España empezó con 4-3-3." in ficha["texto"]
    assert "Inglaterra cambió a 3-4-3 en el minuto 60." in ficha["texto"]
    assert "4-4-2" not in ficha["texto"]
    assert "Ninguna selección" not in ficha["texto"]
    assert ficha["respaldo"]["formacion"] == ["4-3-3", "3-4-3"]


def test_un_informe_sin_cuerpo_o_sin_secciones_no_da_fragmentos():
    assert rag.fragmentos_informe("Sin secciones, solo texto.", ["Spain"]) == []
    assert rag.fragmentos_informe("## Vacía\n\n## Con texto\nHola.", ["Spain"]) == [
        {
            "seccion": "Con texto",
            "texto": "Con texto. Hola.",
            "respaldo": {"cifras": [], "formacion": [], "tramo": []},
            "selecciones": ["Spain"],
        }
    ]


def test_indexar_sin_partidos_no_inserta_nada():
    class SinPartidos:
        def listar_partidos(self):
            return {"datos": []}

    vacio = _engine_vacio()  # propio: `indexar` borra el índice del modelo
    rag.crear_tablas_rag(vacio)

    resumen = rag.indexar(vacio, SinPartidos(), EmbebedorFalso())

    assert resumen == {"fragmentos": 0, "informes": 0, "partidos": 0, "modelo": "falso"}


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
