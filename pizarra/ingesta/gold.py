"""Carga en Gold de un partido a partir de los DataFrames de Silver.

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.

`partido_df` tiene una sola fila, con las columnas `match_id`, `match_date`,
`competition_stage` (nombre), `home_team_id`, `home_team`, `away_team_id`,
`away_team`, `home_score` y `away_score`. Los otros tres DataFrames son los que
devuelve `pizarra.ingesta.silver`.
"""

import logging
from contextlib import contextmanager

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.dialects import postgresql, sqlite

from pizarra.gold import modelo
from pizarra.metricas import xg

# En cada mapa: columna de Gold -> columna de entrada.
PARTIDO = {
    "id": "match_id",
    "fecha": "match_date",
    "fase": "competition_stage",
    "local_id": "home_team_id",
    "visitante_id": "away_team_id",
    "goles_local": "home_score",
    "goles_visitante": "away_score",
}
EVENTO = {
    "id": "id",
    "indice": "index",
    "periodo": "period",
    "minuto": "minute",
    "segundo": "second",
    "tipo": "tipo",
    "subtipo": "subtipo",
    "seleccion_id": "team_id",
    "jugador_id": "player_id",
    "receptor_id": "receptor_id",
    "x": "x",
    "y": "y",
    "fin_x": "fin_x",
    "fin_y": "fin_y",
    "fin_z": "fin_z",
    "xg": "shot_statsbomb_xg",
    "xg_propio": "xg_propio",
    "resultado": "resultado",
}
ALINEACION = {
    columna: columna
    for columna in ("jugador_id", "seleccion_id", "formacion", "posicion", "dorsal")
}
FOTO_360 = {
    columna: columna
    for columna in ("evento_id", "orden", "companero", "actor", "portero", "x", "y")
}
AREA_360 = {"evento_id": "evento_id", "poligono": "poligono"}
CAMBIO_TACTICO = {
    **ALINEACION,
    "evento_id": "evento_id",
    "periodo": "period",
    "minuto": "minute",
    "segundo": "second",
}

# StatsBomb guarda el detalle de cada tipo bajo una clave (`pass`, `duel`…) que casi
# siempre es el tipo en minúsculas. Excepciones:
CLAVES_DETALLE = {"Goal Keeper": "goalkeeper", "50/50": "50_50"}


def _filas(datos, mapa, **fijos):
    """Filas listas para insertar: tipos de Python y `None` en los huecos."""
    tabla = datos.reindex(columns=list(mapa.values()))
    tabla.columns = list(mapa)
    tabla = tabla.astype(object).where(tabla.notna(), None)
    return [{**fila, **fijos} for fila in tabla.to_dict("records")]


def _detalle(eventos, campo):
    """Reúne en una serie la columna `<clave del tipo>_<campo>` de cada evento."""
    valores = pd.Series(None, index=eventos.index, dtype=object)
    for tipo, grupo in eventos.groupby("tipo"):
        clave = CLAVES_DETALLE.get(tipo, tipo.lower().replace(" ", "_"))
        columna = f"{clave}_{campo}"
        if columna in grupo:
            valores.loc[grupo.index] = grupo[columna]
    return valores


def resultado_eventos(eventos):
    """`resultado` de cada evento Silver, como se guarda en Gold.

    Es el *outcome*; en `Foul Committed` y `Bad Behaviour`, que no lo tienen, es la
    tarjeta (`Yellow Card`, `Second Yellow` o `Red Card`).
    """
    # Solo esos dos tipos tienen columna `<clave>_card`.
    return _detalle(eventos, "outcome").fillna(_detalle(eventos, "card"))


def _jugadores(eventos, alineacion, cambio_tactico):
    """Todos los jugadores que aparecen en el partido, una fila por id."""
    origenes = [
        (eventos, "player_id", "player", "team_id"),
        (eventos, "pass_recipient_id", "pass_recipient", "team_id"),
        (eventos, "substitution_replacement_id", "substitution_replacement", "team_id"),
        (alineacion, "jugador_id", "jugador", "seleccion_id"),
        (cambio_tactico, "jugador_id", "jugador", "seleccion_id"),
    ]
    mapas = [
        (datos, {"id": id_, "nombre": nombre, "seleccion_id": seleccion})
        for datos, id_, nombre, seleccion in origenes
    ]
    jugadores = {
        fila["id"]: fila
        for datos, mapa in mapas
        for fila in _filas(datos, mapa)
        if fila["id"] is not None
    }
    return [jugadores[id_] for id_ in sorted(jugadores)]


CARGAR = object()  # `modelo_xg`: leer el modelo del disco
registro = logging.getLogger(__name__)


def xg_propio_de(eventos, modelo_xg=CARGAR):
    """`xg_propio` de los eventos Silver (serie en su índice, `NaN` si no hay modelo)."""
    if modelo_xg is CARGAR:
        try:
            modelo_xg = xg.cargar_modelo()
        except Exception:  # un modelo ilegible no debe impedir cargar el partido
            registro.exception("No se ha podido cargar el modelo de xG propio")
            modelo_xg = None
    return xg.xg_propio_eventos(eventos, modelo_xg)


def _insertar(conexion, tabla, filas):
    if filas:
        conexion.execute(tabla.insert(), filas)


LOTE_360 = 5000  # filas por sentencia: un partido tiene unas 50.000 filas de foto


def _insertar_por_lotes(conexion, tabla, filas):
    """Como `_insertar`, en tandas, dentro de la misma transacción."""
    for inicio in range(0, len(filas), LOTE_360):
        conexion.execute(tabla.insert(), filas[inicio : inicio + LOTE_360])


def _insertar_las_que_falten(conexion, tabla, filas):
    """Para `seleccion` y `jugador`, que se comparten entre partidos.

    `ON CONFLICT DO NOTHING` permite cargar varios partidos a la vez; las filas van
    ordenadas por id para que dos cargas simultáneas no se bloqueen entre sí.
    """
    dialecto = postgresql if conexion.dialect.name == "postgresql" else sqlite
    if filas:
        conexion.execute(dialecto.insert(tabla).on_conflict_do_nothing(), filas)


@contextmanager
def transaccion(engine):
    """Una transacción sobre `engine` (`Engine` o URL) o, si ya es una `Connection`
    de `modelo.preparar_engine(...)` con la transacción abierta, esa misma: así varios
    pasos pueden compartirla y confirmarse o deshacerse juntos."""
    if isinstance(engine, Connection):
        yield engine
        return
    propio = isinstance(engine, str)
    if propio:
        engine = create_engine(engine)
    try:
        with modelo.preparar_engine(engine).begin() as conexion:
            yield conexion
    finally:
        if propio:
            engine.dispose()


def cargar_partido(
    engine,
    partido_df,
    eventos_df,
    alineacion_df,
    cambio_tactico_df,
    origen=modelo.ORIGEN_EURO,
    fotos_360_df=None,
    areas_360_df=None,
    modelo_xg=CARGAR,
):
    """Sustituye en Gold las filas de un partido, todo en una transacción.

    `engine` es un `Engine`, la URL de conexión o una `Connection` con la transacción
    ya abierta (ver `transaccion`). Las tablas deben existir (`crear_tablas`). Si algo
    falla, el partido queda como estaba. `origen` es `euro2024` o `subido`.

    `fotos_360_df` y `areas_360_df` son los de `fotos_360_silver` y `areas_360_silver`;
    sin ellos (partido sin fichero 360) se carga igual, sin filas 360.

    `evento.xg_propio` se calcula con el modelo de xG propio (ADR 0017). `modelo_xg`
    es el modelo ya cargado; por defecto se lee de `modelos/xg.joblib`. Si no existe
    (o no se puede leer), `xg_propio` queda nulo y la carga no falla.
    """
    if len(partido_df) != 1:
        raise ValueError(f"partido_df debe tener una fila y tiene {len(partido_df)}")

    [partido] = _filas(partido_df, PARTIDO)
    partido["fecha"] = pd.to_datetime(partido["fecha"]).date()
    partido["origen"] = origen
    partido_id = partido["id"]

    [local] = _filas(partido_df, {"id": "home_team_id", "nombre": "home_team"})
    [visitante] = _filas(partido_df, {"id": "away_team_id", "nombre": "away_team"})
    selecciones = sorted([local, visitante], key=lambda fila: fila["id"])

    # El destinatario de un pase o, en una sustitución, quien entra. Un partido
    # puede no tener alguna de las dos columnas.
    vacia = pd.Series(pd.NA, index=eventos_df.index, dtype="Int64")
    receptor = eventos_df.get("pass_recipient_id", vacia).fillna(
        eventos_df.get("substitution_replacement_id", vacia)
    )
    eventos = eventos_df.assign(
        receptor_id=receptor,
        subtipo=_detalle(eventos_df, "type"),
        resultado=resultado_eventos(eventos_df),
        xg_propio=xg_propio_de(eventos_df, modelo_xg),
    )
    # La táctica de Silver no trae el segundo: se toma de su evento.
    cambios = cambio_tactico_df.merge(
        eventos_df[["id", "second"]],
        how="left",
        left_on="evento_id",
        right_on="id",
        validate="many_to_one",
    )

    with transaccion(engine) as conexion:
        # Primero lo que apunta a otras filas: cambio_tactico antes que evento.
        for tabla in (
            modelo.foto_360,
            modelo.area_visible_360,
            modelo.cambio_tactico,
            modelo.alineacion,
            modelo.evento,
        ):
            conexion.execute(tabla.delete().where(tabla.c.partido_id == partido_id))
        conexion.execute(
            modelo.partido.delete().where(modelo.partido.c.id == partido_id)
        )

        _insertar_las_que_falten(conexion, modelo.seleccion, selecciones)
        _insertar_las_que_falten(
            conexion,
            modelo.jugador,
            _jugadores(eventos_df, alineacion_df, cambio_tactico_df),
        )
        _insertar(conexion, modelo.partido, [partido])
        _insertar(
            conexion, modelo.evento, _filas(eventos, EVENTO, partido_id=partido_id)
        )
        _insertar(
            conexion,
            modelo.alineacion,
            _filas(alineacion_df, ALINEACION, partido_id=partido_id),
        )
        _insertar(
            conexion,
            modelo.cambio_tactico,
            _filas(cambios, CAMBIO_TACTICO, partido_id=partido_id),
        )
        if fotos_360_df is not None:
            _insertar_por_lotes(
                conexion,
                modelo.foto_360,
                _filas(fotos_360_df, FOTO_360, partido_id=partido_id),
            )
        if areas_360_df is not None:
            _insertar_por_lotes(
                conexion,
                modelo.area_visible_360,
                _filas(areas_360_df, AREA_360, partido_id=partido_id),
            )
