"""RAG sobre la Euro 2024: fragmentos de texto con embeddings, para buscar por significado.

Qué se indexa (`fragmentos_partido`, `fragmentos_informe`):

- Una **ficha** por partido, escrita por código a partir de Gold, en cinco secciones:
  resultado, ataque, presión, dominio y sistema. Así hay texto de los 51 partidos sin
  esperar a generar sus informes con el LLM, y cada cifra sale de Gold.
- Los **informes verificados** que haya en `informes/<partido_id>.md` (los escribe el
  Analista y los revisa el Crítico), una sección `##` por fragmento.

Cada fragmento guarda su texto, las cifras que contiene (`cifras`, para que el Crítico
pueda respaldarlas) y su **embedding**: un vector de números que representa su
significado, calculado por un modelo de Ollama (`nomic-embed-text` por defecto). Dos
textos que dicen lo mismo con otras palabras tienen vectores cercanos.

Dónde se guarda: `gold.fragmento`. En PostgreSQL la columna es de tipo `vector`
(extensión pgvector) y la búsqueda la hace la base de datos con la distancia del coseno
(`<=>`). En SQLite (tests) el vector se guarda como texto y se compara en Python.

Cómo se busca (`buscar`): se calcula el embedding de la pregunta y se devuelven los
fragmentos más cercanos. Ver el ADR 0007.
"""

import json
import logging
import math
import os
import re
from pathlib import Path

from sqlalchemy import (
    Column,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    TypeDecorator,
    delete,
    select,
    text,
)
from sqlalchemy.types import UserDefinedType

from pizarra.agentes.critico import CIFRA
from pizarra.gold.modelo import ESQUEMA, preparar_engine
from pizarra.selecciones import FASES_ES, nombre_es

MODELO_EMBEDDINGS = "nomic-embed-text"
URL_EMBEDDINGS = "http://localhost:11434/v1"
MAX_FRAGMENTOS = 8

registro = logging.getLogger(__name__)


# --- Embeddings -------------------------------------------------------------------


class Embebedor:
    """Calcula embeddings con la API compatible con OpenAI de Ollama.

    `PIZARRA_EMBED_MODELO` (por defecto `nomic-embed-text`) y `PIZARRA_EMBED_URL` (por
    defecto Ollama en local; desde el contenedor de Airflow,
    `http://host.docker.internal:11434/v1`).
    """

    def __init__(self, modelo=None, url=None):
        from openai import OpenAI

        self.modelo = modelo or os.environ.get("PIZARRA_EMBED_MODELO") or MODELO_EMBEDDINGS
        self._cliente = OpenAI(
            base_url=url or os.environ.get("PIZARRA_EMBED_URL") or URL_EMBEDDINGS,
            api_key=os.environ.get("PIZARRA_LLM_CLAVE") or "ollama",
            timeout=120,
        )

    def vectores(self, textos, consulta=False):
        """Un vector por texto. `consulta` distingue la pregunta de los documentos."""
        # nomic-embed-text está entrenado con estos prefijos y sin ellos busca peor.
        if self.modelo.startswith("nomic"):
            prefijo = "search_query: " if consulta else "search_document: "
            textos = [prefijo + t for t in textos]
        respuesta = self._cliente.embeddings.create(model=self.modelo, input=list(textos))
        return [dato.embedding for dato in respuesta.data]


def similitud(a, b):
    """Similitud del coseno entre dos vectores (1 = mismo sentido)."""
    producto = sum(x * y for x, y in zip(a, b))
    normas = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return producto / normas if normas else 0.0


# --- Tabla ------------------------------------------------------------------------


class _Pgvector(UserDefinedType):
    """La columna `vector` de pgvector, sin dimensión fija (vale para cualquier modelo)."""

    cache_ok = True

    def get_col_spec(self, **_):
        return "VECTOR"


class Vector(TypeDecorator):
    """`vector` en PostgreSQL y texto en SQLite; en Python, una lista de floats."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_Pgvector())
        return dialect.type_descriptor(Text())

    def process_bind_param(self, valor, dialect):
        return None if valor is None else "[" + ",".join(repr(float(x)) for x in valor) + "]"

    def process_result_value(self, valor, dialect):
        if valor is None:
            return None
        if isinstance(valor, str):
            return [float(x) for x in valor.strip("[]").split(",") if x]
        return [float(x) for x in valor]


# Tablas del RAG aparte del modelo Gold: si falta pgvector, solo falla el RAG.
metadata_rag = MetaData(schema=ESQUEMA)

fragmento = Table(
    "fragmento",
    metadata_rag,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("partido_id", Integer, nullable=False),
    Column("origen", String, nullable=False),  # "ficha" o "informe"
    Column("seccion", String, nullable=False),
    Column("texto", Text, nullable=False),
    Column("cifras", Text, nullable=False),  # JSON: las cifras que aparecen en el texto
    Column("selecciones", Text, nullable=False),  # JSON: las dos del partido, en Gold
    Column("modelo", String, nullable=False),  # modelo de embeddings
    Column("embedding", Vector, nullable=False),
    Index("ix_fragmento_partido_id", "partido_id"),
)


def crear_tablas_rag(engine):
    """Crea `gold.fragmento`. En PostgreSQL, antes, la extensión pgvector."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conexion:
            conexion.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    metadata_rag.create_all(preparar_engine(engine))


# --- Fragmentos -------------------------------------------------------------------


class _Ficha:
    """Junta frases y lo que el Crítico necesita para respaldarlas.

    `respaldo` tiene las cifras tal como se escriben (`cifras`), las formaciones
    (`formacion`) y los tramos (`tramo`): las mismas claves que en el resto de datos.
    """

    def __init__(self):
        self.frases = []
        self.respaldo = {"cifras": [], "formacion": [], "tramo": []}

    def cifra(self, valor, decimales=2):
        if decimales == 0:
            numero = int(round(float(valor)))
            self.respaldo["cifras"].append(numero)
            return str(numero)
        numero = round(float(valor), decimales)
        self.respaldo["cifras"].append(numero)
        return f"{numero:.{decimales}f}".replace(".", ",")

    def entero(self, valor):
        self.respaldo["cifras"].append(int(valor))
        return str(int(valor))

    def formacion(self, valor):
        self.respaldo["formacion"].append(valor)
        return valor

    def tramo(self, valor):
        self.respaldo["tramo"].append(valor)
        return valor

    def texto(self):
        return " ".join(self.frases)


def fragmentos_partido(consultas, partido_id):
    """La ficha de un partido en cinco fragmentos, todo sacado de Gold.

    Devuelve dicts con `seccion`, `texto`, `cifras` y `selecciones`.
    """
    partido = consultas.partido(partido_id)["datos"]
    local, visitante = partido["local"], partido["visitante"]
    es = {local: nombre_es(local), visitante: nombre_es(visitante)}
    fase = FASES_ES.get(partido["fase"], partido["fase"])
    cabecera = f"{fase} de la Euro 2024, {es[local]} contra {es[visitante]}"
    fragmentos = []

    def nuevo(seccion, ficha):
        fragmentos.append(
            {
                "seccion": seccion,
                "texto": f"{cabecera}. {ficha.texto()}",
                "respaldo": ficha.respaldo,
                "selecciones": [local, visitante],
            }
        )

    # Resultado y goles.
    ficha = _Ficha()
    ficha.frases.append(
        f"Resultado: {es[local]} {ficha.entero(partido['goles_local'])}, "
        f"{es[visitante]} {ficha.entero(partido['goles_visitante'])}."
    )
    goles = consultas.goles_y_ocasiones(partido_id)["datos"]["goles"]
    for gol in goles:
        quien = gol.get("apodo") or gol.get("jugador") or "un jugador"
        detalle = " en propia puerta" if gol.get("en_propia_puerta") else ""
        detalle += ", de penalti" if gol.get("penalti") else ""
        victoria = ", el gol de la victoria" if gol.get("gol_de_la_victoria") else ""
        asistencia = f", asistencia de {gol['asistente']}" if gol.get("asistente") else ""
        ficha.frases.append(
            f"Gol de {quien} ({es.get(gol['seleccion'], gol['seleccion'])}){detalle} "
            f"en el minuto {ficha.entero(gol['minuto'])}{asistencia}{victoria}."
        )
    if not goles:
        ficha.frases.append("No hubo goles.")
    nuevo("resultado", ficha)

    # Ataque: tiros, xG y xT.
    ficha = _Ficha()
    for fila in consultas.resumen_partido(partido_id)["datos"]:
        nombre = es.get(fila["seleccion"], fila["seleccion"])
        con_xg = (
            f"con {ficha.cifra(fila['xg'])} de xG"
            if fila["xg"] is not None
            else "sin xG en los datos de origen"
        )
        ficha.frases.append(
            f"{nombre} tiró {ficha.entero(fila['tiros'])} veces "
            f"({ficha.entero(fila['tiros_a_puerta'])} a puerta) {con_xg} y completó "
            f"{ficha.entero(fila['pases_completados'])} pases."
        )
    xt = consultas.xt_selecciones(partido_id)
    for fila in xt["datos"]:
        nombre = es.get(fila["seleccion"], fila["seleccion"])
        ficha.frases.append(f"{nombre} generó {ficha.cifra(fila['xt'])} de xT.")
    if mas := xt.get("lectura", {}).get("genera_mas_xt"):
        ficha.frases.append(f"Generó más amenaza {es.get(mas, mas)}.")
    nuevo("ataque", ficha)

    # Presión.
    ficha = _Ficha()
    metricas = consultas.metricas_partido(partido_id)
    for fila in metricas["datos"]:
        nombre = es.get(fila["seleccion"], fila["seleccion"])
        partes = []
        if fila.get("ppda") is not None:
            partes.append(f"un PPDA de {ficha.cifra(fila['ppda'])}")
        if fila.get("altura_recuperacion") is not None:
            partes.append(
                f"una altura media de recuperación de "
                f"{ficha.cifra(fila['altura_recuperacion'], 1)}"
            )
        if partes:
            ficha.frases.append(f"{nombre} tuvo {' y '.join(partes)}.")
    lectura = metricas.get("lectura", {})
    if mas := lectura.get("presiona_mas"):
        ficha.frases.append(f"Presionó más {es.get(mas, mas)} (menor PPDA).")
    if arriba := lectura.get("recupera_mas_arriba"):
        ficha.frases.append(f"Recuperó el balón más arriba {es.get(arriba, arriba)}.")
    nuevo("presion", ficha)

    # Dominio por tramos.
    ficha = _Ficha()
    tramos = consultas.metricas_tramos(partido_id)
    tilt = {(f["seleccion"], f["tramo"]): f.get("field_tilt") for f in tramos["datos"]}
    for seleccion, lectura_tramos in tramos.get("lectura", {}).items():
        nombre = es.get(seleccion, seleccion)
        alto, bajo = lectura_tramos["mas_dominio"], lectura_tramos["menos_dominio"]
        ficha.frases.append(
            f"{nombre} dominó más en el tramo {ficha.tramo(alto)} "
            f"({ficha.cifra(tilt[(seleccion, alto)], 0)} % de field tilt) y menos en el "
            f"{ficha.tramo(bajo)} ({ficha.cifra(tilt[(seleccion, bajo)], 0)} %)."
        )
        bajadas = [ficha.tramo(t) for t, s in lectura_tramos["tendencia"].items() if s == "baja"]
        subidas = [ficha.tramo(t) for t, s in lectura_tramos["tendencia"].items() if s == "sube"]
        if subidas:
            ficha.frases.append(f"Su dominio subió en los tramos {', '.join(subidas)}.")
        if bajadas:
            ficha.frases.append(f"Su dominio bajó en los tramos {', '.join(bajadas)}.")
    nuevo("dominio", ficha)

    # Sistema: formaciones y cambios.
    ficha = _Ficha()
    for fila in metricas["datos"]:
        if fila.get("formacion_inicial"):
            nombre = es.get(fila["seleccion"], fila["seleccion"])
            ficha.frases.append(f"{nombre} empezó con {ficha.formacion(fila['formacion_inicial'])}.")
    cambios = [c for c in consultas.cambios_tacticos(partido_id)["datos"] if c.get("cambia_dibujo")]
    for cambio in cambios:
        nombre = es.get(cambio["seleccion"], cambio["seleccion"])
        ficha.frases.append(
            f"{nombre} cambió a {ficha.formacion(cambio['formacion'])} en el minuto "
            f"{ficha.entero(cambio['minuto'])}."
        )
    if not cambios:
        ficha.frases.append("Ninguna selección cambió de dibujo.")
    nuevo("sistema", ficha)
    return fragmentos


_SECCION = re.compile(r"^##\s+(.+)$", re.MULTILINE)
_FORMACION = re.compile(r"\b\d(?:-\d){2,4}\b")
_TRAMO = re.compile(r"\b\d{1,2}-\d{2}\+?")


def fragmentos_informe(texto, selecciones):
    """Un fragmento por sección `##` de un informe verificado en Markdown."""
    piezas = _SECCION.split(texto)
    fragmentos = []
    for titulo, cuerpo in zip(piezas[1::2], piezas[2::2]):
        cuerpo = " ".join(cuerpo.split())
        if not cuerpo:
            continue
        # El informe ya pasó por el Crítico: sus cifras salen de Gold.
        respaldo = {
            "cifras": [
                float(m["numero"].replace(",", "."))
                for m in CIFRA.finditer(cuerpo)
                if m["numero"]
            ],
            "formacion": _FORMACION.findall(cuerpo),
            "tramo": _TRAMO.findall(cuerpo),
        }
        fragmentos.append(
            {
                "seccion": titulo.strip(),
                "texto": f"{titulo.strip()}. {cuerpo}",
                "respaldo": respaldo,
                "selecciones": selecciones,
            }
        )
    return fragmentos


# --- Indexar y buscar ---------------------------------------------------------------


def indexar(engine, consultas, embebedor, carpeta_informes=None):
    """Rehace `gold.fragmento` para el modelo de `embebedor`. Devuelve un resumen."""
    filas = []
    for partido in consultas.listar_partidos()["datos"]:
        partido_id = partido["id"]
        selecciones = [partido["local"], partido["visitante"]]
        piezas = [("ficha", f) for f in fragmentos_partido(consultas, partido_id)]
        ruta = Path(carpeta_informes) / f"{partido_id}.md" if carpeta_informes else None
        if ruta is not None and ruta.is_file():
            informe = fragmentos_informe(ruta.read_text(encoding="utf-8"), selecciones)
            piezas += [("informe", f) for f in informe]
        for origen, pieza in piezas:
            filas.append({"partido_id": partido_id, "origen": origen, **pieza})

    vectores = []
    for inicio in range(0, len(filas), 32):  # por lotes, para no pasar un texto enorme
        lote = filas[inicio : inicio + 32]
        vectores += embebedor.vectores([fila["texto"] for fila in lote])

    with preparar_engine(engine).begin() as conexion:
        conexion.execute(delete(fragmento).where(fragmento.c.modelo == embebedor.modelo))
        if filas:
            conexion.execute(
                fragmento.insert(),
                [
                    {
                        "partido_id": fila["partido_id"],
                        "origen": fila["origen"],
                        "seccion": fila["seccion"],
                        "texto": fila["texto"],
                        "cifras": json.dumps(fila["respaldo"]),
                        "selecciones": json.dumps(fila["selecciones"]),
                        "modelo": embebedor.modelo,
                        "embedding": vector,
                    }
                    for fila, vector in zip(filas, vectores)
                ],
            )
    return {
        "fragmentos": len(filas),
        "informes": len({f["partido_id"] for f in filas if f["origen"] == "informe"}),
        "partidos": len({f["partido_id"] for f in filas}),
        "modelo": embebedor.modelo,
    }


def buscar(engine, embebedor, pregunta, partido_ids=None, limite=5):
    """Los `limite` fragmentos más cercanos a `pregunta`, del más al menos parecido.

    `partido_ids` restringe a esos partidos. Cada fila trae `partido_id`, `origen`,
    `seccion`, `texto`, `selecciones` y lo que respalda sus cifras para el Crítico
    (`cifras`, `formacion` y `tramo`).
    """
    [consulta] = embebedor.vectores([pregunta], consulta=True)
    engine = preparar_engine(engine)
    columnas = [
        fragmento.c.partido_id,
        fragmento.c.origen,
        fragmento.c.seccion,
        fragmento.c.texto,
        fragmento.c.cifras,
        fragmento.c.selecciones,
    ]
    condicion = fragmento.c.modelo == embebedor.modelo
    if partido_ids is not None:
        condicion &= fragmento.c.partido_id.in_(list(partido_ids))

    with engine.connect() as conexion:
        if engine.dialect.name == "postgresql":
            # pgvector: `<=>` es la distancia del coseno; la ordena la base de datos.
            distancia = fragmento.c.embedding.op("<=>")(
                text("CAST(:consulta AS vector)").bindparams(
                    consulta=Vector().process_bind_param(consulta, None)
                )
            )
            sentencia = select(*columnas).where(condicion).order_by(distancia).limit(limite)
            filas = [dict(f._mapping) for f in conexion.execute(sentencia)]
        else:
            todas = conexion.execute(select(*columnas, fragmento.c.embedding).where(condicion))
            puntuadas = sorted(
                ((similitud(consulta, f.embedding), dict(f._mapping)) for f in todas),
                key=lambda par: par[0],
                reverse=True,
            )
            filas = [fila for _, fila in puntuadas[:limite]]
            for fila in filas:
                fila.pop("embedding", None)

    for fila in filas:
        fila.update(json.loads(fila.pop("cifras")))
        fila["selecciones"] = json.loads(fila["selecciones"])
    return filas
