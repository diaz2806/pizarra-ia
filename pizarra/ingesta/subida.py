"""Ingesta de un partido subido por el usuario (ADR 0010).

La entrada es el `events/<id>.json` y el `lineups/<id>.json` de StatsBomb Open Data
más unos metadatos. Pasa por el mismo camino que la Euro (`pipeline.silver_de_eventos`:
Bronze → Silver con Pandera, y `pipeline.calcular_y_cargar_metricas`) y se guarda en las
mismas tablas de Gold con `origen = 'subido'`.

Lo subido es contenido, nunca instrucciones: no se ejecuta ni se interpola en SQL, todo
va por SQLAlchemy con parámetros. Si algo falla, no queda nada a medias: el partido y
sus métricas se guardan en una sola transacción.
"""

import json
import logging
import uuid
from datetime import date
from pathlib import Path

import pandas as pd
from pandera.errors import SchemaError, SchemaErrors
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from pizarra.gold import metricas as tablas_metricas
from pizarra.gold import modelo
from pizarra.ingesta.adaptadores.wyscout import adaptar_partido
from pizarra.ingesta.esquemas import ESQUEMA_PARTIDO
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.pipeline import (
    TABLAS_SILVER,
    _ruta_silver,
    calcular_y_cargar_metricas,
    silver_de_eventos,
)
from pizarra.metricas import xg
from pizarra.metricas.calcular import rejilla_gold

MAX_BYTES = 20 * 1024 * 1024  # por fichero
MAX_EVENTOS = 6000
MAX_SUBIDOS = 20
MAX_NOMBRE = 80  # caracteres de un nombre de equipo, jugador o competición
ID_INICIAL = 2_000_000_000  # por debajo de 2**31 - 1, el máximo de `PartidoId`
ID_MAXIMO = 2**31 - 1
COMPETICION_POR_DEFECTO = "Partido subido"
CLAVES_EVENTO = ("id", "index", "period", "minute", "second", "type", "team")
PERIODO_TANDA = 5  # la tanda de penaltis no cuenta en el marcador

# Fila de la tabla «De cada evento» de `docs/formato-mi-partido.md` a la que pertenece cada
# campo de StatsBomb. Si falta uno, el error 422 cita esa fila para que se vea para qué sirve.
FILA_ORDEN = "Identificador, orden, parte, minuto y segundo"
FILA_DE_CAMPO_EVENTO = {
    "id": FILA_ORDEN,
    "index": FILA_ORDEN,
    "period": FILA_ORDEN,
    "minute": FILA_ORDEN,
    "second": FILA_ORDEN,
    "type": "Tipo de acción",
    "team": "Equipo y jugador",
}
# Las alineaciones no van en esa tabla, sino en la lista «Del partido»: el elemento «Alineaciones».
CAMPOS_ALINEACION = ("team_id", "team_name", "lineup")
DOCUMENTO_FORMATO = "docs/formato-mi-partido.md"

registro = logging.getLogger(__name__)


class ErrorSubida(ValueError):
    """Un partido subido que se rechaza. El mensaje, en español, dice qué falla."""


def _cargar_json(contenido, nombre):
    """El JSON de un fichero (bytes o texto), con su tamaño comprobado.

    Si ya viene cargado (una lista), se devuelve tal cual.
    """
    if isinstance(contenido, (list, dict)):
        return contenido
    if isinstance(contenido, str):
        contenido = contenido.encode("utf-8")
    if not isinstance(contenido, (bytes, bytearray)):
        raise ErrorSubida(f"El fichero de {nombre} no es un JSON.")
    if len(contenido) > MAX_BYTES:
        raise ErrorSubida(
            f"El fichero de {nombre} ocupa más de {MAX_BYTES // (1024 * 1024)} MB."
        )
    try:
        return json.loads(contenido)
    except (ValueError, RecursionError):
        raise ErrorSubida(f"El fichero de {nombre} no es un JSON válido.") from None


def _nombres_largos(dato, profundidad=0):
    """El primer texto de un nombre que pasa de `MAX_NOMBRE` caracteres, o `None`."""
    if profundidad > 20:
        raise ErrorSubida("El fichero tiene un anidamiento que no es de StatsBomb.")
    if isinstance(dato, dict):
        for clave, valor in dato.items():
            if isinstance(valor, str):
                if clave in ("name", "player_name", "team_name", "player_nickname"):
                    if len(valor) > MAX_NOMBRE:
                        return valor
            else:
                largo = _nombres_largos(valor, profundidad + 1)
                if largo is not None:
                    return largo
    elif isinstance(dato, list):
        for valor in dato:
            largo = _nombres_largos(valor, profundidad + 1)
            if largo is not None:
                return largo
    return None


def _comprobar_nombres(dato, nombre):
    largo = _nombres_largos(dato)
    if largo is not None:
        raise ErrorSubida(
            f"{nombre}: hay un nombre de más de {MAX_NOMBRE} caracteres ({largo[:20]!r}…)."
        )


def _comprobar_eventos(eventos):
    if not isinstance(eventos, list) or not eventos:
        raise ErrorSubida("Los eventos no son de StatsBomb: se esperaba una lista de eventos.")
    if len(eventos) > MAX_EVENTOS:
        raise ErrorSubida(
            f"El partido tiene {len(eventos)} eventos y el máximo es {MAX_EVENTOS}."
        )
    for numero, evento in enumerate(eventos, start=1):
        if not isinstance(evento, dict):
            raise ErrorSubida(f"El evento {numero} no es un objeto de StatsBomb.")
        faltan = [clave for clave in CLAVES_EVENTO if clave not in evento]
        if faltan:
            filas = list(dict.fromkeys(FILA_DE_CAMPO_EVENTO[clave] for clave in faltan))
            citadas = ", ".join(f"«{fila}»" for fila in filas)
            raise ErrorSubida(
                f"Los eventos no son de StatsBomb: al evento {numero} le faltan "
                f"{', '.join(faltan)}. Mira en {DOCUMENTO_FORMATO}, tabla «De cada evento», "
                f"{'las filas' if len(filas) > 1 else 'la fila'} {citadas}."
            )
        tipo, equipo = evento["type"], evento["team"]
        if not (
            isinstance(evento["id"], str)
            and isinstance(tipo, dict)
            and isinstance(tipo.get("name"), str)
            and isinstance(equipo, dict)
            and isinstance(equipo.get("id"), int)
            and isinstance(equipo.get("name"), str)
        ):
            raise ErrorSubida(f"El evento {numero} no tiene el formato de StatsBomb.")
    _comprobar_nombres(eventos, "Eventos")


def _comprobar_alineaciones(alineaciones):
    if not isinstance(alineaciones, list) or not alineaciones:
        raise ErrorSubida(
            "Las alineaciones no son de StatsBomb: se esperaba una lista de equipos."
        )
    for equipo in alineaciones:
        if isinstance(equipo, dict):
            faltan = [campo for campo in CAMPOS_ALINEACION if campo not in equipo]
            if faltan:
                raise ErrorSubida(
                    "Las alineaciones no son de StatsBomb: cada equipo necesita "
                    "`team_id`, `team_name` y `lineup`, y a uno le faltan "
                    f"{', '.join(f'`{campo}`' for campo in faltan)}. Mira en "
                    f"{DOCUMENTO_FORMATO}, sección «Del partido», el elemento «Alineaciones»."
                )
        if not (
            isinstance(equipo, dict)
            and isinstance(equipo.get("team_id"), int)
            and isinstance(equipo.get("team_name"), str)
            and isinstance(equipo.get("lineup"), list)
        ):
            raise ErrorSubida(
                "Las alineaciones no son de StatsBomb: cada equipo necesita "
                "`team_id`, `team_name` y `lineup`."
            )
    _comprobar_nombres(alineaciones, "Alineaciones")


def _texto(metadatos, clave, por_defecto=""):
    valor = metadatos.get(clave)
    if valor is None:
        return por_defecto
    if not isinstance(valor, str):
        raise ErrorSubida(f"El dato `{clave}` debe ser un texto.")
    valor = valor.strip()
    if len(valor) > MAX_NOMBRE:
        raise ErrorSubida(f"El dato `{clave}` tiene más de {MAX_NOMBRE} caracteres.")
    return valor or por_defecto


def _metadatos(metadatos):
    """Local, visitante, fecha y competición, comprobados. Los que faltan se rellenan."""
    metadatos = metadatos or {}
    fecha = metadatos.get("fecha")
    if isinstance(fecha, date):
        fecha = fecha.isoformat()
    try:
        fecha = date.fromisoformat((fecha or "").strip()) if fecha else date.today()
    except (ValueError, AttributeError):
        raise ErrorSubida("La fecha debe tener el formato AAAA-MM-DD.") from None
    return {
        "local": _texto(metadatos, "local"),
        "visitante": _texto(metadatos, "visitante"),
        "fecha": fecha.isoformat(),
        "competicion": _texto(metadatos, "competicion", COMPETICION_POR_DEFECTO),
    }


def _silver(eventos):
    """Bronze → Silver con las funciones del pipeline; los fallos, en español."""
    try:
        return silver_de_eventos(eventos)
    except (SchemaError, SchemaErrors) as error:
        detalle = str(error).splitlines()[0][:200] if str(error) else "esquema"
        raise ErrorSubida(f"Los eventos no pasan la validación de Silver: {detalle}") from None
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ErrorSubida(
            f"Los eventos no tienen la estructura de StatsBomb ({type(error).__name__}: {error})."
        ) from None


def _equipos(eventos, alineacion, alineaciones, metadatos):
    """`[(id, nombre) local, (id, nombre) visitante]`.

    StatsBomb pone primero al local en los `Starting XI`; si el formulario nombra a los
    dos equipos al revés, se respeta el formulario.
    """
    pares = alineacion[["seleccion_id", "seleccion"]].drop_duplicates()
    equipos = [(int(i), n) for i, n in zip(pares["seleccion_id"], pares["seleccion"])]
    if len(equipos) != 2:
        raise ErrorSubida(
            f"Hacen falta dos onces iniciales (`Starting XI`) y hay {len(equipos)}."
        )
    ids = {i for i, _ in equipos}
    if not set(eventos["team_id"].dropna().astype(int)) <= ids:
        raise ErrorSubida("Hay eventos de un equipo que no tiene once inicial.")
    if {e["team_id"] for e in alineaciones} != ids:
        raise ErrorSubida("Las alineaciones no son del mismo partido que los eventos.")
    nombres = [n.casefold() for _, n in equipos]
    if (metadatos["local"].casefold(), metadatos["visitante"].casefold()) == (
        nombres[1],
        nombres[0],
    ):
        equipos.reverse()
    return equipos


def _marcador(eventos, equipo_id):
    """Goles de un equipo: tiros que acaban en gol y goles en propia puerta del rival,
    sin la tanda de penaltis (como `resumen_partido`)."""
    juego = eventos[eventos["period"] < PERIODO_TANDA]
    propio = juego["team_id"] == equipo_id
    resultado = juego.get("shot_outcome", pd.Series(None, index=juego.index))
    goles = ((juego["tipo"] == "Shot") & (resultado == "Goal") & propio).sum()
    propia_puerta = ((juego["tipo"] == "Own Goal For") & propio).sum()
    return int(goles + propia_puerta)


def _partido_df(partido_id, equipos, eventos, metadatos):
    (local_id, local), (visitante_id, visitante) = equipos
    return ESQUEMA_PARTIDO.validate(
        pd.DataFrame(
            [
                {
                    "match_id": partido_id,
                    "match_date": metadatos["fecha"],
                    "competition_stage": metadatos["competicion"],
                    "home_team_id": local_id,
                    "home_team": local,
                    "away_team_id": visitante_id,
                    "away_team": visitante,
                    "home_score": _marcador(eventos, local_id),
                    "away_score": _marcador(eventos, visitante_id),
                }
            ]
        )
    )


def _siguiente_id(conexion):
    """El primer id libre desde `ID_INICIAL`; falla si ya hay `MAX_SUBIDOS` subidos."""
    tabla = modelo.partido.c
    subidos, maximo = conexion.execute(
        select(func.count(), func.max(tabla.id)).where(tabla.origen == modelo.ORIGEN_SUBIDO)
    ).one()
    if subidos >= MAX_SUBIDOS:
        raise ErrorSubida(
            f"Ya hay {MAX_SUBIDOS} partidos subidos, el máximo. Borra alguno antes de subir otro."
        )
    siguiente = ID_INICIAL if maximo is None else max(int(maximo) + 1, ID_INICIAL)
    if siguiente > ID_MAXIMO:
        raise ErrorSubida("No quedan identificadores libres para partidos subidos.")
    return siguiente


def _renombrar_eventos(partido_id, eventos, alineacion, cambios):
    """Ids de evento nuevos y deterministas (`evento.id` es único en toda Gold). Se
    renombran siempre, para que un partido subido nunca ocupe los ids de uno de la Euro
    que el DAG cargue después."""
    nuevo = {
        antiguo: str(uuid.uuid5(uuid.NAMESPACE_URL, f"pizarra/subido/{partido_id}/{antiguo}"))
        for antiguo in eventos["id"]
    }
    eventos = eventos.assign(id=eventos["id"].map(nuevo))
    if "evento_id" in alineacion:
        alineacion = alineacion.assign(evento_id=alineacion["evento_id"].map(nuevo))
    if "evento_id" in cambios:
        cambios = cambios.assign(evento_id=cambios["evento_id"].map(nuevo))
    return eventos, alineacion, cambios


def de_wyscout(eventos, partido, jugadores):
    """Los tres ficheros de Wyscout como `(eventos, alineaciones)` de StatsBomb.

    `partido` es la entrada de `matches` del partido (o una lista con esa sola entrada).
    Lanza `ErrorSubida` con un motivo en español si algo no es lo que se espera.
    """
    eventos = _cargar_json(eventos, "eventos")
    partido = _cargar_json(partido, "partido")
    jugadores = _cargar_json(jugadores, "jugadores")
    if isinstance(partido, list) and len(partido) == 1:
        partido = partido[0]
    if not isinstance(eventos, list) or not isinstance(jugadores, list):
        raise ErrorSubida("Los eventos y los jugadores de Wyscout deben ser una lista de objetos.")
    if not isinstance(partido, dict):
        raise ErrorSubida("El fichero del partido debe ser la entrada de `matches` de ese partido.")
    try:
        eventos_statsbomb, alineaciones, _ = adaptar_partido(eventos, partido, jugadores)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ErrorSubida(
            f"Los ficheros no parecen de Wyscout (v2): {error}. Mira docs/formato-mi-partido.md."
        ) from None
    return eventos_statsbomb, alineaciones


def _detectar_formato(eventos):
    """`statsbomb` o `wyscout` según la forma del primer evento; `None` si no es de ninguno."""
    if not isinstance(eventos, list) or not eventos or not isinstance(eventos[0], dict):
        return None
    primero = eventos[0]
    if "eventName" in primero and "matchPeriod" in primero:
        return "wyscout"
    if isinstance(primero.get("type"), dict) and "period" in primero:
        return "statsbomb"
    return None


def _valor(evento, *ruta):
    """El valor en `ruta` («duel», «type», «name»), o `None` si falta o no es un dict:
    un fichero mal formado no debe romper la comprobación."""
    dato = evento
    for clave in ruta:
        if not isinstance(dato, dict) or dato.get(clave) is None:
            return None
        dato = dato[clave]
    return dato


def _tiene(evento, *ruta):
    return _valor(evento, *ruta) is not None


def _metricas_calculables(eventos):
    """`[{metrica, calculable, motivo}]` según los requisitos de `docs/formato-mi-partido.md`."""
    def nombre(evento):
        return _valor(evento, "type", "name")

    pases = [e for e in eventos if nombre(e) == "Pass"]
    pases_pos = [e for e in pases if _tiene(e, "location")]
    pases_ok = [e for e in pases_pos if not _tiene(e, "pass", "outcome")]
    conducciones = [e for e in eventos if nombre(e) == "Carry"]
    con_fin = [e for e in pases_pos if _tiene(e, "pass", "end_location")] + [
        e for e in conducciones if _tiene(e, "location") and _tiene(e, "carry", "end_location")
    ]
    defensivas = [
        e
        for e in eventos
        if _tiene(e, "location")
        and (
            nombre(e) in ("Interception", "Foul Committed", "Ball Recovery")
            or (nombre(e) == "Duel" and _valor(e, "duel", "type", "name") == "Tackle")
        )
    ]
    recuperaciones = [e for e in eventos if nombre(e) == "Ball Recovery" and _tiene(e, "location")]
    receptores = [e for e in pases if _tiene(e, "pass", "recipient")]
    tiros = [e for e in eventos if nombre(e) == "Shot"]
    tiros_xg = [e for e in tiros if _tiene(e, "shot", "statsbomb_xg")]

    def fila(metrica, calculable, motivo):
        return {"metrica": metrica, "calculable": calculable, "motivo": None if calculable else motivo}

    # Sin el xG del origen (Wyscout), los tiros llevan el xG propio si el modelo está entrenado.
    xg_propio = bool(tiros) and not tiros_xg and hay_modelo_xg()
    return [
        fila("PPDA", bool(pases_pos and defensivas), "sin pases o sin acciones defensivas con posición"),
        fila("Field tilt", bool(pases_ok), "sin pases completados con posición"),
        fila("xT", bool(con_fin), "sin pases ni conducciones con posición final"),
        fila("xG propio", True, None)
        if xg_propio
        else fila("xG", bool(tiros_xg), "sin xG" if tiros else "sin tiros"),
        fila("Red de pases", bool(receptores), "sin receptor del pase"),
        fila("Altura de recuperación", bool(recuperaciones), "sin recuperaciones con posición"),
    ]


def hay_modelo_xg():
    """Si está entrenado el modelo de xG propio (ADR 0017)."""
    return Path(xg.RUTA_MODELO).exists()


def comprobar_subido(eventos, alineaciones=None, partido=None, jugadores=None):
    """Lee los ficheros de un partido SIN guardar nada y dice qué se podrá analizar.

    Detecta el formato por los eventos (StatsBomb o Wyscout), lo pasa por el mismo
    adaptador y validador que la subida y devuelve `{formato, equipos, eventos, metricas}`.
    No toca Gold ni el disco. Lanza `ErrorSubida` si algo no vale.
    """
    eventos = _cargar_json(eventos, "eventos")
    formato = _detectar_formato(eventos)
    if formato is None:
        raise ErrorSubida(
            "El fichero no es de ningún formato conocido: se esperaban los eventos de StatsBomb "
            f"o de Wyscout (v2). Mira {DOCUMENTO_FORMATO}."
        )
    if formato == "wyscout":
        faltan = [n for n, f in (("partido", partido), ("jugadores", jugadores)) if f is None]
        if faltan:
            raise ErrorSubida(f"Es un fichero de Wyscout y falta el fichero de {', '.join(faltan)}.")
        eventos, alineaciones = de_wyscout(eventos, partido, jugadores)
    elif alineaciones is None:
        raise ErrorSubida("Es un fichero de StatsBomb y falta el fichero de alineaciones.")
    else:
        alineaciones = _cargar_json(alineaciones, "alineaciones")
    _comprobar_eventos(eventos)
    _comprobar_alineaciones(alineaciones)
    silver, alineacion, _ = _silver(eventos)
    equipos = [
        nombre for nombre in dict.fromkeys(alineacion["seleccion"]) if isinstance(nombre, str)
    ]
    if len(equipos) != 2:
        raise ErrorSubida(f"Hacen falta dos onces iniciales (`Starting XI`) y hay {len(equipos)}.")
    return {
        "formato": formato,
        "equipos": equipos,
        "eventos": len(eventos),
        "metricas": _metricas_calculables(eventos),
    }


def ingerir_subido(engine, eventos_json, alineaciones_json, metadatos, base=None):
    """Valida un partido de StatsBomb subido y lo guarda en Gold; devuelve su `partido_id`.

    `eventos_json` y `alineaciones_json` son el contenido de los ficheros (bytes o
    texto, hasta `MAX_BYTES` cada uno) o ya la lista cargada. `metadatos` lleva `local`,
    `visitante`, `fecha` (AAAA-MM-DD) y `competicion`: lo que falta se rellena (fecha de
    hoy, competición «Partido subido», equipos de los eventos). Los equipos y jugadores
    se nombran como en los eventos; el formulario solo decide quién es local.

    Si se pasa `base`, el Silver de los eventos se guarda en `<base>/silver/…` como el de
    la Euro, que es de donde lee la API para el replay.

    Lanza `ErrorSubida` (con el motivo en español) si no cumple los límites o la
    estructura; en ese caso no queda nada en Gold.
    """
    eventos_json = _cargar_json(eventos_json, "eventos")
    alineaciones_json = _cargar_json(alineaciones_json, "alineaciones")
    _comprobar_eventos(eventos_json)
    _comprobar_alineaciones(alineaciones_json)
    metadatos = _metadatos(metadatos)

    eventos, alineacion, cambios = _silver(eventos_json)
    equipos = _equipos(eventos, alineacion, alineaciones_json, metadatos)
    rejilla = rejilla_gold(engine)  # fuera de la transacción

    try:
        with modelo.preparar_engine(engine).begin() as conexion:
            partido_id = _siguiente_id(conexion)
            # Siempre: si se sube un partido de la Euro antes de que el DAG lo cargue, sus
            # ids originales romperían luego la carga de la Euro (`evento.id` es único).
            eventos, alineacion, cambios = _renombrar_eventos(
                partido_id, eventos, alineacion, cambios
            )
            partido = _partido_df(partido_id, equipos, eventos, metadatos)
            cargar_partido(
                conexion, partido, eventos, alineacion, cambios, origen=modelo.ORIGEN_SUBIDO
            )
            calcular_y_cargar_metricas(
                conexion, partido_id, eventos, alineacion, cambios, rejilla
            )
    except ErrorSubida:
        raise
    except SQLAlchemyError:
        registro.exception("No se ha podido guardar el partido subido")
        raise ErrorSubida(
            "No se ha podido guardar el partido en Gold. No ha quedado nada a medias: "
            "vuelve a intentarlo."
        ) from None
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError) as error:
        raise ErrorSubida(
            f"No se han podido calcular las métricas del partido ({type(error).__name__}: {error})."
        ) from None

    if base is not None:
        try:
            for tipo, tabla in zip(TABLAS_SILVER, (partido, eventos, alineacion, cambios)):
                ruta = _ruta_silver(base, tipo, partido_id)
                ruta.parent.mkdir(parents=True, exist_ok=True)
                tabla.to_pickle(ruta)
        except OSError:
            registro.exception("No se ha podido guardar el Silver del partido subido")
            borrar_subido(engine, partido_id, base)
            raise ErrorSubida("No se ha podido guardar el partido en el disco.") from None
    return partido_id


def borrar_subido(engine, partido_id, base=None):
    """Borra un partido subido, con sus eventos y métricas. Solo los de `origen = 'subido'`.

    Los de la Euro no se pueden borrar. Los equipos y jugadores se quedan: pueden ser
    de otros partidos. Con `base`, borra también el Silver que dejó la subida.
    """
    try:
        _borrar_de_gold(engine, partido_id)
    except SQLAlchemyError as error:
        registro.exception("No se pudo borrar el partido subido %s", partido_id)
        raise ErrorSubida(
            "No se ha podido borrar el partido: la base de datos no acepta escrituras "
            "(revisa PIZARRA_DB_URL_ESCRITURA)."
        ) from error
    if base is not None:
        for tipo in TABLAS_SILVER:
            _ruta_silver(base, tipo, partido_id).unlink(missing_ok=True)


def _borrar_de_gold(engine, partido_id):
    partido = modelo.partido.c
    with modelo.preparar_engine(engine).begin() as conexion:
        origen = conexion.execute(
            select(partido.origen).where(partido.id == partido_id)
        ).scalar()
        if origen is None:
            raise ErrorSubida(f"No existe el partido {partido_id}.")
        if origen != modelo.ORIGEN_SUBIDO:
            raise ErrorSubida("Solo se pueden borrar los partidos que has subido.")
        # Primero lo que apunta a otras filas: cambio_tactico antes que evento.
        for tabla in (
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
            modelo.foto_360,
            modelo.area_visible_360,
            modelo.cambio_tactico,
            modelo.alineacion,
            modelo.evento,
        ):
            conexion.execute(delete(tabla).where(tabla.c.partido_id == partido_id))
        conexion.execute(delete(modelo.partido).where(partido.id == partido_id))
