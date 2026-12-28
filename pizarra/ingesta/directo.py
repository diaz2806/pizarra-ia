"""Modo directo (ADR 0015): grabar una lectura de API-Football en Bronze, Silver y Gold.

Cada lectura es la respuesta de `GET /fixtures?id=` (un elemento de `response`). Pasa por
el mismo camino que un partido subido (`pizarra.ingesta.subida`): se guarda en crudo, se
adapta a eventos de StatsBomb (`adaptadores.api_football`), se valida en Silver y se carga
en Gold con `origen = 'directo'` y el id `ID_BASE + fixture`.

Cada lectura sustituye los eventos, el marcador y las métricas del partido, y escribe de
nuevo `partido_directo`. `estadistica_directo` se acumula: una fila por estadística y por
`instante`. Las métricas que necesitan coordenadas salen vacías, sin error: API-Football no
las da.
"""

import http.client
import json
import logging
import os
import re
import socket
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete

from pizarra.gold import metricas as tablas_metricas
from pizarra.gold import modelo
from pizarra.ingesta.adaptadores.api_football import DESPLAZAMIENTO_IDS, adaptar_partido
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.pipeline import (
    TABLAS_SILVER,
    _ruta_silver,
    calcular_y_cargar_metricas,
    silver_de_eventos,
)
from pizarra.ingesta.subida import _equipos, _partido_df
from pizarra.metricas.calcular import rejilla_gold

ID_BASE = 2_100_000_000  # por debajo de 2**31 - 1; el de subidos empieza en 2_000_000_000

# Estadística de API-Football -> `clave` de `estadistica_directo`. Las demás se ignoran.
ESTADISTICAS = {
    "Ball Possession": "posesion",
    "expected_goals": "xg",
    "Total Shots": "tiros",
    "Shots on Goal": "tiros_a_puerta",
    "Shots off Goal": "tiros_fuera",
    "Blocked Shots": "tiros_bloqueados",
    "Total passes": "pases",
    "Passes accurate": "pases_completados",
    "Corner Kicks": "corners",
    "Fouls": "faltas",
    "Offsides": "fueras_de_juego",
    "Yellow Cards": "tarjetas_amarillas",
    "Red Cards": "tarjetas_rojas",
    "Goalkeeper Saves": "paradas",
}

# Lo que cuelga de `partido` y se recalcula en cada lectura (como `borrar_subido`): hay que
# vaciarlo antes de que `cargar_partido` sustituya la fila del partido.
TABLAS_DEL_PARTIDO = (
    tablas_metricas.metrica_tramo,
    tablas_metricas.metrica_partido,
    tablas_metricas.red_pases_nodo,
    tablas_metricas.red_pases_arista,
    tablas_metricas.xt_jugador,
    tablas_metricas.xt_seleccion,
    tablas_metricas.rivales_superados_jugador,
    tablas_metricas.rivales_superados_seleccion,
    tablas_metricas.presion_recibir_jugador,
    tablas_metricas.linea_defensiva_tramo,
    modelo.partido_directo,
)

registro = logging.getLogger(__name__)


@dataclass
class ResumenLectura:
    partido_id: int
    fixture: int
    estado: str
    minuto: int | None
    eventos: int
    goles_local: int
    goles_visitante: int
    estadisticas: int
    ruta_bronze: str
    descartados: dict = field(default_factory=dict)


def partido_id_de(fixture):
    return ID_BASE + int(fixture)


def _valor(texto):
    """`"55%"` → `55.0`, `"1.7"` → `1.7`, `3` → `3.0`; `None` o ilegible → `None`."""
    if texto is None or isinstance(texto, bool):
        return None
    if isinstance(texto, (int, float)):
        return float(texto)
    try:
        return float(str(texto).strip().rstrip("%").strip())
    except ValueError:
        return None


def _estadisticas(respuesta, equipos, instante, minuto, partido_id):
    ids = {id_ for id_, _ in equipos}
    filas = []
    for bloque in respuesta.get("statistics") or []:
        equipo = bloque.get("team") or {}
        seleccion = int(equipo.get("id") or 0) + DESPLAZAMIENTO_IDS
        if seleccion not in ids:
            continue
        for dato in bloque.get("statistics") or []:
            clave = ESTADISTICAS.get(dato.get("type"))
            valor = _valor(dato.get("value"))
            if clave is None or valor is None:
                continue
            filas.append(
                {
                    "partido_id": partido_id,
                    "seleccion_id": seleccion,
                    "instante": instante,
                    "minuto": minuto,
                    "clave": clave,
                    "valor": valor,
                }
            )
    return filas


def _guardar_bronze(base, fixture, respuesta):
    carpeta = base / "directo" / str(fixture)
    carpeta.mkdir(parents=True, exist_ok=True)
    numeros = [int(f.stem) for f in carpeta.glob("*.json") if re.fullmatch(r"\d+", f.stem)]
    ruta = carpeta / f"{max(numeros, default=0) + 1}.json"
    ruta.write_text(json.dumps(respuesta, ensure_ascii=False), encoding="utf-8")
    return ruta


def grabar_lectura(engine, base, respuesta, instante=None):
    """Graba una lectura de un partido en directo y devuelve su `ResumenLectura`.

    `base` es la carpeta de datos (la de `data/`), `respuesta` un elemento de `response` de
    `GET /fixtures?id=` e `instante` el momento de la lectura (por defecto, ahora, UTC sin zona).
    Todo lo de Gold va en una sola transacción. Lanza `ValueError` si la respuesta no se
    puede adaptar (por ejemplo, sin alineaciones todavía): no se guarda nada en Gold.
    """
    base = Path(base)
    instante = instante or datetime.utcnow()
    fixture = int(respuesta["fixture"]["id"])
    partido_id = partido_id_de(fixture)
    estado = respuesta["fixture"]["status"]["short"]
    minuto = respuesta["fixture"]["status"].get("elapsed")

    ruta_bronze = _guardar_bronze(base, fixture, respuesta)
    eventos_sb, alineaciones, descartados = adaptar_partido(respuesta)
    eventos, alineacion, cambios = silver_de_eventos(eventos_sb)
    metadatos = {
        "local": respuesta["teams"]["home"]["name"],
        "visitante": respuesta["teams"]["away"]["name"],
        "fecha": str(respuesta["fixture"]["date"])[:10],
        "competicion": (respuesta.get("league") or {}).get("round") or "Directo",
    }
    equipos = _equipos(eventos, alineacion, alineaciones, metadatos)
    partido = _partido_df(partido_id, equipos, eventos, metadatos)

    # Silver donde lo buscan `leer_eventos_silver` y `cargar_silver`; el origen va en el partido.
    partido_silver = partido.assign(origen=modelo.ORIGEN_DIRECTO)
    for tipo, tabla in zip(TABLAS_SILVER, (partido_silver, eventos, alineacion, cambios)):
        ruta = _ruta_silver(base, tipo, partido_id)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        _guardar_atomico(tabla, ruta)

    estadisticas = _estadisticas(respuesta, equipos, instante, minuto, partido_id)
    rejilla = rejilla_gold(engine)  # fuera de la transacción
    with modelo.preparar_engine(engine).begin() as conexion:
        for tabla in TABLAS_DEL_PARTIDO:
            conexion.execute(delete(tabla).where(tabla.c.partido_id == partido_id))
        cargar_partido(conexion, partido, eventos, alineacion, cambios, origen=modelo.ORIGEN_DIRECTO)
        calcular_y_cargar_metricas(conexion, partido_id, eventos, alineacion, cambios, rejilla)
        conexion.execute(
            modelo.partido_directo.insert(),
            [
                {
                    "partido_id": partido_id,
                    "fixture_id": fixture,
                    "estado": estado,
                    "minuto": minuto,
                    "actualizado": instante,
                }
            ],
        )
        if estadisticas:
            conexion.execute(modelo.estadistica_directo.insert(), estadisticas)

    fila = partido.iloc[0]
    return ResumenLectura(
        partido_id=partido_id,
        fixture=fixture,
        estado=estado,
        minuto=minuto,
        eventos=len(eventos),
        goles_local=int(fila["home_score"]),
        goles_visitante=int(fila["away_score"]),
        estadisticas=len(estadisticas),
        ruta_bronze=str(ruta_bronze),
        descartados=dict(descartados),
    )


# --- Petición a la API y bucle con presupuesto (T2804) ---------------------------------------

RAIZ = Path(__file__).resolve().parents[2]
URL_API = "https://v3.football.api-sports.io"
MAX_DIA_POR_DEFECTO = 95
CADA_MINIMO = 60  # segundos entre lecturas en juego
CADA_POR_DEFECTO = 80
CADA_EN_DESCANSO = 300  # estado `HT`
ESPERA_TRAS_FALLO = 30  # segundos antes de reintentar tras un fallo de red o un 5xx
ESTADOS_FINALES = ("FT", "AET", "PEN")
# Partidos que no se van a jugar (ahora): no tiene sentido seguir preguntando.
ESTADOS_SIN_JUEGO = ("PST", "CANC", "ABD", "AWD", "WO")


class ErrorClave(Exception):
    """Falta la clave `API_FOOTBALL_KEY`."""


class ErrorRed(Exception):
    """Fallo de red o respuesta 5xx: se puede reintentar."""


class ErrorApi(Exception):
    """La API contestó con errores (clave mala, cupo agotado...): no se reintenta."""


class ErrorBusqueda(Exception):
    """`--buscar` no encontró un único partido."""


def clave(raiz=RAIZ):
    """La clave de API-Football, del entorno o de `.env`. Nunca se escribe en la salida."""
    valor = os.environ.get("API_FOOTBALL_KEY")
    env = Path(raiz) / ".env"
    if not valor and env.exists():
        for linea in env.read_text(encoding="utf-8-sig").splitlines():
            nombre, _, resto = linea.partition("=")
            if nombre.strip() == "API_FOOTBALL_KEY":
                valor = resto.strip().strip('"').strip("'")
    if not valor:
        raise ErrorClave("Falta API_FOOTBALL_KEY (en el entorno o en .env).")
    return valor


def pedir(ruta, parametros):
    """`GET <ruta>?<parametros>` → `(datos, quedan)`; `quedan` es la cabecera de cupo (o `None`).

    Lanza `ErrorRed` ante un fallo de red, un tiempo agotado o un 5xx, y `ErrorApi` si la API
    informa de errores.
    """
    url = f"{URL_API}/{ruta}?{urllib.parse.urlencode(parametros)}"
    peticion = urllib.request.Request(url, headers={"x-apisports-key": clave()})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:
            quedan = respuesta.headers.get("x-ratelimit-requests-remaining")
            datos = json.load(respuesta)
    except urllib.error.HTTPError as error:
        # 5xx y 429 (demasiadas peticiones por minuto) son pasajeros: se reintenta.
        if error.code >= 500 or error.code == 429:
            raise ErrorRed(f"HTTP {error.code}") from error
        raise ErrorApi(f"HTTP {error.code}") from error
    # OSError cubre URLError, los tiempos agotados, los cortes de conexión y los de SSL
    # (frecuentes con una Wi-Fi inestable); HTTPException, una respuesta cortada.
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise ErrorRed(type(error).__name__) from error
    errores = datos.get("errors")
    if errores:
        # El límite por minuto también llega así, con HTTP 200: se reintenta.
        if isinstance(errores, dict) and "rateLimit" in errores:
            raise ErrorRed(f"límite de la API: {errores['rateLimit']}")
        raise ErrorApi(f"La API devolvió errores: {errores}")
    return datos, quedan


class Cupo:
    """Contador diario de peticiones en `<base>/directo/cupo-<fecha UTC>.json`."""

    def __init__(self, base, ahora, maximo=MAX_DIA_POR_DEFECTO):
        self.base = Path(base) / "directo"
        self.ahora = ahora
        self.maximo = maximo

    def _ruta(self):
        return self.base / f"cupo-{self.ahora().date().isoformat()}.json"

    def usadas(self):
        try:
            return int(json.loads(self._ruta().read_text(encoding="utf-8"))["peticiones"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    def agotado(self):
        return self.usadas() >= self.maximo

    def gastar(self):
        """Apunta una petición (antes de hacerla: una que falla también puede contar)."""
        self.base.mkdir(parents=True, exist_ok=True)
        self._ruta().write_text(json.dumps({"peticiones": self.usadas() + 1}), encoding="utf-8")


def _sin_acentos(texto):
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold()


def buscar_partido(texto, pedir, cupo):
    """El id del único partido en juego con un equipo cuyo nombre contiene `texto`.

    Gasta 1 petición (`fixtures?live=all`). Lanza `ErrorBusqueda` si hay varios o ninguno.
    """
    if cupo.agotado():
        raise ErrorBusqueda(f"Cupo diario agotado ({cupo.maximo} peticiones).")
    cupo.gastar()
    datos, _ = pedir("fixtures", {"live": "all"})
    aguja = _sin_acentos(texto)
    encontrados = [
        p
        for p in datos.get("response") or []
        if any(aguja in _sin_acentos(p["teams"][lado]["name"]) for lado in ("home", "away"))
    ]
    if not encontrados:
        raise ErrorBusqueda(f"Ningún partido en juego tiene un equipo que contenga «{texto}».")
    if len(encontrados) > 1:
        lista = "; ".join(
            f"{p['fixture']['id']}: {p['teams']['home']['name']} - {p['teams']['away']['name']}"
            for p in encontrados
        )
        raise ErrorBusqueda(f"Hay varios partidos para «{texto}» ({lista}). Usa --fixture.")
    return int(encontrados[0]["fixture"]["id"])


def _inicio(respuesta):
    """La hora de inicio del partido, en UTC sin zona (como `ahora()`)."""
    texto = respuesta["fixture"].get("date")
    try:
        momento = datetime.fromisoformat(str(texto))
    except ValueError:
        return None
    if momento.tzinfo is not None:
        momento = momento.astimezone(timezone.utc).replace(tzinfo=None)
    return momento


def _guardar_atomico(tabla, ruta, intentos=5, dormir=None):
    """Escribe el pickle en un temporal y lo cambia por el bueno de una vez.

    El SSE y el hilo de avisos leen este Silver cada pocos segundos: con `to_pickle`
    directo podían leerlo a medio escribir. En Windows, `os.replace` falla con
    `PermissionError` si otro proceso tiene el fichero abierto justo entonces: se
    reintenta unas veces.
    """
    import time

    dormir = dormir or time.sleep
    temporal = ruta.with_name(ruta.name + ".tmp")
    tabla.to_pickle(temporal)
    for intento in range(intentos):
        try:
            os.replace(temporal, ruta)
            return
        except PermissionError:
            if intento == intentos - 1:
                raise
            dormir(0.2)


@dataclass
class ResumenBucle:
    motivo: str  # "final", "cupo", "sin_juego" o "no_existe"
    peticiones: int = 0
    lecturas: int = 0
    fallos: int = 0
    estado: str | None = None


def _grabar(engine, base, respuesta, ahora, resumen, avisar):
    try:
        lectura = grabar_lectura(engine, base, respuesta, ahora())
    except ValueError as error:  # por ejemplo, sin alineaciones todavía
        avisar(f"Lectura no grabada: {error}")
        return
    except Exception as error:  # noqa: BLE001 — un fallo al grabar no para el directo
        registro.exception("Lectura no grabada")
        avisar(f"Lectura no grabada ({type(error).__name__}: {error}); sigo con la siguiente.")
        return
    resumen.lecturas += 1
    avisar(
        f"{lectura.estado} min {lectura.minuto}: {lectura.goles_local}-{lectura.goles_visitante}, "
        f"{lectura.eventos} eventos."
    )


def bucle(engine, base, fixture, *, pedir, dormir, ahora, cada=CADA_POR_DEFECTO,
          max_dia=MAX_DIA_POR_DEFECTO, avisar=print):
    """Lee el partido `fixture` hasta que acabe o se agote el cupo del día.

    `pedir(ruta, parametros) -> (datos, quedan)`, `dormir(segundos)` y `ahora() -> datetime`
    (UTC sin zona) se reciben como parámetros para probarlo sin red ni esperas. Cada `cada`
    segundos en juego (mínimo 60), cada 5 min en el descanso; antes del partido (`NS`) espera
    hasta la hora de inicio sin gastar peticiones. Un fallo de red o un 5xx no lo para: espera
    y reintenta. Devuelve un `ResumenBucle`.
    """
    cada = max(int(cada), CADA_MINIMO)
    cupo = Cupo(base, ahora, max_dia)
    resumen = ResumenBucle(motivo="cupo")
    while True:
        if cupo.agotado():
            avisar(f"Cupo diario agotado ({cupo.usadas()}/{max_dia} peticiones): paro.")
            resumen.motivo = "cupo"
            return resumen
        cupo.gastar()
        resumen.peticiones += 1
        try:
            datos, quedan = pedir("fixtures", {"id": fixture})
        except ErrorRed as error:
            resumen.fallos += 1
            avisar(
                f"Fallo de red ({error}); fallos hasta ahora: {resumen.fallos}. "
                f"Reintento en {ESPERA_TRAS_FALLO} s."
            )
            dormir(ESPERA_TRAS_FALLO)
            continue

        respuestas = datos.get("response") or []
        if not respuestas:
            avisar(f"No existe el partido {fixture}.")
            resumen.motivo = "no_existe"
            return resumen
        respuesta = respuestas[0]
        estado = respuesta["fixture"]["status"]["short"]
        resumen.estado = estado

        sin_cupo_api = quedan is not None and str(quedan).isdigit() and int(quedan) <= 0
        if sin_cupo_api and estado not in ESTADOS_FINALES:
            if estado != "NS":
                _grabar(engine, base, respuesta, ahora, resumen, avisar)
            avisar("La API dice que no quedan peticiones hoy: paro.")
            resumen.motivo = "cupo"
            return resumen

        if estado == "NS":
            inicio = _inicio(respuesta)
            falta = (inicio - ahora()).total_seconds() if inicio else 0
            espera = max(falta, cada)
            avisar(f"El partido no ha empezado (NS): espero {int(espera)} s sin gastar peticiones.")
            dormir(espera)
            continue
        if estado in ESTADOS_SIN_JUEGO:
            avisar(f"El partido está en estado {estado}: no se jugará ahora. Paro.")
            resumen.motivo = "sin_juego"
            return resumen

        _grabar(engine, base, respuesta, ahora, resumen, avisar)
        if estado in ESTADOS_FINALES:
            avisar(f"Partido terminado ({estado}). Peticiones usadas hoy: {cupo.usadas()}.")
            resumen.motivo = "final"
            return resumen
        dormir(CADA_EN_DESCANSO if estado == "HT" else cada)
