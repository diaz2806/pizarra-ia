"""API HTTP del frontend. Solo envuelve lo que ya existe; lo único que escribe en Gold
son los partidos subidos (`/api/mi-partido`, ADR 0010).

Arranca con ``uvicorn pizarra.api.app:app --reload``; la documentación está en `/docs`.

- ``PIZARRA_DB_URL``: base de datos con Gold (usuario de solo lectura).
- ``PIZARRA_DB_URL_ESCRITURA``: la misma base con un usuario que pueda escribir; solo la
  usan subir y borrar partidos. Sin ella se usa ``PIZARRA_DB_URL``.
- ``PIZARRA_DATOS``: carpeta base de datos, con los eventos de Silver (``data``).
- ``PIZARRA_LLM`` y compañía: el modelo (ver `pizarra.agentes.llm`).

Los informes generados se guardan en ``informes/`` (los de selección y los de Preparar
rival, en ``informes/selecciones/`` y ``informes/rivales/``) y las alertas de cada partido, en
memoria: si cambian los datos, hay que pedir ``?regenerar=true`` y reiniciar. Las
respuestas verificadas del Analista, en ``informes/respuestas/`` (ver
`pizarra.api.respuestas`): si cambian los datos, se borra esa carpeta.

Los errores llegan al cliente como ``{"detail": ...}``, sin trazas ni rutas.
"""

import json
import logging
import os
import queue
import tempfile
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Query, Request, UploadFile
from fastapi import Path as ParametroRuta
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import create_engine

from pizarra.agentes.analista import Analista
from pizarra.agentes.informe import datos_informe, generar_informe
from pizarra.agentes.informe_seleccion import _buscar, generar_informe_seleccion
from pizarra.agentes.llm import crear_llm
from pizarra.agentes.observador import Observador
from pizarra.agentes.rival import preparar_rival
from pizarra.api.proactivo import Explicador, alerta_pedida, buscar_explicacion, clave_alerta
from pizarra.api.respuestas import Respuestas
from pizarra.consultas import Consultas
from pizarra.gold.modelo import aviso_base_desactualizada, columnas_que_faltan
from pizarra.ingesta.gold import resultado_eventos
from pizarra.ingesta import subida
from pizarra.ingesta.pipeline import leer_eventos_silver
from pizarra.metricas.calcular import rejilla_gold
from pizarra.replay.fuente import FuenteDirecto, ReplaySource
from pizarra.torneos import EURO_2024, TORNEOS

RAIZ = Path(__file__).resolve().parents[2]
ORIGEN_FRONTEND = "http://localhost:5173"  # el servidor de desarrollo de Vite
# Cuerpo máximo de una subida (el mayor de los dos endpoints admite 4 ficheros), más 1 MB.
MAX_CUERPO_SUBIDA = 4 * subida.MAX_BYTES + 1024 * 1024
VELOCIDAD_MAXIMA = 1000
MIN_PREGUNTA = 3  # caracteres, sin contar los espacios de los extremos
MAX_PREGUNTA = 500
MAX_SELECCION = 60  # caracteres del nombre o id de una selección
FORMATOS_SUBIDA = ("statsbomb", "wyscout")  # `formato` de POST /api/mi-partido
MAX_ALERTAS_EN_MEMORIA = 64  # partidos; la Euro 2024 tiene 51
CADA_DIRECTO = 5  # segundos entre dos lecturas de Gold en el flujo de un directo
MAX_JUGADORES_360 = 100  # jugadores de un partido (con suplentes caben de sobra)

# Campo que pinta el campo de juego -> columna de Silver (más `resultado`).
CAMPOS_EVENTO = {
    "periodo": "period",
    "minuto": "minute",
    "segundo": "second",
    "tipo": "tipo",
    "seleccion": "team",
    "jugador": "player",
    "x": "x",
    "y": "y",
    "fin_x": "fin_x",
    "fin_y": "fin_y",
    "xg": "shot_statsbomb_xg",
    "resultado": "resultado",
    # En un `Substitution`, quien entra (`jugador` es quien sale); `None` en el resto.
    "entra": "substitution_replacement",
    # Con él la app pide la foto 360 del evento (ADR 0018); `None` si el origen no lo trae.
    "evento_id": "id",
}

# Dónde se guardan las respuestas sobre todo el torneo (`informes/respuestas/0.json`).
CLAVE_TORNEO = 0

PartidoId = Annotated[int, ParametroRuta(ge=1, le=2**31 - 1)]
JugadorId = Annotated[int, ParametroRuta(ge=1, le=2**31 - 1)]
# Nombre (`Spain`) o id de la selección.
# `?torneo=`: el `origen` de un torneo (ADR 0016); la Euro si no se pide otro.
TorneoConsulta = Annotated[
    str, Query(pattern="^(" + "|".join(t.origen for t in TORNEOS) + ")$")
]
SeleccionRuta = Annotated[str, ParametroRuta(min_length=1, max_length=MAX_SELECCION)]

registro = logging.getLogger(__name__)


class AlertaPedida(BaseModel):
    """Identifica una alerta del replay. Se puede enviar tal cual llegó.

    Lo demás (descripción y cifras) se ignora: lo vuelve a calcular el Observador,
    para que el cliente no pueda dar por buena una cifra suya.
    """

    minuto: int
    segundo: int
    tipo: str
    seleccion: str
    # La parte; opcional para los clientes de antes del 25/12.
    periodo: int | None = None


class Pregunta(BaseModel):
    texto: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=MIN_PREGUNTA, max_length=MAX_PREGUNTA
        ),
    ]


def crear_app(
    consultas=None,
    datos=None,
    llm=None,
    informes=RAIZ / "informes",
    dormir=time.sleep,
    proactivo=None,
):
    """La aplicación. Sin argumentos, todo sale de las variables de entorno.

    La base de datos y el modelo se crean al usarlos por primera vez: la API arranca
    y muestra `/docs` aunque falten.
    """
    @asynccontextmanager
    async def al_arrancar(_app):
        # La API no se cae: si la base no está al día, avisa en el registro y responde 503.
        aviso = aviso_de_la_base()
        if aviso:
            registro.error(aviso)
        yield

    app = FastAPI(
        title="TacticFox",
        description="Datos: StatsBomb Open Data.",
        lifespan=al_arrancar,
    )
    recursos = {"consultas": consultas, "llm": llm}
    guardadas = Respuestas(Path(informes) / "respuestas")
    explicadas = Respuestas(Path(informes) / "explicaciones")

    def gold():
        if recursos["consultas"] is None:
            url = os.environ.get("PIZARRA_DB_URL")
            if not url:
                registro.error("Falta la variable de entorno PIZARRA_DB_URL")
                raise HTTPException(503, "La base de datos no está configurada")
            recursos["consultas"] = Consultas(url)
        return recursos["consultas"]

    # El exportador estático lee de aquí las alineaciones, que no tienen endpoint propio.
    app.state.gold = gold

    def motor_escritura():
        """El engine para subir y borrar partidos subidos (los únicos que escribe la API)."""
        url = os.environ.get("PIZARRA_DB_URL_ESCRITURA")
        if not url:
            return gold().engine
        if "escritura" not in recursos:
            recursos["escritura"] = create_engine(url)
        return recursos["escritura"]

    def modelo():
        if recursos["llm"] is None:
            recursos["llm"] = crear_llm()
        return recursos["llm"]

    def analista(al_progreso=None):
        return Analista(modelo(), gold(), al_progreso=al_progreso)

    def explicar_alerta(partido_id, alerta):
        """La explicación guardada de `alerta` o una nueva (se guarda si se verifica)."""
        clave = clave_alerta(alerta)
        guardada = buscar_explicacion(explicadas, partido_id, alerta, modelo().modelo)
        if guardada is not None:
            return {**guardada, "guardada": True}
        respuesta = asdict(analista().explicar(alerta, partido_id))
        explicadas.guardar(partido_id, clave, respuesta)
        return {**respuesta, "guardada": False}

    # `proactivo`: un `Explicador`, `False` para no explicar solo, o `None` para leer
    # PIZARRA_PROACTIVO (por defecto, sí).
    if proactivo is None:
        proactivo = os.environ.get("PIZARRA_PROACTIVO", "1") != "0"
    if proactivo is True:
        proactivo = Explicador(
            lambda partido_id, alerta: _solo_verificada(explicar_alerta(partido_id, alerta))
        )
    explicador = proactivo or None

    def responder(partido_id, texto, al_progreso=None):
        """La respuesta guardada o una nueva, que se guarda si está verificada."""
        # `partido_id=None`: pregunta sobre el torneo. Sus respuestas se guardan con la
        # clave `CLAVE_TORNEO`, que ningún partido tiene (`PartidoId` exige 1 o más).
        clave = CLAVE_TORNEO if partido_id is None else partido_id
        guardada = guardadas.buscar(clave, texto, modelo().modelo)
        if guardada is not None:
            return {**guardada, "guardada": True}
        respuesta = asdict(analista(al_progreso).responder(texto, partido_id))
        guardadas.guardar(clave, texto, respuesta)
        return {**respuesta, "guardada": False}

    def partido_o_404(partido_id):
        consultas = gold()  # fuera del `try`: sus errores no son un 404
        try:
            return consultas.partido(partido_id)
        except ValueError:
            raise HTTPException(404, "No existe el partido") from None

    def carpeta_datos():
        return datos or os.environ.get("PIZARRA_DATOS") or RAIZ / "data"

    def eventos_o_404(partido_id):
        base = carpeta_datos()
        try:
            eventos = leer_eventos_silver(base, partido_id)
        except FileNotFoundError:
            raise HTTPException(404, "No hay eventos de este partido") from None
        return eventos.assign(resultado=resultado_eventos(eventos))

    @lru_cache(maxsize=1)
    def rejilla():
        """La rejilla de xT de Gold, o `None`: sin ella no hay `amenaza_sostenida`."""
        try:
            return rejilla_gold(gold().engine)
        except Exception:
            registro.warning("Sin rejilla de xT: no habrá alertas de amenaza")
            return None

    @lru_cache(maxsize=MAX_ALERTAS_EN_MEMORIA)
    def alertas_de(partido_id):
        # Si no hay eventos lanza el 404, y las excepciones no se guardan.
        return tuple(_alertas(eventos_o_404(partido_id), rejilla()))

    estado = {"al_dia": False}

    def aviso_de_la_base():
        """El aviso si a Gold le faltan columnas del modelo; `None` si está al día.

        Si la base no está configurada o no responde, tampoco hay aviso: ya lo dirá
        cada ruta a su manera. Una vez al día, no se vuelve a mirar.
        """
        if estado["al_dia"]:
            return None
        if recursos["consultas"] is None and not os.environ.get("PIZARRA_DB_URL"):
            return None
        try:
            faltan = columnas_que_faltan(gold().engine)
        except Exception:
            registro.warning("No se ha podido comprobar si la base está al día", exc_info=True)
            return None
        if faltan:
            return aviso_base_desactualizada(faltan)
        estado["al_dia"] = True
        return None

    @app.middleware("http")
    async def base_al_dia(peticion, siguiente):
        ruta = peticion.url.path
        if ruta.startswith("/api/") and ruta != "/api/salud" and peticion.method != "OPTIONS":
            aviso = aviso_de_la_base()
            if aviso:
                return JSONResponse({"detail": aviso}, status_code=503)
        return await siguiente(peticion)

    @app.get("/api/salud")
    def salud():
        """`{"estado": "ok"}`, o `{"estado": "aviso", "aviso": ...}` si la base no está al día."""
        aviso = aviso_de_la_base()
        return {"estado": "aviso", "aviso": aviso} if aviso else {"estado": "ok"}

    @app.middleware("http")
    async def proteger_escrituras(peticion, siguiente):
        """Las peticiones con efectos (POST, DELETE y `regenerar`) solo desde la app.

        CORS impide leer la respuesta, no enviar la petición: sin esto, cualquier web
        abierta en el navegador podía subir un partido o regenerar un informe (CSRF). Se
        rechaza si `Origin` no es la app ni el propio servidor, o si el navegador dice
        que la petición viene de otro sitio (`Sec-Fetch-Site: cross-site`). Sin esas
        cabeceras (curl, scripts, tests) se deja pasar. Además, el tamaño de una subida se
        mira antes de leer el cuerpo: si no, se parsea entero antes del límite.
        """
        con_efectos = peticion.method in ("POST", "DELETE") or "regenerar" in peticion.query_params
        if con_efectos:
            origen = peticion.headers.get("origin")
            propio = str(peticion.base_url).rstrip("/")
            de_otro_sitio = peticion.headers.get("sec-fetch-site") == "cross-site"
            if (origen and origen not in (ORIGEN_FRONTEND, propio)) or de_otro_sitio:
                return JSONResponse({"detail": "Petición de otro origen"}, status_code=403)
        if peticion.method == "POST" and peticion.url.path.startswith("/api/mi-partido"):
            largo = peticion.headers.get("content-length", "")
            if not largo.isdecimal():
                return JSONResponse({"detail": "Falta el tamaño de la subida"}, status_code=411)
            if int(largo) > MAX_CUERPO_SUBIDA:
                return JSONResponse(
                    {"detail": f"La subida ocupa más de {MAX_CUERPO_SUBIDA // (1024 * 1024)} MB."},
                    status_code=413,
                )
        return await siguiente(peticion)

    @app.middleware("http")
    async def ocultar_errores(peticion, siguiente):
        # Un `exception_handler(Exception)` respondería por fuera de CORS.
        try:
            return await siguiente(peticion)
        except Exception:
            registro.exception("Error en %s", peticion.url.path)
            return JSONResponse({"detail": "Error interno"}, status_code=500)

    # Se añade después para que envuelva también las respuestas de error.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[ORIGEN_FRONTEND],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/torneos")
    def listar_torneos():
        """Los torneos que hay (`origen` es el valor de `?torneo=`), la Euro primero."""
        return [asdict(t) for t in TORNEOS]

    @app.get("/api/partidos")
    def listar_partidos(
        fase: str | None = None, torneo: TorneoConsulta = EURO_2024.origen
    ):
        """Partidos por fecha; `fase` como en StatsBomb (`Group Stage`, `Final`…)."""
        return gold().listar_partidos(fase, origen=torneo)

    @app.post("/api/mi-partido")
    def subir_partido(
        eventos: UploadFile,
        peticion: Request,
        alineaciones: UploadFile | None = None,
        partido: UploadFile | None = None,
        jugadores: UploadFile | None = None,
        formato: Annotated[str, Form()] = "statsbomb",
        local: Annotated[str, Form()] = "",
        visitante: Annotated[str, Form()] = "",
        fecha: Annotated[str, Form()] = "",
        competicion: Annotated[str, Form()] = "",
    ):
        """Sube un partido propio (ADR 0010) y devuelve `{partido_id}`.

        `formato=statsbomb` (por defecto): `eventos` (`events/<id>.json`) y `alineaciones`
        (`lineups/<id>.json`). `formato=wyscout`: `eventos` (los del partido), `partido` (su
        entrada de `matches`) y `jugadores` (`players`); pasan por `de_wyscout` y después por
        `ingerir_subido`. Más los datos del formulario."""
        if formato not in FORMATOS_SUBIDA:
            raise HTTPException(422, "El formato debe ser «statsbomb» o «wyscout».")
        if formato == "wyscout":
            ficheros = (("eventos", eventos), ("partido", partido), ("jugadores", jugadores))
        else:
            ficheros = (("eventos", eventos), ("alineaciones", alineaciones))
        faltan = [nombre for nombre, fichero in ficheros if fichero is None]
        if faltan:
            raise HTTPException(422, f"Falta el fichero de {', '.join(faltan)}.")
        largo = peticion.headers.get("content-length", "")
        if largo.isdecimal() and int(largo) > len(ficheros) * subida.MAX_BYTES + 1024 * 1024:
            raise HTTPException(422, "Los ficheros son demasiado grandes.")
        contenidos = []
        for nombre, fichero in ficheros:
            contenido = fichero.file.read(subida.MAX_BYTES + 1)  # con tope
            if len(contenido) > subida.MAX_BYTES:
                raise HTTPException(
                    422,
                    f"El fichero de {nombre} ocupa más de {subida.MAX_BYTES // (1024 * 1024)} MB.",
                )
            contenidos.append(contenido)
        metadatos = {
            "local": local,
            "visitante": visitante,
            "fecha": fecha,
            "competicion": competicion,
        }
        try:
            if formato == "wyscout":
                contenidos = _de_wyscout(*contenidos)
            partido_id = subida.ingerir_subido(
                motor_escritura(), *contenidos, metadatos, base=carpeta_datos()
            )
        except subida.ErrorSubida as error:
            raise HTTPException(422, str(error)) from None
        alertas_de.cache_clear()
        return {"partido_id": partido_id}

    @app.post("/api/mi-partido/comprobar")
    def comprobar_partido(
        eventos: UploadFile,
        peticion: Request,
        alineaciones: UploadFile | None = None,
        partido: UploadFile | None = None,
        jugadores: UploadFile | None = None,
    ):
        """Comprueba los ficheros de un partido propio sin guardar nada (T2102).

        Detecta el formato (StatsBomb o Wyscout) y devuelve `{formato, equipos, eventos,
        metricas}`, con cada métrica `calculable` o no y su `motivo`. No escribe en Gold
        ni en disco; un fichero que no vale es un 422."""
        subidos = (
            ("eventos", eventos),
            ("alineaciones", alineaciones),
            ("partido", partido),
            ("jugadores", jugadores),
        )
        largo = peticion.headers.get("content-length", "")
        if largo.isdecimal() and int(largo) > 4 * subida.MAX_BYTES + 1024 * 1024:
            raise HTTPException(422, "Los ficheros son demasiado grandes.")
        contenidos = {}
        for nombre, fichero in subidos:
            if fichero is None:
                continue
            contenido = fichero.file.read(subida.MAX_BYTES + 1)  # con tope
            if len(contenido) > subida.MAX_BYTES:
                raise HTTPException(
                    422,
                    f"El fichero de {nombre} ocupa más de {subida.MAX_BYTES // (1024 * 1024)} MB.",
                )
            contenidos[nombre] = contenido
        try:
            return subida.comprobar_subido(**contenidos)
        except subida.ErrorSubida as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/api/mi-partido")
    def listar_subidos():
        """Los partidos que ha subido el usuario."""
        return gold().listar_partidos(origen="subido")

    @app.delete("/api/mi-partido/{partido_id}")
    def borrar_partido_subido(partido_id: PartidoId):
        """Borra un partido subido. Los de la Euro no se pueden borrar."""
        try:
            subida.borrar_subido(motor_escritura(), partido_id, base=carpeta_datos())
        except subida.ErrorSubida as error:
            texto = str(error)
            codigo = 404 if "No existe" in texto else 503 if "escrituras" in texto else 403
            raise HTTPException(codigo, texto) from None
        alertas_de.cache_clear()
        guardadas.olvidar(partido_id)
        explicadas.olvidar(partido_id)
        (Path(informes) / f"{partido_id}.md").unlink(missing_ok=True)
        return {"partido_id": partido_id}

    @app.get("/api/partidos/{partido_id}")
    def partido(partido_id: PartidoId):
        """Fecha, fase, selecciones y marcador."""
        return partido_o_404(partido_id)

    @app.get("/api/partidos/{partido_id}/metricas")
    def metricas(partido_id: PartidoId):
        """Métricas del partido y por tramos, cada una con su fuente."""
        partido_o_404(partido_id)
        return {
            "partido": gold().metricas_partido(partido_id),
            "tramos": gold().metricas_tramos(partido_id),
            "resumen": gold().resumen_partido(partido_id),
        }

    @app.get("/api/partidos/{partido_id}/red-pases/{seleccion}")
    def red_pases(partido_id: PartidoId, seleccion: str):
        """Red de pases de una selección, por nombre (`Spain`) o id, con dorsales."""
        partido_o_404(partido_id)
        try:
            return gold().red_pases(partido_id, seleccion, dorsales=True)
        except (ValueError, OverflowError):
            raise HTTPException(404, "No existe la selección") from None

    @app.get("/api/partidos/{partido_id}/tiros")
    def tiros(partido_id: PartidoId):
        """Los tiros del partido con posición, xG y resultado, para el mapa de tiros."""
        partido_o_404(partido_id)
        return gold().tiros(partido_id)

    @app.get("/api/partidos/{partido_id}/xt-jugadores")
    def xt_jugadores(partido_id: PartidoId):
        """Los 5 jugadores con más xT de cada selección, con apodo y dorsal."""
        partido_o_404(partido_id)
        return gold().xt_ranking(partido_id)

    @app.get("/api/partidos/{partido_id}/xt-zonas")
    def xt_zonas(partido_id: PartidoId):
        """xT generado por cada selección desde cada zona (12 x 8), para la capa Amenaza."""
        partido_o_404(partido_id)
        return gold().xt_zonas(partido_id)

    @app.get("/api/partidos/{partido_id}/rivales-superados")
    def rivales_superados(partido_id: PartidoId):
        """Rivales superados por los pases de cada selección y jugador (ADR 0018).

        Un partido sin 360 responde `datos` vacío y un `aviso`.
        """
        partido_o_404(partido_id)
        return gold().rivales_superados(partido_id, limite=MAX_JUGADORES_360)

    @app.get("/api/partidos/{partido_id}/presion-al-recibir")
    def presion_al_recibir(partido_id: PartidoId):
        """Presión al recibir de cada selección y jugador (ADR 0018).

        Un partido sin 360 responde `datos` vacío y un `aviso`.
        """
        partido_o_404(partido_id)
        return gold().presion(partido_id, limite=MAX_JUGADORES_360)

    @app.get("/api/partidos/{partido_id}/foto-360/{evento_id}")
    def foto_360(
        partido_id: PartidoId,
        evento_id: Annotated[str, ParametroRuta(min_length=1, max_length=36)],
    ):
        """Foto 360 de un evento: jugadores visibles (sin nombre) y área visible."""
        partido_o_404(partido_id)
        try:
            return gold().foto_360(partido_id, evento_id)
        except ValueError:
            raise HTTPException(404, "No hay foto 360 de ese evento") from None

    @app.get("/api/partidos/{partido_id}/seguimiento")
    def seguimiento(
        partido_id: PartidoId,
        periodo: Annotated[int, Query(ge=1, le=4)] = 1,
        desde: Annotated[float, Query(ge=0, le=12000)] = 0,
        hasta: Annotated[float, Query(ge=0, le=12000)] = 60,
    ):
        """Seguimiento de los 22 jugadores y el balón (ADR 0020) de `periodo` entre los
        segundos de juego `desde` y `hasta`. Como mucho 300 segundos. Sin seguimiento, vacío
        y con `aviso`."""
        partido_o_404(partido_id)
        try:
            return gold().seguimiento(partido_id, periodo, desde, hasta)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/api/partidos/{partido_id}/colocacion")
    def colocacion(
        partido_id: PartidoId,
        periodo: Annotated[int, Query(ge=1, le=4)] = 1,
        desde: Annotated[float, Query(ge=0, le=12000)] = 0,
        hasta: Annotated[float, Query(ge=0, le=12000)] = 900,
    ):
        """Dónde se colocó cada jugador con balón y sin él (posición media y dibujo) entre
        `desde` y `hasta` de `periodo`, con el seguimiento (ADR 0020). Como mucho 1200 s."""
        partido_o_404(partido_id)
        try:
            return gold().colocacion(partido_id, periodo, desde, hasta)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/api/partidos/{partido_id}/fisico")
    def fisico(partido_id: PartidoId):
        """Lo que corrió cada jugador: distancia, velocidad punta y sprints (ADR 0020)."""
        partido_o_404(partido_id)
        return gold().fisico(partido_id)

    @app.get("/api/partidos/{partido_id}/presiones")
    def presiones(partido_id: PartidoId):
        """Las presiones destacadas del partido: 3 o más rivales sobre quien lleva el balón,
        con si lo recuperaron (ADR 0020)."""
        partido_o_404(partido_id)
        return gold().presiones(partido_id)

    @app.get("/api/partidos/{partido_id}/fotos-360")
    def fotos_360(
        partido_id: PartidoId,
        desde: Annotated[int, Query(ge=0, le=200)],
        hasta: Annotated[int, Query(ge=0, le=200)],
    ):
        """Fotos 360 de los eventos entre los minutos `desde` y `hasta` (incluidos).

        Como mucho 10 minutos de diferencia. Un partido sin 360 responde `datos` vacío
        y un `aviso`.
        """
        partido_o_404(partido_id)
        try:
            return gold().fotos_360(partido_id, desde, hasta)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/api/partidos/{partido_id}/jugadores/{jugador_id}")
    def jugador_en_partido(partido_id: PartidoId, jugador_id: JugadorId):
        """Un jugador en el partido: minutos, cifras, xT y sus acciones con posición."""
        partido_o_404(partido_id)
        try:
            return gold().jugador_en_partido(partido_id, jugador_id)
        except (ValueError, OverflowError):
            raise HTTPException(404, "El jugador no jugó este partido") from None

    @app.get("/api/partidos/{partido_id}/jugadores/{jugador_id}/seguimiento")
    def seguimiento_de_jugador(partido_id: PartidoId, jugador_id: JugadorId):
        """Un jugador en el seguimiento (ADR 0020): por dónde anduvo y lo que corrió."""
        partido_o_404(partido_id)
        return gold().seguimiento_de_jugador(partido_id, jugador_id)

    @app.get("/api/partidos/{partido_id}/replay", response_class=StreamingResponse)
    def replay(
        partido_id: PartidoId,
        velocidad: Annotated[float, Query(gt=0, le=VELOCIDAD_MAXIMA)] = 30,
        desde: Annotated[int, Query(ge=0)] = 0,
    ):
        """Server-Sent Events del partido a partir del minuto `desde`.

        Envía un `evento` por cada evento, una `alerta` detrás del que la provoca y
        un `fin` al acabar: al recibirlo hay que cerrar la conexión, o `EventSource`
        volverá a empezar. Si el Analista es proactivo, explica solo cada alerta y,
        cuando la explicación está verificada, la manda como `explicacion`
        (`{"alerta": ..., "respuesta": ...}`).
        """
        eventos = eventos_o_404(partido_id)
        fuente = ReplaySource(eventos, velocidad, desde, dormir)
        return StreamingResponse(
            _emitir(eventos, fuente, partido_id, explicador, rejilla()),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/api/directo")
    def listar_directo():
        """Partidos en directo y grabados, con estado, minuto y marcador (ADR 0015)."""
        return gold().partidos_directo()

    @app.get("/api/directo/{partido_id}/flujo", response_class=StreamingResponse)
    def flujo_directo(partido_id: PartidoId):
        """Server-Sent Events de un partido en directo, hasta que acaba.

        Los mismos mensajes que el replay (`evento`, `alerta`, `explicacion`, `fin`)
        más `estado` (`{"estado", "minuto"}` en cada lectura) y `estadisticas` (la
        instantánea de totales, cuando cambia). Termina con `fin` al llegar a un estado
        final (`FT`, `AET`, `PEN`); hay que cerrar la conexión entonces.
        """
        consultas = gold()
        try:
            consultas.estado_directo(partido_id)
        except ValueError:
            raise HTTPException(404, "No existe ese directo") from None

        def leer_eventos():
            try:
                return eventos_o_404(partido_id)
            except HTTPException:  # el primer evento aún no se ha grabado
                return None

        fuente = FuenteDirecto(
            leer_eventos,
            lambda: consultas.estado_directo(partido_id),
            lambda: consultas.ultima_lectura_directo(partido_id),
            cada=CADA_DIRECTO,
            dormir=dormir,
        )
        # Sin rejilla: en directo no hay coordenadas ni, por tanto, `amenaza_sostenida`.
        return StreamingResponse(
            _emitir_entregas(fuente.entregas(), Observador(), partido_id, explicador),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.post("/api/partidos/{partido_id}/explicar")
    def explicar(partido_id: PartidoId, pedida: AlertaPedida):
        """Explicación del Analista de una alerta, con fuentes y veredicto."""
        partido_o_404(partido_id)
        clave = pedida.model_dump(exclude_none=True)
        alerta = next(
            (
                alerta
                for alerta in alertas_de(partido_id)
                if all(getattr(alerta, campo) == valor for campo, valor in clave.items())
            ),
            None,
        )
        if alerta is None:
            raise HTTPException(404, "No existe esa alerta en el partido")
        with _modelo_disponible():
            return explicar_alerta(partido_id, alerta)

    @app.get("/api/torneo/ranking")
    def ranking_torneo(torneo: TorneoConsulta = EURO_2024.origen):
        """Una fila por selección con sus cifras de todo el torneo, de más a menos goles."""
        return gold().ranking_torneo(origen=torneo)

    @app.get("/api/torneo/goleadores")
    def goleadores_torneo(
        limite: Annotated[int, Query(ge=1, le=50)] = 10,
        torneo: TorneoConsulta = EURO_2024.origen,
    ):
        """Los máximos goleadores del torneo, con el xG de sus tiros."""
        return gold().goleadores_torneo(limite, origen=torneo)

    @app.post("/api/torneo/pregunta")
    def preguntar_del_torneo(pregunta: Pregunta):
        """Respuesta del Analista a una pregunta sobre todo el torneo."""
        with _modelo_disponible():
            return responder(None, pregunta.texto)

    @app.post("/api/torneo/pregunta/flujo")
    def preguntar_del_torneo_en_flujo(pregunta: Pregunta):
        """Como `/api/partidos/{partido_id}/pregunta/flujo`, sobre todo el torneo."""
        with _modelo_disponible():
            modelo()  # sin modelo, el 502 llega antes de abrir el flujo
        return StreamingResponse(
            _en_flujo(lambda avisar: responder(None, pregunta.texto, avisar)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.post("/api/partidos/{partido_id}/pregunta")
    def preguntar(partido_id: PartidoId, pregunta: Pregunta):
        """Respuesta del Analista a una pregunta, con fuentes y veredicto."""
        partido_o_404(partido_id)
        with _modelo_disponible():
            return responder(partido_id, pregunta.texto)

    @app.post("/api/partidos/{partido_id}/pregunta/flujo")
    def preguntar_en_flujo(partido_id: PartidoId, pregunta: Pregunta):
        """La misma respuesta, como SSE: antes, lo que va haciendo el Analista.

        Mensajes `progreso` (ver `Analista`), y al final `respuesta` o `error`.
        """
        partido_o_404(partido_id)
        with _modelo_disponible():
            modelo()  # sin modelo, el 502 llega antes de abrir el flujo
        return StreamingResponse(
            _en_flujo(lambda avisar: responder(partido_id, pregunta.texto, avisar)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/api/partidos/{partido_id}/informe", response_class=PlainTextResponse)
    def informe(partido_id: PartidoId, regenerar: bool = False):
        """Informe en Markdown: el de `informes/` o, si no está, uno nuevo que se guarda.

        Con `regenerar=true` se vuelve a generar aunque ya exista.
        """
        ruta = Path(informes) / f"{partido_id}.md"
        if ruta.is_file() and not regenerar:
            texto = ruta.read_text(encoding="utf-8")
        else:
            partido_o_404(partido_id)
            # Se mira antes: un `ValueError` del modelo no significa que falten datos.
            if not (
                gold().metricas_partido(partido_id)["datos"]
                and gold().metricas_tramos(partido_id)["datos"]
            ):
                raise HTTPException(404, "No hay datos para el informe de este partido")
            with _modelo_disponible():
                texto = generar_informe(partido_id, analista(), gold())
            _guardar(ruta, texto)
        return PlainTextResponse(texto, media_type="text/markdown")

    @app.get("/api/partidos/{partido_id}/informe/datos")
    def informe_datos(partido_id: PartidoId):
        """El informe por secciones y en JSON, cada una con su `fuente`.

        Nunca llama al modelo: `texto` es el Markdown ya guardado en `informes/` y, si
        aún no se ha generado, queda vacío (el informe se genera en `/informe`).
        """
        partido_o_404(partido_id)
        ruta = Path(informes) / f"{partido_id}.md"
        texto = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
        alertas = alertas_de(partido_id)  # sin eventos, 404
        try:
            return datos_informe(partido_id, gold(), alertas, texto)
        except ValueError:
            raise HTTPException(404, "No hay datos para el informe de este partido") from None

    def seleccion_o_404(seleccion, torneo=EURO_2024.origen):
        """(id, nombre) de la selección en Gold, o 404."""
        listado = gold().listar_partidos(origen=torneo)["datos"]
        try:
            return _buscar(seleccion.strip(), listado)
        except ValueError:
            raise HTTPException(404, "No existe la selección") from None

    def informe_de_seleccion(seleccion, regenerar, carpeta, generar, torneo):
        ident, _ = seleccion_o_404(seleccion, torneo)
        ruta = Path(informes) / carpeta / f"{ident}.md"
        if ruta.is_file() and not regenerar:
            texto = ruta.read_text(encoding="utf-8")
        else:
            with _modelo_disponible():
                agente = analista()  # un modelo mal configurado es un 502, no un 404
                try:
                    texto = generar(ident, agente, gold(), torneo)
                except ValueError:
                    # Sin métricas en Gold: no es un fallo del modelo.
                    raise HTTPException(
                        404, "No hay datos para el informe de esta selección"
                    ) from None
            _guardar(ruta, texto)
        return PlainTextResponse(texto, media_type="text/markdown")

    @app.get("/api/selecciones/{seleccion}/informe", response_class=PlainTextResponse)
    def informe_seleccion(
        seleccion: SeleccionRuta,
        regenerar: bool = False,
        torneo: TorneoConsulta = EURO_2024.origen,
    ):
        """Informe de la selección en Markdown (nombre o id), guardado en `informes/`."""
        return informe_de_seleccion(
            seleccion, regenerar, "selecciones", generar_informe_seleccion, torneo
        )

    @app.get("/api/selecciones/{seleccion}/rival", response_class=PlainTextResponse)
    def rival(
        seleccion: SeleccionRuta,
        regenerar: bool = False,
        torneo: TorneoConsulta = EURO_2024.origen,
    ):
        """«Preparar rival»: ficha de la selección con recomendaciones, en Markdown."""
        return informe_de_seleccion(seleccion, regenerar, "rivales", preparar_rival, torneo)

    @app.get("/api/selecciones/{seleccion}/estilo")
    def estilo(seleccion: SeleccionRuta, torneo: TorneoConsulta = EURO_2024.origen):
        """Estilo de juego de la selección en el torneo, con las que se le parecen."""
        ident, _ = seleccion_o_404(seleccion, torneo)
        respuesta = gold().estilo_juego(ident, origen=torneo)
        if not respuesta["datos"]:
            raise HTTPException(404, "Aún no hay estilos de juego calculados")
        return respuesta

    return app


def _de_wyscout(eventos, partido, jugadores):
    """Los tres ficheros de Wyscout como `(eventos, alineaciones)` de StatsBomb.

    `partido` es la entrada de `matches` del partido (o una lista con esa sola entrada).
    Lanza `ErrorSubida` con un motivo en español si algo no es lo que se espera.
    """
    return subida.de_wyscout(eventos, partido, jugadores)


@contextmanager
def _modelo_disponible():
    """Un fallo del modelo (apagado, sin clave…) se responde con un 502."""
    try:
        yield
    except HTTPException:
        raise
    except Exception:
        registro.exception("Ha fallado el Analista")
        raise HTTPException(502, "El Analista no está disponible") from None


def _guardar(ruta, texto):
    """Escribe el informe de una vez: nadie puede leerlo a medias.

    Si no se puede, queda en el registro y el informe se sirve igualmente.
    """
    temporal = None
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=ruta.parent, suffix=".tmp", delete=False
        ) as fichero:
            temporal = Path(fichero.name)
            fichero.write(texto)
        temporal.replace(ruta)
    except OSError:
        registro.exception("No se ha podido guardar el informe")
        if temporal:
            temporal.unlink(missing_ok=True)


def _no_esperar(segundos):
    pass


def _alertas(eventos, rejilla=None):
    """Todas las alertas del partido, en orden."""
    observador = Observador(rejilla)
    for evento in ReplaySource(eventos, dormir=_no_esperar):
        yield from observador.procesar(evento)


def _emitir(eventos, fuente, partido_id=None, explicador=None, rejilla=None):
    """Mensajes SSE de `fuente`, un tramo final del partido `eventos`.

    Con `explicador`, cada alerta se pide explicar y, tras cada evento, salen las
    explicaciones que ya estén listas.
    """
    observador = Observador(rejilla)
    anteriores = ReplaySource(eventos, dormir=_no_esperar)

    def entregas():
        for numero, evento in enumerate(fuente):
            if numero == 0:
                # El Observador necesita lo ya jugado para avisar igual que desde el 0.
                for anterior in anteriores:
                    if anterior["id"] == evento["id"]:
                        break
                    observador.procesar(anterior)
            yield "evento", evento

    yield from _emitir_entregas(entregas(), observador, partido_id, explicador)


def _emitir_entregas(entregas, observador, partido_id=None, explicador=None):
    """Mensajes SSE de unas `entregas` `(clase, dato)`, comunes al replay y al directo.

    `evento` (lo procesa el Observador), `estadisticas` (`procesar_estadisticas`; sale
    también como mensaje `estadisticas`) y `estado` (sale como `estado`). Las alertas
    de ambas salen como `alerta` y, con `explicador`, también sus explicaciones.
    """
    pendientes = []  # alertas de este flujo sin explicación enviada
    for clase, dato in entregas:
        if clase == "evento":
            yield _mensaje(
                "evento",
                {campo: dato.get(columna) for campo, columna in CAMPOS_EVENTO.items()},
            )
            alertas = observador.procesar(dato)
        elif clase == "estadisticas":
            yield _mensaje("estadisticas", dato)
            alertas = observador.procesar_estadisticas(dato)
        else:
            yield _mensaje(clase, dato)
            alertas = []
        for alerta in alertas:
            yield _mensaje("alerta", asdict(alerta))
            if explicador is not None:
                explicador.pedir(partido_id, alerta)
                pendientes.append(alerta)
        for alerta in list(pendientes):
            if (respuesta := explicador.lista(partido_id, alerta)) is not None:
                pendientes.remove(alerta)
                yield _mensaje(
                    "explicacion", {"alerta": alerta_pedida(alerta), "respuesta": respuesta}
                )
    yield _mensaje("fin", {})


def _solo_verificada(respuesta):
    """La respuesta si el Crítico la verificó; una sin verificar no se ofrece sola."""
    return respuesta if respuesta.get("verificada") else None


def _en_flujo(trabajo):
    """Mensajes SSE de `trabajo(avisar)`, que corre en otro hilo.

    Cada `avisar(paso)` sale como `progreso`; el resultado, como `respuesta`, y un
    fallo, como `error` sin detalles internos.
    """
    cola = queue.Queue()

    def correr():
        try:
            cola.put(("respuesta", trabajo(lambda paso: cola.put(("progreso", paso)))))
        except Exception:
            registro.exception("Ha fallado el Analista")
            cola.put(("error", {"detail": "El Analista no está disponible"}))

    threading.Thread(target=correr, daemon=True).start()
    while True:
        nombre, datos = cola.get()
        yield _mensaje(nombre, datos)
        if nombre != "progreso":
            return


def _mensaje(nombre, datos):
    # `json.dumps` escapa los saltos de línea: ningún dato puede cortar el mensaje.
    return f"event: {nombre}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n"


app = crear_app()
