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

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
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
        tabla.to_pickle(ruta)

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
