"""Consultas de solo lectura sobre Gold: la única puerta para leerla.

Las usan el servidor MCP y los agentes. Cada método devuelve
``{"datos": ..., "fuente": {"tabla": ..., "filtros": {...}}}`` para que el Crítico
pueda comprobar cada cifra. Solo hay `SELECT`, y todos los valores van como
parámetros de SQLAlchemy.

Las selecciones se piden por id o por su nombre en Gold (`Spain`). Si no existe la
selección o el `partido_id`, se lanza `ValueError`; si no hay filas, `datos` queda
vacío. Lo que significa cada columna está en `pizarra.herramientas`.

Compatible con SQLAlchemy 1.4 (la imagen de Airflow 2.10) y 2.x.
"""

import unicodedata

import pandas as pd
from sqlalchemy import and_, case, create_engine, func, or_, select

from pizarra import rag
from pizarra.gold import metricas, modelo
from pizarra.metricas import seguimiento as metricas_seguimiento
from pizarra.metricas import tactica
from pizarra.metricas.calcular import fotos_gold, rejilla_gold
from pizarra.metricas.dominio import TRAMOS, X_ULTIMO_TERCIO, dominio_por_tramos
from pizarra.metricas.lectura import lectura_partido, lectura_tramos, lectura_xt
from pizarra.metricas.xt import COLUMNAS, FILAS, xt_por_zonas
from pizarra.torneos import TORNEOS

# El mismo formato ("4-2-3-1") que la formación inicial de las métricas.
from pizarra.metricas.formaciones import _presentar as presentar_formacion

MAX_JUGADORES = 25
MAX_OCASIONES = 5
TOP_XT = 5  # jugadores por selección en el ranking de xT del partido
SEGUNDOS_ASISTENCIA = 15  # entre el último pase al goleador y el tiro
ESTADISTICAS_JUGADOR = (
    "pases",
    "pases_completados",
    "pases_ultimo_tercio",
    "tiros",
    "tiros_a_puerta",
    "goles",
    "xg",
    "regates_completados",
    "recuperaciones",
    "intercepciones",
    "presiones",
    "faltas_cometidas",
    "faltas_recibidas",
)
# Acciones de un jugador que se pintan en su mapa (tipo de StatsBomb -> tipo de la API).
ACCIONES_JUGADOR = {
    "Pass": "pase",
    "Shot": "tiro",
    "Dribble": "regate",
    "Ball Recovery": "recuperacion",
    "Interception": "intercepcion",
    "Pressure": "presion",
    "Foul Committed": "falta",
}
ORDEN_TRAMOS = [etiqueta for parte in TRAMOS.values() for etiqueta, _ in parte]
TANDA_DE_PENALTIS = 5  # `periodo` que no forma parte del juego
MAX_MINUTOS_FOTOS = 10  # de diferencia entre `desde` y `hasta` en `fotos_360`
SIN_DATOS_360 = "Sin datos 360 en este partido: no hay cifras, no es un cero."
SIN_SEGUIMIENTO = "Este partido no tiene seguimiento de los jugadores (ADR 0020)."
MAX_SEGUNDOS_SEGUIMIENTO = 300


def _respuesta(datos, *tablas, **filtros):
    """`filtros` sin valor (`None`) no se han aplicado y no se anotan."""
    return {
        "datos": datos,
        "fuente": {
            "tabla": ", ".join(tabla.fullname for tabla in tablas),
            "filtros": {k: v for k, v in filtros.items() if v is not None},
        },
    }


def _xg_efectivo(evento):
    """xG de un tiro: el de StatsBomb y, si no hay, el propio (ADR 0017)."""
    return func.coalesce(evento.xg, evento.xg_propio)


def _portero_en(sucesion, indice):
    """El portero de una `sucesion` de `(desde_indice, jugador_id)` en el evento `indice`."""
    actual = None
    for desde, jugador_id in sucesion:
        if desde < indice:
            actual = jugador_id
    return actual


def _fuente_xg(tiros_propios, tiros_con_xg):
    """`"propio"` si algún tiro usa el xG propio, `"statsbomb"` si no y hay xG, y `None`
    si no hay xG de ningún tipo."""
    if tiros_propios:
        return "propio"
    return "statsbomb" if tiros_con_xg else None


def _fuente_tiro(tiro):
    """`fuente_xg` de un tiro con `xg` (efectivo) y `xg_statsbomb`; `None` sin xG."""
    if tiro["xg"] is None:
        return None
    return "statsbomb" if tiro["xg_statsbomb"] is not None else "propio"


def _simplificar(texto):
    """Sin tildes ni mayúsculas, para comparar nombres."""
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold()


def _consulta_partidos():
    partido = modelo.partido.c
    local = modelo.seleccion.alias("local")
    visitante = modelo.seleccion.alias("visitante")
    return (
        select(
            *modelo.partido.c,
            local.c.nombre.label("local"),
            visitante.c.nombre.label("visitante"),
        )
        .select_from(
            modelo.partido.join(local, partido.local_id == local.c.id).join(
                visitante, partido.visitante_id == visitante.c.id
            )
        )
        .order_by(partido.fecha, partido.id)
    )


def _periodo_directo(estado, minuto):
    """Parte (1-5) de un directo según el estado de API-Football y el minuto."""
    if estado in ("1H", "HT"):
        return 1
    if estado in ("2H", "FT"):
        return 2
    if estado in ("ET", "BT", "AET"):
        return 3 if minuto <= 105 else 4
    if estado in ("P", "PEN"):
        return 5
    return 1 if minuto <= 45 else 2


def _con_seleccion(tabla):
    """Filas de una tabla de métricas con el nombre de su selección."""
    return select(*tabla.c, modelo.seleccion.c.nombre.label("seleccion")).join_from(
        tabla, modelo.seleccion, tabla.c.seleccion_id == modelo.seleccion.c.id
    )


_RASGOS_ESTILO = ("ppda", "altura_recuperacion", "field_tilt", "pases")


class Consultas:
    def __init__(self, engine, embebedor=None):
        """`engine` es un `Engine` o la URL de conexión.

        `embebedor` calcula los embeddings de `buscar_en_informes` (ver `pizarra.rag`);
        si no se pasa, se crea el de Ollama la primera vez que hace falta.
        """
        if isinstance(engine, str):
            engine = create_engine(engine)
        self._engine = modelo.preparar_engine(engine)
        self._embebedor = embebedor

    @property
    def engine(self):
        """El `Engine` de Gold, para consultas que no pasan por estos métodos."""
        return self._engine

    def _filas(self, consulta):
        with self._engine.connect() as conexion:
            return [dict(fila) for fila in conexion.execute(consulta).mappings()]

    def _comprobar_partido(self, partido_id):
        """Un id inventado debe dar un error, no unos datos vacíos."""
        tabla = modelo.partido.c
        if not self._filas(select(tabla.id).where(tabla.id == partido_id)):
            raise ValueError(f"No existe el partido {partido_id}")

    def _seleccion_id(self, seleccion):
        """Id de la selección pedida por id o nombre; `None` si no se pide ninguna."""
        if seleccion is None:
            return None
        tabla = modelo.seleccion.c
        texto = str(seleccion).strip()
        if texto.isdecimal():
            condicion = tabla.id == int(texto)
        else:
            condicion = func.lower(tabla.nombre) == texto.lower()
        filas = self._filas(select(tabla.id).where(condicion))
        if not filas:
            raise ValueError(f"No existe la selección {seleccion!r}")
        return filas[0]["id"]

    def buscar_en_informes(self, pregunta, seleccion=None, partido_id=None, limite=5):
        """Fragmentos de las fichas e informes de la Euro más parecidos a `pregunta`.

        Busca por significado (RAG, ver `pizarra.rag`) en todos los partidos, o solo en
        los de `seleccion` (en inglés o en español) o en `partido_id`. Cada fragmento
        trae su partido (`partido_id`, `fecha`, `fase`), `seccion`, `texto` y las cifras
        que respaldan su texto.
        """
        limite = max(1, min(int(limite), rag.MAX_FRAGMENTOS))
        partidos = {p["id"]: p for p in self.listar_partidos()["datos"]}
        ids = None
        if partido_id is not None:
            self._comprobar_partido(partido_id)
            ids = [partido_id]
        elif seleccion is not None:
            nombre = self._nombre_seleccion(seleccion)
            ids = [i for i, p in partidos.items() if nombre in (p["local"], p["visitante"])]
        if self._embebedor is None:
            self._embebedor = rag.Embebedor()
        filas = rag.buscar(self._engine, self._embebedor, pregunta, ids, limite)
        for fila in filas:
            partido = partidos.get(fila["partido_id"], {})
            fila["fecha"], fila["fase"] = partido.get("fecha"), partido.get("fase")
        return _respuesta(
            filas,
            rag.fragmento,
            pregunta=pregunta,
            seleccion=seleccion,
            partido_id=partido_id,
            limite=limite,
        )

    def _nombre_seleccion(self, seleccion):
        """El nombre en Gold de una selección pedida en inglés, en español o por id."""
        from pizarra.agentes.critico import selecciones_nombradas

        texto = str(seleccion).strip()
        if not texto.isdecimal():
            nombradas = selecciones_nombradas(texto)
            if len(nombradas) == 1:
                texto = nombradas.pop()
        seleccion_id = self._seleccion_id(texto)
        tabla = modelo.seleccion.c
        return self._filas(select(tabla.nombre).where(tabla.id == seleccion_id))[0]["nombre"]

    def _selecciones_de_otros_origenes(self, origen):
        """Ids de las selecciones que solo aparecen en partidos de otro origen."""
        propias, ajenas = set(), set()
        tabla = modelo.partido.c
        for fila in self._filas(select(tabla.origen, tabla.local_id, tabla.visitante_id)):
            destino = propias if fila["origen"] == origen else ajenas
            destino.update((fila["local_id"], fila["visitante_id"]))
        return ajenas - propias

    def _selecciones_del_origen(self, origen):
        """Ids (ordenados) de las selecciones que han jugado algún partido de `origen`."""
        tabla = modelo.partido.c
        ids = set()
        for fila in self._filas(
            select(tabla.local_id, tabla.visitante_id).where(tabla.origen == origen)
        ):
            ids.update((fila["local_id"], fila["visitante_id"]))
        return sorted(ids)

    def listar_partidos(self, fase=None, origen=modelo.ORIGEN_EURO):
        """Partidos por fecha; `fase` como en StatsBomb (`Group Stage`, `Final`…).

        Por defecto solo los de la Euro 2024. `origen` es un torneo (`copa_america2024`,
        ADR 0016), `'subido'` para los que ha subido el usuario (ADR 0010) o `'todos'`.
        Cada partido trae su `origen`.
        """
        validos = (*(t.origen for t in TORNEOS), modelo.ORIGEN_SUBIDO, "todos")
        if origen not in validos:
            raise ValueError(f"`origen` no admite {origen!r}: {', '.join(validos)}")
        consulta = _consulta_partidos()
        if fase is not None:
            consulta = consulta.where(
                func.lower(modelo.partido.c.fase) == fase.lower()
            )
        if origen != "todos":
            consulta = consulta.where(modelo.partido.c.origen == origen)
        datos = self._filas(consulta)
        for fila in datos:
            fila["fecha"] = fila["fecha"].isoformat()
        return _respuesta(
            datos, modelo.partido, fase=fase, origen=None if origen == modelo.ORIGEN_EURO else origen
        )

    def partidos_directo(self):
        """Partidos grabados de un directo (`origen = 'directo'`, ADR 0015).

        Cada uno trae su `estado` (`1H`, `HT`, `FT`...), `minuto`, `actualizado` y el
        marcador (`goles_local`, `goles_visitante`).
        """
        directo = modelo.partido_directo.c
        consulta = _consulta_partidos().add_columns(
            directo.fixture_id, directo.estado, directo.minuto, directo.actualizado
        )
        consulta = consulta.join(
            modelo.partido_directo, modelo.partido_directo.c.partido_id == modelo.partido.c.id
        ).where(modelo.partido.c.origen == modelo.ORIGEN_DIRECTO)
        datos = self._filas(consulta)
        for fila in datos:
            fila["fecha"] = fila["fecha"].isoformat()
            fila["actualizado"] = fila["actualizado"].isoformat()
        return _respuesta(datos, modelo.partido, modelo.partido_directo)

    def estado_directo(self, partido_id):
        """`{"estado", "minuto", "actualizado"}` de un partido grabado de un directo;
        `ValueError` si no lo es. `actualizado` es la hora de la última lectura."""
        tabla = modelo.partido_directo.c
        filas = self._filas(
            select(tabla.estado, tabla.minuto, tabla.actualizado).where(
                tabla.partido_id == partido_id
            )
        )
        if not filas:
            raise ValueError(f"El partido {partido_id} no es un directo")
        return filas[0]

    def ultima_lectura_directo(self, partido_id):
        """Las estadísticas de la última lectura de un directo, o `None` si no hay.

        `{"minuto", "segundo", "periodo", "por_seleccion": {nombre: {clave: valor}}}`,
        lo que espera `Observador.procesar_estadisticas`. El periodo sale del estado
        (`partido_directo`) y del minuto; el segundo no se conoce y es 0.
        """
        tabla = modelo.estadistica_directo.c
        [ultima] = self._filas(
            select(func.max(tabla.instante).label("instante")).where(
                tabla.partido_id == partido_id
            )
        )
        if ultima["instante"] is None:
            return None
        filas = self._filas(
            select(tabla.minuto, tabla.clave, tabla.valor, modelo.seleccion.c.nombre)
            .join(modelo.seleccion, tabla.seleccion_id == modelo.seleccion.c.id)
            .where(tabla.partido_id == partido_id, tabla.instante == ultima["instante"])
        )
        por_seleccion = {}
        for fila in filas:
            # `valor` es Float en Gold: los conteos vuelven como enteros (10.0 → 10), como
            # los da la API; la posesión o el xG siguen con decimales.
            valor = fila["valor"]
            if valor is not None and float(valor).is_integer():
                valor = int(valor)
            por_seleccion.setdefault(fila["nombre"], {})[fila["clave"]] = valor
        minuto = filas[0]["minuto"] or 0
        estado = self.estado_directo(partido_id)["estado"]
        return {
            "minuto": minuto,
            "segundo": 0,
            "periodo": _periodo_directo(estado, minuto),
            "por_seleccion": por_seleccion,
        }

    def partido(self, partido_id):
        """Fecha, fase, selecciones y marcador de un partido.

        `penaltis_local` y `penaltis_visitante`: goles de la tanda de penaltis
        (`periodo` 5, tiros con resultado `Goal`), contados aparte. Son nulos si no hubo
        tanda. No suman a `goles_local` ni `goles_visitante`.
        """
        self._comprobar_partido(partido_id)
        [fila] = self._filas(
            _consulta_partidos().where(modelo.partido.c.id == partido_id)
        )
        fila["fecha"] = fila["fecha"].isoformat()
        evento = modelo.evento.c
        lanzamientos = self._filas(
            select(evento.seleccion_id, evento.resultado).where(
                evento.partido_id == partido_id,
                evento.periodo == TANDA_DE_PENALTIS,
                evento.tipo == "Shot",
            )
        )
        goles = [f["seleccion_id"] for f in lanzamientos if f["resultado"] == "Goal"]
        fila["penaltis_local"] = (
            goles.count(fila["local_id"]) if lanzamientos else None
        )
        fila["penaltis_visitante"] = (
            goles.count(fila["visitante_id"]) if lanzamientos else None
        )
        return _respuesta(fila, modelo.partido, modelo.evento, id=partido_id)

    def _metricas(self, tabla, partido_id, seleccion):
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        consulta = _con_seleccion(tabla).where(tabla.c.partido_id == partido_id)
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        datos = self._filas(consulta.order_by(tabla.c.seleccion_id))
        return _respuesta(
            datos, tabla, partido_id=partido_id, seleccion_id=seleccion_id
        )

    def metricas_partido(self, partido_id, seleccion=None):
        """PPDA, altura de recuperación y formación inicial de cada selección.

        `lectura` dice qué selección presionó más y cuál recuperó más arriba
        (`lectura_partido`); solo cuando vienen las dos.
        """
        respuesta = self._metricas(metricas.metrica_partido, partido_id, seleccion)
        respuesta["lectura"] = lectura_partido(respuesta["datos"])
        return respuesta

    def metricas_tramos(self, partido_id, seleccion=None):
        """Pases completados, tiros, xG y field tilt por tramo, en orden de juego.

        `lectura` dice, por selección, en qué tramo dominó más y menos y si su dominio
        sube o baja de un tramo al siguiente (`lectura_tramos`).
        """
        respuesta = self._metricas(metricas.metrica_tramo, partido_id, seleccion)
        respuesta["datos"].sort(key=lambda fila: ORDEN_TRAMOS.index(fila["tramo"]))
        respuesta["lectura"] = lectura_tramos(respuesta["datos"])
        return respuesta

    def resumen_partido(self, partido_id, seleccion=None, periodo=None):
        """Totales por selección, agregados en SQL.

        Los goles incluyen los `Own Goal For`; un tiro a puerta es gol o parada.
        Una parte que no se ha jugado deja `datos` vacío, no a cero.

        - `acierto_pase`: % de `pases_completados` sobre `pases` (nulo sin pases).
        - `xg`: suma del xG de sus tiros; nulo si tiene tiros y ninguno trae xG (un partido
          de Wyscout no lo trae: no es un 0, es que no hay dato). Es el xG de StatsBomb
          y, en un tiro que no lo tiene, el `xg_propio` del modelo de TacticFox.
        - `fuente_xg`: `"propio"` si algún tiro usa el xG propio, `"statsbomb"` si no,
          nulo si no hay xG de ningún tipo.
        - `pases_ultimo_tercio`: pases completados que salen desde `x` >= 80, como en
          `dominio_por_tramos`.
        - `field_tilt`: % de `pases_ultimo_tercio` de la selección sobre el de ambas, en
          lo consultado (de 0 a 100). Solo cuando vienen las dos selecciones: con una
          sola no hay con quién comparar y queda nulo.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        evento = modelo.evento.c

        def filtro(columnas):
            parte = (
                columnas.periodo < TANDA_DE_PENALTIS
                if periodo is None
                else columnas.periodo == periodo
            )
            return and_(columnas.partido_id == partido_id, parte)

        def contar(*condiciones):
            return func.sum(case((and_(*condiciones), 1), else_=0))

        tiro = evento.tipo == "Shot"
        pase = evento.tipo == "Pass"
        totales = {
            "goles": contar(
                or_(
                    and_(tiro, evento.resultado == "Goal"),
                    evento.tipo == "Own Goal For",
                )
            ),
            "tiros": contar(tiro),
            "tiros_a_puerta": contar(
                tiro,
                func.lower(evento.resultado).in_(["goal", "saved", "saved to post"]),
            ),
            "xg": func.sum(case((tiro, _xg_efectivo(evento)), else_=0.0)),
            "tiros_con_xg": contar(tiro, _xg_efectivo(evento).is_not(None)),
            "tiros_xg_propio": contar(tiro, evento.xg.is_(None), evento.xg_propio.is_not(None)),
            "pases": contar(pase),
            "pases_completados": contar(pase, evento.resultado.is_(None)),
            "pases_ultimo_tercio": contar(
                pase, evento.resultado.is_(None), evento.x >= X_ULTIMO_TERCIO
            ),
            "corners": contar(pase, evento.subtipo == "Corner"),
            "faltas_cometidas": contar(evento.tipo == "Foul Committed"),
            # Solo faltas y conductas llevan una tarjeta en `resultado`.
            "tarjetas_amarillas": contar(
                evento.resultado.in_(["Yellow Card", "Second Yellow"])
            ),
            "tarjetas_rojas": contar(
                evento.resultado.in_(["Red Card", "Second Yellow"])
            ),
            "fueras_de_juego": contar(
                or_(
                    evento.tipo == "Offside",
                    and_(pase, evento.resultado == "Pass Offside"),
                )
            ),
            "sustituciones": contar(evento.tipo == "Substitution"),
        }
        consulta = (
            select(
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                *(total.label(nombre) for nombre, total in totales.items()),
            )
            .join_from(
                modelo.evento,
                modelo.seleccion,
                evento.seleccion_id == modelo.seleccion.c.id,
            )
            .where(filtro(evento))
            .group_by(evento.seleccion_id, modelo.seleccion.c.nombre)
            .order_by(evento.seleccion_id)
        )
        if seleccion_id is not None:
            consulta = consulta.where(evento.seleccion_id == seleccion_id)
        datos = self._filas(consulta)

        # Un cambio de sistema es un `Tactical Shift` que cambia el dibujo (ADR 0003, como
        # la alerta `cambio_sistema`): en la final, 1 de 3. `cambios_tacticos` los cuenta
        # todos, también los que solo cambian posiciones.
        tacticos, por_seleccion = {}, {}
        for fila in self.cambios_tacticos(partido_id)["datos"]:
            if periodo is None or fila["periodo"] == periodo:
                id_ = fila["seleccion_id"]
                tacticos[id_] = tacticos.get(id_, 0) + 1
                por_seleccion[id_] = por_seleccion.get(id_, 0) + int(fila["cambia_dibujo"])
        for fila in datos:
            con_xg = fila.pop("tiros_con_xg")
            fila["xg"] = round(float(fila["xg"]), 2) if con_xg or not fila["tiros"] else None
            fila["fuente_xg"] = _fuente_xg(fila.pop("tiros_xg_propio"), con_xg)
            fila["cambios_de_sistema"] = por_seleccion.get(fila["seleccion_id"], 0)
            fila["cambios_de_sistema_partido"] = sum(por_seleccion.values())
            fila["cambios_tacticos"] = tacticos.get(fila["seleccion_id"], 0)
            fila["acierto_pase"] = (
                round(100 * fila["pases_completados"] / fila["pases"], 1)
                if fila["pases"]
                else None
            )
        ultimo_tercio = sum(fila["pases_ultimo_tercio"] for fila in datos)
        for fila in datos:
            fila["field_tilt"] = (
                round(100 * fila["pases_ultimo_tercio"] / ultimo_tercio, 1)
                if seleccion_id is None and len(datos) == 2 and ultimo_tercio
                else None
            )
        return _respuesta(
            datos,
            modelo.evento,
            modelo.cambio_tactico,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            periodo=periodo,
        )

    def goles_y_ocasiones(self, partido_id, seleccion=None, limite=MAX_OCASIONES):
        """Goles del partido con su contexto, y los tiros más claros por xG.

        `goles`, en orden de juego: quién marcó (en un gol en propia puerta, el jugador
        del rival que la mete), con qué xG, el pase previo (`asistente`: el último pase
        completado de su selección hacia el goleador en los `SEGUNDOS_ASISTENCIA`
        anteriores), el `marcador` tras el gol (local-visitante) y si fue el
        `gol_de_la_victoria` (el que dio al ganador la ventaja que ya no perdió).
        `ocasiones`: los tiros de más xG, goles incluidos. Sin la tanda de penaltis.
        """
        partido = self.partido(partido_id)["datos"]
        seleccion_id = self._seleccion_id(seleccion)
        limite = max(int(limite), 0)
        evento = modelo.evento.c
        jugador = modelo.jugador
        tiros = self._filas(
            select(
                evento.indice,
                evento.periodo,
                evento.minuto,
                evento.segundo,
                evento.tipo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                evento.jugador_id,
                jugador.c.nombre.label("jugador"),
                jugador.c.apodo,
                _xg_efectivo(evento).label("xg"),
                evento.xg.label("xg_statsbomb"),
                evento.resultado,
                evento.subtipo,
            )
            .select_from(
                modelo.evento.join(
                    modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id
                ).outerjoin(jugador, evento.jugador_id == jugador.c.id)
            )
            .where(
                evento.partido_id == partido_id,
                evento.periodo < TANDA_DE_PENALTIS,
                evento.tipo.in_(["Shot", "Own Goal For", "Own Goal Against"]),
            )
            .order_by(evento.indice)
        )
        en_propia = [t for t in tiros if t["tipo"] == "Own Goal Against"]
        goles, ocasiones = [], []
        cuenta = {partido["local_id"]: 0, partido["visitante_id"]: 0}
        for tiro in tiros:
            es_gol = tiro["tipo"] == "Own Goal For" or (
                tiro["tipo"] == "Shot" and tiro["resultado"] == "Goal"
            )
            if tiro["tipo"] == "Shot":
                ocasiones.append(
                    {
                        "minuto": tiro["minuto"],
                        "periodo": tiro["periodo"],
                        "seleccion": tiro["seleccion"],
                        "jugador": tiro["jugador"],
                        "apodo": tiro["apodo"],
                        "xg": round(tiro["xg"] or 0.0, 2),
                        "fuente_xg": _fuente_tiro(tiro),
                        "resultado": tiro["resultado"],
                        "penalti": tiro["subtipo"] == "Penalty",
                        "es_gol": es_gol,
                    }
                )
            if not es_gol:
                continue
            cuenta[tiro["seleccion_id"]] = cuenta.get(tiro["seleccion_id"], 0) + 1
            gol = {
                "minuto": tiro["minuto"],
                "segundo": tiro["segundo"],
                "periodo": tiro["periodo"],
                "seleccion": tiro["seleccion"],
                "seleccion_id": tiro["seleccion_id"],
                "jugador": tiro["jugador"],
                "apodo": tiro["apodo"],
                "en_propia_puerta": tiro["tipo"] == "Own Goal For",
                "xg": round(tiro["xg"], 2) if tiro["xg"] is not None else None,
                "fuente_xg": _fuente_tiro(tiro),
                "penalti": tiro["subtipo"] == "Penalty",
                "asistente": None,
                "marcador": (
                    f"{cuenta[partido['local_id']]}-{cuenta[partido['visitante_id']]}"
                ),
                "gol_de_la_victoria": False,
            }
            if gol["en_propia_puerta"]:
                autor = next(
                    (t for t in en_propia if abs(t["indice"] - tiro["indice"]) <= 2),
                    None,
                )
                gol["jugador"] = autor["jugador"] if autor else None
                gol["apodo"] = autor["apodo"] if autor else None
            else:
                gol["asistente"] = self._asistente(partido_id, tiro)
            goles.append(gol)

        ganador = None
        if partido["goles_local"] != partido["goles_visitante"]:
            gana_local = partido["goles_local"] > partido["goles_visitante"]
            ganador = partido["local_id"] if gana_local else partido["visitante_id"]
            perdedor_goles = min(partido["goles_local"], partido["goles_visitante"])
            del_ganador = [g for g in goles if g["seleccion_id"] == ganador]
            if len(del_ganador) > perdedor_goles:
                del_ganador[perdedor_goles]["gol_de_la_victoria"] = True

        if seleccion_id is not None:
            goles = [g for g in goles if g["seleccion_id"] == seleccion_id]
            nombre = self._filas(
                select(modelo.seleccion.c.nombre).where(
                    modelo.seleccion.c.id == seleccion_id
                )
            )[0]["nombre"]
            ocasiones = [o for o in ocasiones if o["seleccion"] == nombre]
        ocasiones.sort(key=lambda o: -o["xg"])
        respuesta = _respuesta(
            {"goles": goles, "ocasiones": ocasiones[:limite]},
            modelo.evento,
            modelo.jugador,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(ocasiones) > limite
        return respuesta

    def ranking_torneo(self, seleccion=None, origen=modelo.ORIGEN_EURO):
        """Una fila por selección con sus cifras de todo el torneo `origen` (la Euro por
        defecto; ADR 0016), o solo la de `seleccion`, por nombre o id.

        Cuenta solo los partidos con eventos en Gold (`partidos`); una selección que no
        ha jugado sale con `partidos` 0 y el resto a 0 o nulo, sin dividir por cero.
        Las cifras son las de `resumen_partido` y `metricas_partido` de cada partido:

        - `goles`: suma de goles (con los `Own Goal For`), sin la tanda de penaltis.
        - `xg_por_partido` y `tiros_por_partido`: `xg` y `tiros` sumados entre `partidos`.
        - `ppda`: media de la PPDA de sus partidos (sin los que no la tienen).
        - `field_tilt`: media del field tilt de sus partidos (de 0 a 100).
        - `acierto_pase`: % de `pases_completados` sobre `pases` en todo el torneo.

        De más a menos goles; a igualdad, más xG y luego el nombre.
        """
        # Los partidos de otro origen (subidos, ADR 0010, u otro torneo) no cuentan: aquí
        # no salen las selecciones que solo han jugado uno de ellos.
        ajenas = self._selecciones_de_otros_origenes(origen)
        filas = {
            fila["id"]: {
                "seleccion_id": fila["id"],
                "seleccion": fila["nombre"],
                "partidos": 0,
                "goles": 0,
                "xg": 0.0,
                "tiros": 0,
                "pases": 0,
                "pases_completados": 0,
                "_ppda": [],
                "_tilt": [],
            }
            for fila in self._filas(select(modelo.seleccion.c.id, modelo.seleccion.c.nombre))
            if fila["id"] not in ajenas
        }
        ppda = {
            (fila["partido_id"], fila["seleccion_id"]): fila["ppda"]
            for fila in self._filas(
                select(
                    metricas.metrica_partido.c.partido_id,
                    metricas.metrica_partido.c.seleccion_id,
                    metricas.metrica_partido.c.ppda,
                )
            )
        }
        for partido in self.listar_partidos(origen=origen)["datos"]:
            for resumen in self.resumen_partido(partido["id"])["datos"]:
                fila = filas[resumen["seleccion_id"]]
                fila["partidos"] += 1
                for campo in ("goles", "xg", "tiros", "pases", "pases_completados"):
                    fila[campo] += resumen[campo] or 0  # xG nulo: partido sin xG de origen
                valor = ppda.get((partido["id"], resumen["seleccion_id"]))
                if valor is not None:
                    fila["_ppda"].append(valor)
                if resumen["field_tilt"] is not None:
                    fila["_tilt"].append(resumen["field_tilt"])

        def media(valores, decimales):
            return round(sum(valores) / len(valores), decimales) if valores else None

        datos = []
        for fila in filas.values():
            jugados = fila["partidos"]
            datos.append(
                {
                    "seleccion_id": fila["seleccion_id"],
                    "seleccion": fila["seleccion"],
                    "partidos": jugados,
                    "goles": fila["goles"],
                    "xg_por_partido": round(fila["xg"] / jugados, 2) if jugados else None,
                    "tiros_por_partido": (
                        round(fila["tiros"] / jugados, 1) if jugados else None
                    ),
                    "ppda": media(fila["_ppda"], 2),
                    "field_tilt": media(fila["_tilt"], 1),
                    "acierto_pase": (
                        round(100 * fila["pases_completados"] / fila["pases"], 1)
                        if fila["pases"]
                        else None
                    ),
                    "_xg": fila["xg"],
                }
            )
        datos.sort(key=lambda f: (-f["goles"], -f["_xg"], f["seleccion"]))
        for fila in datos:
            del fila["_xg"]
        seleccion_id = self._seleccion_id(seleccion)
        if seleccion_id is not None:
            datos = [fila for fila in datos if fila["seleccion_id"] == seleccion_id]
        return _respuesta(
            datos,
            modelo.evento,
            modelo.partido,
            metricas.metrica_partido,
            seleccion_id=seleccion_id,
            origen=None if origen == modelo.ORIGEN_EURO else origen,
        )

    def goleadores_torneo(self, limite=10, origen=modelo.ORIGEN_EURO):
        """Los máximos goleadores del torneo `origen` (la Euro por defecto), con el xG de todos sus tiros.

        `goles`: tiros que acaban en gol, sin la tanda de penaltis; un gol en propia
        puerta no cuenta para quien lo mete. `xg`: suma del xG de todos sus tiros
        (también los fallados y los penaltis), que se compara con `goles` para ver si
        marcó más o menos de lo esperado. `dorsal` sale de las alineaciones y de los
        cambios tácticos, y es nulo si no consta. De más a menos goles; a igualdad,
        más xG y luego el nombre.
        """
        limite = max(int(limite), 0)
        evento = modelo.evento.c
        jugador = modelo.jugador
        goles = func.sum(case((evento.resultado == "Goal", 1), else_=0))
        xg = func.coalesce(func.sum(evento.xg), 0.0)
        filas = self._filas(
            select(
                evento.jugador_id,
                jugador.c.nombre.label("jugador"),
                jugador.c.apodo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                goles.label("goles"),
                xg.label("xg"),
                func.count().label("tiros"),
            )
            .select_from(
                modelo.evento.join(jugador, evento.jugador_id == jugador.c.id).join(
                    modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id
                )
            )
            .where(
                evento.tipo == "Shot",
                evento.periodo < TANDA_DE_PENALTIS,
                evento.partido_id.in_(
                    select(modelo.partido.c.id).where(modelo.partido.c.origen == origen)
                ),
            )
            .group_by(
                evento.jugador_id,
                jugador.c.nombre,
                jugador.c.apodo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre,
            )
            .having(goles > 0)
            .order_by(goles.desc(), xg.desc(), jugador.c.nombre)
            .limit(limite)
        )
        ids = [fila["jugador_id"] for fila in filas]
        dorsales = {}
        for tabla in (modelo.cambio_tactico, modelo.alineacion):  # la alineación pisa
            if not ids:
                break
            for fila in self._filas(
                select(tabla.c.jugador_id, func.max(tabla.c.dorsal).label("dorsal"))
                .where(
                    tabla.c.jugador_id.in_(ids),
                    tabla.c.dorsal.is_not(None),
                    # Solo el torneo: un partido de otro origen no cambia su dorsal.
                    tabla.c.partido_id.in_(
                        select(modelo.partido.c.id).where(modelo.partido.c.origen == origen)
                    ),
                )
                .group_by(tabla.c.jugador_id)
            ):
                dorsales[fila["jugador_id"]] = fila["dorsal"]
        datos = [
            {
                "jugador_id": fila["jugador_id"],
                "jugador": fila["jugador"],
                "apodo": fila["apodo"],
                "seleccion_id": fila["seleccion_id"],
                "seleccion": fila["seleccion"],
                "dorsal": dorsales.get(fila["jugador_id"]),
                "goles": int(fila["goles"]),
                "xg": round(float(fila["xg"]), 2),
                "tiros": fila["tiros"],
            }
            for fila in filas
        ]
        return _respuesta(
            datos,
            modelo.evento,
            modelo.jugador,
            modelo.alineacion,
            limite=limite,
            origen=None if origen == modelo.ORIGEN_EURO else origen,
        )

    def tiros(self, partido_id):
        """Todos los tiros del partido con su posición y xG, en orden de juego.

        Para el mapa de tiros. Cada tiro trae `minuto`, `segundo`, `periodo`,
        `seleccion`, `jugador`, `apodo` (el `player_nickname` de StatsBomb o `None`), `x` e
        `y` (campo de 120×80 de StatsBomb, atacando hacia
        la derecha), `xg` (el de StatsBomb; `None` si no lo da), `xg_propio` (el del
        modelo de TacticFox, `None` sin modelo), `fuente_xg` (`"statsbomb"`, `"propio"`
        si solo hay el propio, o `None`), `resultado`, `es_gol` y `penalti`. Sin la tanda de penaltis. Los goles en propia puerta no son tiros y
        no salen.
        """
        self._comprobar_partido(partido_id)
        evento = modelo.evento.c
        filas = self._filas(
            select(
                evento.minuto,
                evento.segundo,
                evento.periodo,
                modelo.seleccion.c.nombre.label("seleccion"),
                modelo.jugador.c.nombre.label("jugador"),
                modelo.jugador.c.apodo,
                evento.x,
                evento.y,
                evento.xg,
                evento.xg_propio,
                evento.resultado,
                evento.subtipo,
            )
            .select_from(
                modelo.evento.join(
                    modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id
                ).outerjoin(modelo.jugador, evento.jugador_id == modelo.jugador.c.id)
            )
            .where(
                evento.partido_id == partido_id,
                evento.periodo < TANDA_DE_PENALTIS,
                evento.tipo == "Shot",
            )
            .order_by(evento.indice)
        )
        datos = [
            {
                "minuto": fila["minuto"],
                "segundo": fila["segundo"],
                "periodo": fila["periodo"],
                "seleccion": fila["seleccion"],
                "jugador": fila["jugador"],
                "apodo": fila["apodo"],
                "x": fila["x"],
                "y": fila["y"],
                "xg": round(fila["xg"], 2) if fila["xg"] is not None else None,
                "xg_propio": (
                    round(fila["xg_propio"], 2) if fila["xg_propio"] is not None else None
                ),
                "fuente_xg": (
                    "statsbomb"
                    if fila["xg"] is not None
                    else "propio" if fila["xg_propio"] is not None else None
                ),
                "resultado": fila["resultado"],
                "es_gol": fila["resultado"] == "Goal",
                "penalti": fila["subtipo"] == "Penalty",
            }
            for fila in filas
        ]
        return _respuesta(datos, modelo.evento, modelo.jugador, partido_id=partido_id)

    def _asistente(self, partido_id, tiro):
        """Quien dio el último pase completado al goleador justo antes del tiro."""
        evento = modelo.evento.c
        jugador = modelo.jugador
        momento = tiro["minuto"] * 60 + tiro["segundo"]
        pases = self._filas(
            select(evento.minuto, evento.segundo, jugador.c.nombre.label("jugador"))
            .select_from(
                modelo.evento.join(jugador, evento.jugador_id == jugador.c.id)
            )
            .where(
                evento.partido_id == partido_id,
                evento.tipo == "Pass",
                evento.resultado.is_(None),
                evento.seleccion_id == tiro["seleccion_id"],
                evento.receptor_id == tiro["jugador_id"],
                evento.indice < tiro["indice"],
                evento.periodo == tiro["periodo"],
            )
            .order_by(evento.indice.desc())
            .limit(1)
        )
        if not pases:
            return None
        pase = pases[0]
        if momento - (pase["minuto"] * 60 + pase["segundo"]) > SEGUNDOS_ASISTENCIA:
            return None
        return pase["jugador"]

    def estadisticas_jugadores(
        self,
        partido_id,
        seleccion=None,
        jugador=None,
        ordenar_por="pases_completados",
        limite=MAX_JUGADORES,
    ):
        """Totales de cada jugador en un partido, ya calculados, de más a menos.

        `jugador` es su id o parte de su nombre o apodo (sin tildes ni mayúsculas).
        Sin la tanda de penaltis. `xg` es nulo si tiró y ningún tiro trae xG (Wyscout).
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        if ordenar_por not in ESTADISTICAS_JUGADOR:
            raise ValueError(
                f"No se puede ordenar por {ordenar_por!r}: usa una de "
                + ", ".join(ESTADISTICAS_JUGADOR)
            )
        limite = max(int(limite), 0)
        evento = modelo.evento.c
        tabla = modelo.jugador

        def contar(*condiciones):
            return func.sum(case((and_(*condiciones), 1), else_=0))

        tiro = evento.tipo == "Shot"
        pase = evento.tipo == "Pass"
        totales = {
            "pases": contar(pase),
            "pases_completados": contar(pase, evento.resultado.is_(None)),
            "pases_ultimo_tercio": contar(
                pase, evento.resultado.is_(None), evento.x >= 80
            ),
            "tiros": contar(tiro),
            "tiros_a_puerta": contar(
                tiro,
                func.lower(evento.resultado).in_(["goal", "saved", "saved to post"]),
            ),
            "goles": contar(tiro, evento.resultado == "Goal"),
            "xg": func.sum(case((tiro, _xg_efectivo(evento)), else_=0.0)),
            "tiros_con_xg": contar(tiro, _xg_efectivo(evento).is_not(None)),
            "tiros_xg_propio": contar(tiro, evento.xg.is_(None), evento.xg_propio.is_not(None)),
            "regates_completados": contar(
                evento.tipo == "Dribble", evento.resultado == "Complete"
            ),
            "recuperaciones": contar(evento.tipo == "Ball Recovery"),
            "intercepciones": contar(evento.tipo == "Interception"),
            "presiones": contar(evento.tipo == "Pressure"),
            "faltas_cometidas": contar(evento.tipo == "Foul Committed"),
            "faltas_recibidas": contar(evento.tipo == "Foul Won"),
        }
        consulta = (
            select(
                evento.jugador_id,
                tabla.c.nombre.label("jugador"),
                tabla.c.apodo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                *(total.label(nombre) for nombre, total in totales.items()),
            )
            .select_from(
                modelo.evento.join(tabla, evento.jugador_id == tabla.c.id).join(
                    modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id
                )
            )
            .where(
                evento.partido_id == partido_id,
                evento.periodo < TANDA_DE_PENALTIS,
            )
            .group_by(
                evento.jugador_id,
                tabla.c.nombre,
                tabla.c.apodo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre,
            )
        )
        if seleccion_id is not None:
            consulta = consulta.where(evento.seleccion_id == seleccion_id)
        filas = self._filas(consulta)
        for fila in filas:
            # Nulo si tiró y ningún tiro trae xG (Wyscout): no es un 0, es que no hay dato.
            con_xg = fila.pop("tiros_con_xg")
            fila["xg"] = (
                round(float(fila["xg"] or 0.0), 2) if con_xg or not fila["tiros"] else None
            )
            fila["fuente_xg"] = _fuente_xg(fila.pop("tiros_xg_propio"), con_xg)
        if jugador is not None:
            if isinstance(jugador, int) or str(jugador).isdigit():
                filas = [f for f in filas if f["jugador_id"] == int(jugador)]
            else:
                palabras = _simplificar(str(jugador)).split()
                filas = [
                    f
                    for f in filas
                    if all(
                        p in _simplificar(f"{f['jugador']} {f['apodo'] or ''}")
                        for p in palabras
                    )
                ]
        # Un valor nulo (xG sin dato) va al final.
        filas.sort(key=lambda f: (f[ordenar_por] is None, -(f[ordenar_por] or 0), f["jugador"]))
        respuesta = _respuesta(
            filas[:limite],
            modelo.evento,
            modelo.jugador,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            jugador=jugador,
            ordenar_por=ordenar_por,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(filas) > limite
        return respuesta

    def cambios_tacticos(self, partido_id, seleccion=None):
        """Un cambio por evento `Tactical Shift`."""
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        cambio = modelo.cambio_tactico.c
        once = modelo.alineacion.c
        # StatsBomb repite el evento en una fila por jugador: de ahí el `distinct`.
        consulta = (
            select(
                cambio.evento_id,
                cambio.periodo,
                cambio.minuto,
                cambio.segundo,
                cambio.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                cambio.formacion,
            )
            .join_from(
                modelo.cambio_tactico,
                modelo.seleccion,
                cambio.seleccion_id == modelo.seleccion.c.id,
            )
            .where(cambio.partido_id == partido_id)
            .distinct()
            .order_by(cambio.periodo, cambio.minuto, cambio.segundo)
        )
        if seleccion_id is not None:
            consulta = consulta.where(cambio.seleccion_id == seleccion_id)
        iniciales = select(once.seleccion_id, once.formacion).where(
            once.partido_id == partido_id
        )
        # La formación vigente de cada selección, empezando por la del once.
        vigente = {
            fila["seleccion_id"]: fila["formacion"]
            for fila in self._filas(iniciales)
        }
        datos = self._filas(consulta)
        for fila in datos:
            del fila["segundo"]  # solo sirve para ordenar
            anterior = vigente.get(fila["seleccion_id"])
            vigente[fila["seleccion_id"]] = fila["formacion"]
            fila["cambia_dibujo"] = fila["formacion"] != anterior
            fila["formacion"] = presentar_formacion(fila["formacion"])
        return _respuesta(
            datos,
            modelo.cambio_tactico,
            modelo.alineacion,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
        )

    def alineaciones(self, partido_id, seleccion):
        """Once inicial y suplentes que entraron.

        En una `Substitution`, `jugador_id` es quien sale y `receptor_id` quien entra.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        if seleccion_id is None:
            raise ValueError("alineaciones necesita una selección")
        once = modelo.alineacion.c
        evento = modelo.evento.c
        jugador = modelo.jugador
        titulares = self._filas(
            select(
                once.jugador_id,
                once.dorsal,
                jugador.c.nombre,
                jugador.c.apodo,
                once.posicion,
                once.formacion,
            )
            .join_from(modelo.alineacion, jugador, once.jugador_id == jugador.c.id)
            .where(once.partido_id == partido_id, once.seleccion_id == seleccion_id)
            .order_by(once.dorsal, once.jugador_id)
        )
        formaciones = [fila.pop("formacion") for fila in titulares]

        entra = jugador.alias("entra")
        sale = jugador.alias("sale")
        suplentes = (
            select(
                evento.receptor_id.label("jugador_id"),
                entra.c.nombre,
                entra.c.apodo,
                evento.periodo,
                evento.minuto,
                sale.c.nombre.label("sustituye_a"),
            )
            .select_from(
                # `outerjoin`: un cambio no desaparece aunque falte quién entra.
                modelo.evento.outerjoin(
                    entra, evento.receptor_id == entra.c.id
                ).outerjoin(sale, evento.jugador_id == sale.c.id)
            )
            .where(
                evento.partido_id == partido_id,
                evento.seleccion_id == seleccion_id,
                evento.tipo == "Substitution",
            )
            .order_by(evento.periodo, evento.indice)
        )
        return _respuesta(
            {
                "formacion_inicial": (
                    presentar_formacion(formaciones[0]) if formaciones else None
                ),
                "titulares": titulares,
                "suplentes": self._filas(suplentes),
            },
            modelo.alineacion,
            modelo.evento,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
        )

    def eventos(
        self,
        partido_id,
        minuto_desde=0,
        minuto_hasta=130,
        tipo=None,
        limite=200,
        seleccion=None,
        jugador=None,
        periodo=None,
        subtipo=None,
    ):
        """Eventos en orden de juego, con los dos minutos incluidos.

        Devuelve como mucho `limite` filas; `fuente["truncado"]` avisa de que había
        más, para que nadie cuente sobre una lista incompleta. `jugador` es el id de
        quien hace la acción.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        # En SQLite un LIMIT negativo significa «sin límite».
        limite = max(int(limite), 0)
        evento = modelo.evento
        receptor = modelo.jugador.alias("receptor")
        consulta = (
            select(
                *evento.c,
                modelo.seleccion.c.nombre.label("seleccion"),
                modelo.jugador.c.nombre.label("jugador"),
                receptor.c.nombre.label("receptor"),
            )
            .select_from(
                evento.join(
                    modelo.seleccion, evento.c.seleccion_id == modelo.seleccion.c.id
                )
                .outerjoin(modelo.jugador, evento.c.jugador_id == modelo.jugador.c.id)
                .outerjoin(receptor, evento.c.receptor_id == receptor.c.id)
            )
            .where(
                evento.c.partido_id == partido_id,
                evento.c.minuto >= minuto_desde,
                evento.c.minuto <= minuto_hasta,
            )
            # El descuento de una parte repite minutos de la siguiente.
            .order_by(evento.c.periodo, evento.c.indice)
            .limit(limite + 1)  # una de más para saber si se ha recortado
        )
        for columna, valor in (
            (evento.c.tipo, tipo),
            (evento.c.subtipo, subtipo),
            (evento.c.seleccion_id, seleccion_id),
            (evento.c.jugador_id, jugador),
            (evento.c.periodo, periodo),
        ):
            if valor is not None:
                consulta = consulta.where(columna == valor)
        datos = self._filas(consulta)
        respuesta = _respuesta(
            datos[:limite],
            evento,
            partido_id=partido_id,
            minuto_desde=minuto_desde,
            minuto_hasta=minuto_hasta,
            tipo=tipo,
            subtipo=subtipo,
            seleccion_id=seleccion_id,
            jugador_id=jugador,
            periodo=periodo,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(datos) > limite
        return respuesta

    def buscar_jugador(self, nombre):
        """Jugadores cuyo nombre o apodo contiene todas las palabras de `nombre`.

        No distingue tildes ni mayúsculas. Se filtra en Python porque `LIKE` no lo
        hace igual en SQLite y PostgreSQL, y en un torneo hay pocos cientos de filas.
        """
        palabras = _simplificar(nombre).split()
        jugador = modelo.jugador
        encontrados = []
        if palabras:
            for fila in self._filas(
                _con_seleccion(jugador).order_by(jugador.c.nombre)
            ):
                texto = _simplificar(f"{fila['nombre']} {fila['apodo'] or ''}")
                if all(palabra in texto for palabra in palabras):
                    encontrados.append(fila)
        respuesta = _respuesta(encontrados[:MAX_JUGADORES], jugador, nombre=nombre)
        respuesta["fuente"]["truncado"] = len(encontrados) > MAX_JUGADORES
        return respuesta

    def xt_jugadores(
        self, partido_id, seleccion=None, limite=MAX_JUGADORES, dorsales=False
    ):
        """xT de cada jugador en un partido, de más a menos.

        La rejilla del xT es la de `gold.xt_rejilla`, entrenada con Wyscout (ADR 0006), así
        que se compara entre partidos; solo sin ella se ajusta con el propio partido. Con
        `dorsales`, cada fila lleva además su `apodo` y
        su `dorsal` (`None` si no fue titular), de `gold.alineacion`: lo pide la app
        para el ranking; los agentes no, para que el Crítico no lo tome por una cifra.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        limite = max(int(limite), 0)
        tabla = metricas.xt_jugador
        jugador = modelo.jugador
        consulta = (
            select(
                tabla.c.jugador_id,
                jugador.c.nombre.label("jugador"),
                tabla.c.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                tabla.c.xt,
                tabla.c.acciones,
            )
            .select_from(
                tabla.join(jugador, tabla.c.jugador_id == jugador.c.id).join(
                    modelo.seleccion, tabla.c.seleccion_id == modelo.seleccion.c.id
                )
            )
            .where(tabla.c.partido_id == partido_id)
            .order_by(tabla.c.xt.desc(), tabla.c.jugador_id)
            .limit(limite + 1)
        )
        tablas = [tabla]
        if dorsales:
            titular = modelo.alineacion
            consulta = consulta.outerjoin(
                titular,
                (titular.c.partido_id == tabla.c.partido_id)
                & (titular.c.jugador_id == tabla.c.jugador_id),
            ).add_columns(jugador.c.apodo, titular.c.dorsal)
            tablas.append(titular)
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        datos = self._filas(consulta)
        respuesta = _respuesta(
            datos[:limite],
            *tablas,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(datos) > limite
        return respuesta

    def xt_ranking(self, partido_id, por_seleccion=TOP_XT):
        """Los `por_seleccion` jugadores con más xT de cada selección, con dorsal.

        Primero los de la local y luego los de la visitante, cada grupo de más a menos.
        No calcula nada: junta dos veces `xt_jugadores`. Es lo que pinta la tarjeta del
        partido.
        """
        self._comprobar_partido(partido_id)
        [fila] = self._filas(
            select(modelo.partido.c.local_id, modelo.partido.c.visitante_id).where(
                modelo.partido.c.id == partido_id
            )
        )
        lados = [
            self.xt_jugadores(
                partido_id, fila[lado], limite=por_seleccion, dorsales=True
            )
            for lado in ("local_id", "visitante_id")
        ]
        respuesta = _respuesta(
            lados[0]["datos"] + lados[1]["datos"],
            metricas.xt_jugador,
            modelo.alineacion,
            partido_id=partido_id,
            por_seleccion=por_seleccion,
        )
        respuesta["fuente"]["truncado"] = any(lado["fuente"]["truncado"] for lado in lados)
        return respuesta

    def xt_selecciones(self, partido_id, seleccion=None):
        """xT de cada selección en un partido (la suma del de sus jugadores)."""
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        tabla = metricas.xt_seleccion
        consulta = (
            _con_seleccion(tabla)
            .where(tabla.c.partido_id == partido_id)
            .order_by(tabla.c.seleccion_id)
        )
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        respuesta = _respuesta(
            self._filas(consulta),
            tabla,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
        )
        respuesta["lectura"] = lectura_xt(respuesta["datos"])
        return respuesta

    # --- Datos 360 (ADR 0018) -------------------------------------------------------
    # Solo cuentan lo que se ve en cámara. Un partido sin 360 (subido, directo) no
    # tiene filas: se responde `datos` vacío con un `aviso`, nunca ceros.

    def _tiene_360(self, partido_id):
        foto = modelo.foto_360.c
        return bool(
            self._filas(select(foto.evento_id).where(foto.partido_id == partido_id).limit(1))
        )

    def _respuesta_360(self, datos, vacio, partido_id, *tablas, **filtros):
        respuesta = _respuesta(datos, *tablas, partido_id=partido_id, **filtros)
        if not self._tiene_360(partido_id):
            respuesta["datos"] = vacio
            respuesta["aviso"] = SIN_DATOS_360
        return respuesta

    @staticmethod
    def _por_jugador(filas, jugador):
        """Las `filas` (con `jugador_id`, `jugador` y `apodo`) del jugador pedido."""
        if jugador is None:
            return filas
        if isinstance(jugador, int) or str(jugador).isdigit():
            return [f for f in filas if f["jugador_id"] == int(jugador)]
        palabras = _simplificar(str(jugador)).split()
        return [
            f
            for f in filas
            if all(p in _simplificar(f"{f['jugador']} {f['apodo'] or ''}") for p in palabras)
        ]

    def _jugadores_360(self, tabla, partido_id, seleccion_id, jugador):
        consulta = (
            select(
                tabla.c.jugador_id,
                modelo.jugador.c.nombre.label("jugador"),
                modelo.jugador.c.apodo,
                tabla.c.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                *[c for c in tabla.c if c.name not in ("partido_id", "jugador_id", "seleccion_id")],
            )
            .select_from(
                tabla.join(modelo.jugador, tabla.c.jugador_id == modelo.jugador.c.id).join(
                    modelo.seleccion, tabla.c.seleccion_id == modelo.seleccion.c.id
                )
            )
            .where(tabla.c.partido_id == partido_id)
        )
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        return self._por_jugador(self._filas(consulta), jugador)

    def rivales_superados(
        self, partido_id, seleccion=None, jugador=None, limite=MAX_JUGADORES
    ):
        """Rivales superados por los pases (ver `pizarra.metricas.presion`), por selección
        y por jugador (de más a menos).

        `datos` trae `selecciones` y `jugadores`; cada fila lleva `pases` (los medibles,
        con foto 360 en el origen y en el destino), `rivales_superados` y `por_pase`,
        la media por pase medible. Solo cuenta lo que se ve en cámara. Sin 360, `datos`
        va vacío y `aviso` lo dice.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        limite = max(int(limite), 0)
        tabla = metricas.rivales_superados_seleccion
        consulta = _con_seleccion(tabla).where(tabla.c.partido_id == partido_id)
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        selecciones = self._filas(consulta.order_by(tabla.c.seleccion_id))
        jugadores = self._jugadores_360(
            metricas.rivales_superados_jugador, partido_id, seleccion_id, jugador
        )
        for fila in selecciones + jugadores:
            fila["por_pase"] = round(fila["rivales_superados"] / fila["pases"], 2) if fila["pases"] else None
        jugadores.sort(key=lambda f: (-f["rivales_superados"], -f["pases"], f["jugador"]))
        if jugador is not None:
            selecciones = [s for s in selecciones if s["seleccion_id"] in {j["seleccion_id"] for j in jugadores}]
        respuesta = self._respuesta_360(
            {"selecciones": selecciones, "jugadores": jugadores[:limite]},
            {"selecciones": [], "jugadores": []},
            partido_id,
            metricas.rivales_superados_seleccion,
            metricas.rivales_superados_jugador,
            seleccion_id=seleccion_id,
            jugador=jugador,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(jugadores) > limite
        return respuesta

    def presion(self, partido_id, seleccion=None, jugador=None, limite=MAX_JUGADORES):
        """Presión al recibir (ver `pizarra.metricas.presion`): rivales a menos de 5 m
        de quien recibe, de media por recepción medible.

        `datos` trae `partido` (todas las recepciones medibles), `selecciones` y
        `jugadores` (de más a menos presión), cada uno con `recepciones` y
        `presion_media`. Las medias de selección y partido son medias ponderadas por
        recepciones de las de los jugadores. Sin 360, `datos` va vacío y `aviso` lo dice.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        limite = max(int(limite), 0)
        todos = self._jugadores_360(
            metricas.presion_recibir_jugador, partido_id, seleccion_id, None
        )
        jugadores = self._por_jugador(todos, jugador)

        def media(filas):
            recepciones = sum(f["recepciones"] for f in filas)
            if not recepciones:
                return {"recepciones": 0, "presion_media": None}
            total = sum(f["recepciones"] * f["presion_media"] for f in filas)
            return {"recepciones": recepciones, "presion_media": round(total / recepciones, 2)}

        selecciones = []
        for ident in sorted({f["seleccion_id"] for f in jugadores}):
            filas = [f for f in jugadores if f["seleccion_id"] == ident]
            selecciones.append(
                {"seleccion_id": ident, "seleccion": filas[0]["seleccion"], **media(filas)}
            )
        jugadores.sort(key=lambda f: (-f["presion_media"], -f["recepciones"], f["jugador"]))
        respuesta = self._respuesta_360(
            {"partido": media(jugadores), "selecciones": selecciones, "jugadores": jugadores[:limite]},
            {"partido": None, "selecciones": [], "jugadores": []},
            partido_id,
            metricas.presion_recibir_jugador,
            seleccion_id=seleccion_id,
            jugador=jugador,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(jugadores) > limite
        return respuesta

    def linea_defensiva(self, partido_id, seleccion=None):
        """Altura de la línea defensiva por tramo y selección (ver `pizarra.metricas.presion`).

        `altura`: x media de 0 (su portería) a 120 de los cuatro defensas visibles más
        retrasados cuando el rival tiene el balón; `eventos`, los eventos con foto que
        entran en la media. Los tramos sin cuatro defensas visibles no salen. Sin 360,
        `datos` va vacío y `aviso` lo dice.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        tabla = metricas.linea_defensiva_tramo
        consulta = _con_seleccion(tabla).where(tabla.c.partido_id == partido_id)
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        filas = self._filas(consulta)
        filas.sort(key=lambda f: (f["seleccion_id"], ORDEN_TRAMOS.index(f["tramo"])
                                  if f["tramo"] in ORDEN_TRAMOS else len(ORDEN_TRAMOS)))
        return self._respuesta_360(
            filas, [], partido_id, tabla, seleccion_id=seleccion_id
        )

    def _quien_en_360(self, partido_id):
        """Lo que hace falta para nombrar a alguien en una foto 360: los nombres visibles
        (apodo o nombre) de los jugadores del partido y de sus selecciones, la sucesión de
        porteros de cada selección (`[(desde_indice, jugador_id)]`: el titular y los que
        entraron por él) y la selección rival de cada una."""
        partido = self._filas(
            select(modelo.partido.c.local_id, modelo.partido.c.visitante_id).where(
                modelo.partido.c.id == partido_id
            )
        )[0]
        rival_de = {
            partido["local_id"]: partido["visitante_id"],
            partido["visitante_id"]: partido["local_id"],
        }
        jug, ali, ev = modelo.jugador.c, modelo.alineacion.c, modelo.evento.c
        nombres = {
            fila["id"]: fila["apodo"] or fila["nombre"]
            for fila in self._filas(
                select(jug.id, jug.nombre, jug.apodo).where(
                    jug.id.in_(select(ev.jugador_id).where(ev.partido_id == partido_id))
                    | jug.id.in_(select(ev.receptor_id).where(ev.partido_id == partido_id))
                    | jug.id.in_(select(ali.jugador_id).where(ali.partido_id == partido_id))
                )
            )
        }
        sel = modelo.seleccion.c
        for fila in self._filas(
            select(sel.id, sel.nombre).where(sel.id.in_(list(rival_de)))
        ):
            nombres[("sel", fila["id"])] = fila["nombre"]
        porteros = {
            fila["seleccion_id"]: [(-1, fila["jugador_id"])]
            for fila in self._filas(
                select(ali.seleccion_id, ali.jugador_id).where(
                    ali.partido_id == partido_id, ali.posicion == "Goalkeeper"
                )
            )
        }
        for cambio in self._filas(
            select(ev.seleccion_id, ev.indice, ev.jugador_id, ev.receptor_id)
            .where(ev.partido_id == partido_id, ev.tipo == "Substitution")
            .order_by(ev.indice)
        ):
            sucesion = porteros.get(cambio["seleccion_id"])
            if sucesion and sucesion[-1][1] == cambio["jugador_id"] and cambio["receptor_id"]:
                sucesion.append((cambio["indice"], cambio["receptor_id"]))
        return nombres, porteros, rival_de

    def _fotos(self, partido_id, condiciones):
        """Eventos con foto 360 que cumplen `condiciones` (sobre `gold.evento`), en orden
        de juego, cada uno con sus `jugadores` y su `area_visible`."""
        evento, foto = modelo.evento.c, modelo.foto_360.c
        eventos = self._filas(
            select(
                evento.id.label("evento_id"),
                evento.periodo,
                evento.minuto,
                evento.segundo,
                evento.tipo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("seleccion"),
                evento.indice,
                evento.jugador_id,
            )
            .select_from(
                modelo.evento.join(
                    modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id
                )
            )
            .where(
                evento.partido_id == partido_id,
                *condiciones,
                evento.id.in_(select(foto.evento_id).where(foto.partido_id == partido_id)),
            )
            .order_by(evento.indice)
        )
        ids = [e["evento_id"] for e in eventos]
        jugadores = {i: [] for i in ids}
        areas = {}
        # Por lotes: SQLite limita los parámetros de un `IN`.
        for inicio in range(0, len(ids), 200):
            lote = ids[inicio : inicio + 200]
            for fila in self._filas(
                select(foto.evento_id, foto.companero, foto.actor, foto.portero, foto.x, foto.y)
                .where(foto.evento_id.in_(lote))
                .order_by(foto.evento_id, foto.orden)
            ):
                jugadores[fila.pop("evento_id")].append(fila)
            area = modelo.area_visible_360.c
            for fila in self._filas(
                select(area.evento_id, area.poligono).where(area.evento_id.in_(lote))
            ):
                areas[fila["evento_id"]] = fila["poligono"]
        nombres, porteros, rival_de = self._quien_en_360(partido_id) if eventos else ({}, {}, {})
        for e in eventos:
            indice, actor_id = e.pop("indice"), e.pop("jugador_id")
            rival = rival_de.get(e["seleccion_id"])
            for jugador in jugadores[e["evento_id"]]:
                lado = e["seleccion_id"] if jugador["companero"] else rival
                jugador["seleccion"] = e["seleccion"] if jugador["companero"] else nombres.get(("sel", rival))
                # Solo se nombra a quien se sabe seguro: quien hace la jugada y el portero
                # que estaba en la portería en ese momento (alineación y cambios).
                if jugador["actor"]:
                    jugador["nombre"] = nombres.get(actor_id)
                elif jugador["portero"]:
                    jugador["nombre"] = nombres.get(_portero_en(porteros.get(lado, []), indice))
                else:
                    jugador["nombre"] = None
            e["jugadores"] = jugadores[e["evento_id"]]
            e["area_visible"] = areas.get(e["evento_id"])
        return eventos

    def foto_360(self, partido_id, evento_id):
        """La foto 360 de un evento: `jugadores` (`companero`, `actor`, `portero`, `x`, `y`,
        `seleccion` y `nombre`) y `area_visible` (polígono de pares [x, y]). StatsBomb no
        dice quién es cada punto: `nombre` solo va con quien hace la jugada y con el
        portero (el que estaba en la portería en ese momento); en el resto, `None`.

        `ValueError` si el partido no existe o el evento no tiene foto.
        """
        self._comprobar_partido(partido_id)
        eventos = self._fotos(partido_id, [modelo.evento.c.id == str(evento_id)])
        if not eventos:
            raise ValueError(f"No hay foto 360 del evento {evento_id} en el partido {partido_id}")
        return _respuesta(
            eventos[0], modelo.foto_360, modelo.area_visible_360, modelo.evento,
            partido_id=partido_id, evento_id=str(evento_id),
        )

    def fotos_360(self, partido_id, desde, hasta):
        """Las fotos 360 de los eventos entre los minutos `desde` y `hasta` (incluidos),
        en orden de juego. El minuto es el del marcador: el 45 puede salir de las dos
        partes (mira `periodo`). Sin 360, `datos` va vacío y `aviso` lo dice."""
        self._comprobar_partido(partido_id)
        evento = modelo.evento.c
        desde, hasta = int(desde), int(hasta)
        if hasta < desde:
            raise ValueError("`hasta` no puede ser menor que `desde`")
        if hasta - desde > MAX_MINUTOS_FOTOS:
            raise ValueError(f"Como mucho {MAX_MINUTOS_FOTOS} minutos de diferencia")
        eventos = self._fotos(
            partido_id,
            [evento.minuto >= desde, evento.minuto <= hasta, evento.periodo < TANDA_DE_PENALTIS],
        )
        return self._respuesta_360(
            eventos, [], partido_id, modelo.foto_360, modelo.area_visible_360, modelo.evento,
            desde=desde, hasta=hasta,
        )

    def seguimiento(self, partido_id, periodo, desde, hasta):
        """Los fotogramas de seguimiento (ADR 0020) de `periodo` entre los segundos de juego
        `desde` y `hasta` (incluidos; `minuto * 60 + segundo`, como el replay), en orden.

        `datos` trae `jugadores` (`local` y `visitante`: por dorsal, su `nombre`, `portero` y
        `jugador_id`), `periodos` (de cada uno, `[inicio, fin]` en segundos de juego) y
        `fotogramas`: cada uno con `t`, `periodo`, `balon` (`[x, y]` en las coordenadas del
        local, o `None`), `local` y `visitante` (`[dorsal, x, y]` en las suyas), `forma`
        (`metricas.seguimiento.forma` de cada selección) y `presion`
        (`metricas.seguimiento.presion`). Sin seguimiento, vacío y con `aviso`.
        """
        self._comprobar_partido(partido_id)
        desde, hasta = float(desde), float(hasta)
        if hasta < desde:
            raise ValueError("`hasta` no puede ser menor que `desde`")
        if hasta - desde > MAX_SEGUNDOS_SEGUIMIENTO:
            raise ValueError(f"Como mucho {MAX_SEGUNDOS_SEGUIMIENTO} segundos de diferencia")
        tabla, jugador = modelo.seguimiento.c, modelo.seguimiento_jugador.c
        fuente = (modelo.seguimiento, modelo.seguimiento_jugador)
        vacio = {"jugadores": {"local": {}, "visitante": {}}, "periodos": {}, "fotogramas": []}
        periodos = {
            str(f["periodo"]): [f["inicio"], f["fin"]]
            for f in self._filas(
                select(tabla.periodo, func.min(tabla.t).label("inicio"), func.max(tabla.t).label("fin"))
                .where(tabla.partido_id == partido_id)
                .group_by(tabla.periodo)
                .order_by(tabla.periodo)
            )
        }
        if not periodos:
            respuesta = _respuesta(vacio, *fuente, partido_id=partido_id)
            respuesta["aviso"] = SIN_SEGUIMIENTO
            return respuesta
        partido = self._filas(
            select(modelo.partido.c.local_id, modelo.partido.c.visitante_id).where(
                modelo.partido.c.id == partido_id
            )
        )[0]
        lados = {partido["local_id"]: "local", partido["visitante_id"]: "visitante"}
        jugadores = {"local": {}, "visitante": {}}
        porteros = {"local": set(), "visitante": set()}
        for fila in self._filas(select(jugador).where(jugador.partido_id == partido_id)):
            lado = lados.get(fila["seleccion_id"])
            if lado is None:
                continue
            jugadores[lado][str(fila["dorsal"])] = {
                "nombre": fila["nombre"],
                "portero": bool(fila["portero"]),
                "jugador_id": fila["jugador_id"],
            }
            if fila["portero"]:
                porteros[lado].add(fila["dorsal"])
        fotogramas = []
        for fila in self._filas(
            select(tabla)
            .where(
                tabla.partido_id == partido_id,
                tabla.periodo == int(periodo),
                tabla.t >= desde,
                tabla.t <= hasta,
            )
            .order_by(tabla.t)
        ):
            balon = None if fila["balon_x"] is None else [fila["balon_x"], fila["balon_y"]]
            fotogramas.append(
                {
                    "t": fila["t"],
                    "periodo": fila["periodo"],
                    "balon": balon,
                    "local": fila["local"],
                    "visitante": fila["visitante"],
                    "forma": {
                        lado: metricas_seguimiento.forma(fila[lado], porteros[lado])
                        for lado in ("local", "visitante")
                    },
                    "presion": metricas_seguimiento.presion(fila["local"], fila["visitante"], balon),
                }
            )
        datos = {
            "jugadores": jugadores,
            "periodos": periodos,
            "fotogramas": fotogramas,
        }
        return _respuesta(
            datos, *fuente, partido_id=partido_id, periodo=int(periodo), desde=desde, hasta=hasta
        )

    def xt_zonas(self, partido_id):
        """xT que generó cada selección desde cada zona del campo (rejilla 12 x 8).

        `datos` trae `columnas`, `filas` y `selecciones`: una por selección, con su
        `seleccion`, `seleccion_id`, sus `zonas` (`columna`, `fila`, `xt`, solo las de
        xT positivo) y `maximo`, el mayor `xt` de sus zonas (0 si no hay). El cálculo
        es `xt_por_zonas`, con los eventos de `gold.evento` y la rejilla entrenada de
        `gold.xt_rejilla`. Sin rejilla no calcula nada: `selecciones` va vacío.
        """
        self._comprobar_partido(partido_id)
        fuente = (modelo.evento, metricas.xt_rejilla)
        datos = {"columnas": COLUMNAS, "filas": FILAS, "selecciones": []}
        rejilla = rejilla_gold(self._engine)
        if rejilla is None:
            return _respuesta(datos, *fuente, partido_id=partido_id)
        evento = modelo.evento.c
        filas = self._filas(
            select(
                evento.tipo,
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("team"),
                evento.jugador_id.label("player"),
                evento.x,
                evento.y,
                evento.fin_x,
                evento.fin_y,
                evento.resultado,
            )
            .join_from(
                modelo.evento,
                modelo.seleccion,
                evento.seleccion_id == modelo.seleccion.c.id,
            )
            .where(evento.partido_id == partido_id, evento.tipo.in_(["Pass", "Carry"]))
            .order_by(evento.periodo, evento.indice)
        )
        eventos = pd.DataFrame(
            filas,
            columns=[
                "tipo",
                "seleccion_id",
                "team",
                "player",
                "x",
                "y",
                "fin_x",
                "fin_y",
                "resultado",
            ],
        )
        # Solo un pase tiene resultado que lo haga fallido; en una conducción no cuenta.
        eventos["pass_outcome"] = eventos["resultado"].where(eventos["tipo"] == "Pass")
        ids = dict(zip(eventos["team"], eventos["seleccion_id"]))
        zonas = xt_por_zonas(eventos, rejilla)
        for nombre in sorted(ids, key=lambda n: ids[n]):
            propias = zonas[zonas["team"] == nombre]
            datos["selecciones"].append(
                {
                    "seleccion": nombre,
                    "seleccion_id": int(ids[nombre]),
                    "zonas": [
                        {"columna": int(c), "fila": int(f), "xt": float(v)}
                        for c, f, v in zip(
                            propias["columna"], propias["fila"], propias["xt"]
                        )
                    ],
                    "maximo": float(propias["xt"].max()) if len(propias) else 0.0,
                }
            )
        return _respuesta(datos, *fuente, partido_id=partido_id)

    def tactica(self, partido_id):
        """Táctica de cada selección por tramos de 15 minutos (`pizarra.metricas.tactica`).

        `datos` trae `tramos` (los del partido, en orden), `con_360` y `selecciones`: una
        por selección con su `seleccion`, `seleccion_id` y `tramos`, cada uno con:

        - `sin_balon`: `presiones`, `ppda`, `altura` (m), `perdidas`, `contrapresion` (%)
          y `puntos` (`[x, y]` de cada presión), de `presion_por_tramo` y `puntos_de_presion`.
        - `con_balon`: `izquierda`, `centro`, `derecha`, `progresiones`
          (`carriles_por_tramo`) y `field_tilt` (`dominio_por_tramos`).
        - `red`: `nodos` y `aristas` de los pases completados del tramo (`red_de_pases_tramo`).
        - `bloque`: `con` y `sin` (`bloque_360`), o `None` sin fotos 360.

        Todo se calcula con los eventos de `gold.evento` y las fotos de `gold.foto_360`.
        Lo que no se puede medir va como `None`, no como 0.
        """
        self._comprobar_partido(partido_id)
        evento = modelo.evento.c
        filas = self._filas(
            select(
                evento.id,
                evento.indice.label("index"),
                evento.periodo.label("period"),
                evento.minuto.label("minute"),
                evento.segundo.label("second"),
                evento.seleccion_id,
                modelo.seleccion.c.nombre.label("team"),
                evento.jugador_id.label("player"),
                evento.receptor_id.label("pass_recipient"),
                evento.tipo,
                evento.subtipo,
                evento.x,
                evento.y,
                evento.fin_x,
                evento.fin_y,
                evento.resultado,
            )
            .join_from(modelo.evento, modelo.seleccion, evento.seleccion_id == modelo.seleccion.c.id)
            .where(evento.partido_id == partido_id)
            .order_by(evento.periodo, evento.indice)
        )
        eventos = pd.DataFrame(filas)
        fuente = (modelo.evento, modelo.foto_360, modelo.jugador, modelo.alineacion)
        datos = {"tramos": [], "con_360": False, "selecciones": []}
        if eventos.empty:
            return _respuesta(datos, *fuente, partido_id=partido_id)
        es_pase = eventos["tipo"] == "Pass"
        eventos["pass_outcome"] = eventos["resultado"].where(es_pase)
        eventos["pass_recipient"] = eventos["pass_recipient"].where(es_pase)
        eventos["duel_type"] = eventos["subtipo"].where(eventos["tipo"] == "Duel")
        eventos["shot_statsbomb_xg"] = None

        presion = tactica.presion_por_tramo(eventos)
        puntos = tactica.puntos_de_presion(eventos)
        carriles = tactica.carriles_por_tramo(eventos)
        dominio = dominio_por_tramos(eventos)
        fotos = fotos_gold(self._engine, partido_id)
        bloque = tactica.bloque_360(fotos, eventos) if not fotos.empty else pd.DataFrame(
            columns=tactica.COLUMNAS_BLOQUE
        )
        datos["con_360"] = not fotos.empty
        datos["tramos"] = [t for t in tactica.ORDEN_TRAMOS if t in set(presion["tramo"])]

        jugador = modelo.jugador.c
        nombres = {
            f["id"]: f
            for f in self._filas(
                select(jugador.id, jugador.nombre, jugador.apodo).where(
                    jugador.id.in_(select(evento.jugador_id).where(evento.partido_id == partido_id))
                )
            )
        }
        titular = modelo.alineacion.c
        dorsales = {
            f["jugador_id"]: f["dorsal"]
            for f in self._filas(
                select(titular.jugador_id, titular.dorsal).where(titular.partido_id == partido_id)
            )
        }

        def numero(valor):
            return None if valor is None or pd.isna(valor) else float(valor)

        def una(tabla, tramo, nombre):
            fila = tabla[(tabla["tramo"] == tramo) & (tabla["seleccion"] == nombre)]
            return fila.iloc[0] if len(fila) else None

        ids = dict(zip(eventos["team"], eventos["seleccion_id"]))
        for nombre in sorted(ids, key=lambda n: ids[n]):
            tramos = []
            for tramo in datos["tramos"]:
                p = una(presion, tramo, nombre)
                c = una(carriles, tramo, nombre)
                d = una(dominio, tramo, nombre)
                suyos = puntos[(puntos["tramo"] == tramo) & (puntos["seleccion"] == nombre)]
                nodos, aristas = tactica.red_de_pases_tramo(eventos, nombre, tramo)
                forma = {}
                for fase in ("con", "sin"):
                    b = bloque[
                        (bloque["tramo"] == tramo)
                        & (bloque["seleccion"] == nombre)
                        & (bloque["fase"] == fase)
                    ]
                    forma[fase] = (
                        {
                            columna: int(b.iloc[0][columna]) if columna == "fotos" else numero(b.iloc[0][columna])
                            for columna in tactica.COLUMNAS_BLOQUE[3:]
                        }
                        if len(b)
                        else None
                    )
                tramos.append(
                    {
                        "tramo": tramo,
                        "sin_balon": {
                            "presiones": int(p["presiones"]),
                            "ppda": numero(p["ppda"]),
                            "altura": numero(p["altura"]),
                            "perdidas": int(p["perdidas"]),
                            "contrapresion": numero(p["contrapresion"]),
                            "puntos": [
                                [round(float(x), 1), round(float(y), 1)]
                                for x, y in zip(suyos["x"], suyos["y"])
                            ],
                        },
                        "con_balon": {
                            **{k: int(c[k]) for k in (*tactica.CARRILES, "progresiones")},
                            "field_tilt": numero(d["field_tilt"]) if d is not None else None,
                        },
                        "red": {
                            "nodos": [
                                {
                                    "jugador_id": int(j),
                                    "jugador": nombres.get(j, {}).get("nombre"),
                                    "apodo": nombres.get(j, {}).get("apodo"),
                                    "dorsal": dorsales.get(j),
                                    "x": float(x),
                                    "y": float(y),
                                    "pases": int(n),
                                }
                                for j, x, y, n in zip(
                                    nodos["jugador"], nodos["x"], nodos["y"], nodos["pases"]
                                )
                            ],
                            "aristas": [
                                {"de_id": int(de), "a_id": int(a), "pases": int(n)}
                                for de, a, n in zip(aristas["de"], aristas["a"], aristas["pases"])
                            ],
                        },
                        "bloque": forma if datos["con_360"] else None,
                    }
                )
            datos["selecciones"].append(
                {"seleccion": nombre, "seleccion_id": int(ids[nombre]), "tramos": tramos}
            )
        return _respuesta(datos, *fuente, partido_id=partido_id)

    def estilo_juego(self, seleccion, origen=modelo.ORIGEN_EURO):
        """Estilo de juego de una selección en todo el torneo `origen` (la Euro por defecto).

        Cada torneo se agrupa por separado (ADR 0016): `grupo`, `similares`,
        `media_torneo` y `rango_torneo` son solo de las selecciones de ese torneo, y una
        selección que no lo ha jugado sale vacía.

        `datos` trae su `grupo`, la `etiqueta`, los rasgos (medias por partido) y
        `similares`: las otras selecciones del mismo grupo. Además trae `media_torneo`
        (media de cada rasgo entre todas las selecciones) y `rango_torneo` (`min` y
        `max` de cada rasgo), para situar a la selección y normalizar el radar. Se
        ignoran los nulos. Vacío si no se han calculado los estilos.
        """
        seleccion_id = self._seleccion_id(seleccion)
        if seleccion_id is None:
            raise ValueError("estilo_juego necesita una selección")
        tabla = metricas.estilo_seleccion
        del_torneo = self._selecciones_del_origen(origen)
        filas = self._filas(
            _con_seleccion(tabla).where(
                tabla.c.seleccion_id == seleccion_id,
                tabla.c.seleccion_id.in_(del_torneo),
            )
        )
        datos = {}
        if filas:
            datos = filas[0]
            companeras = self._filas(
                select(modelo.seleccion.c.nombre)
                .join_from(
                    tabla, modelo.seleccion, tabla.c.seleccion_id == modelo.seleccion.c.id
                )
                .where(
                    tabla.c.grupo == datos["grupo"],
                    tabla.c.seleccion_id != seleccion_id,
                    tabla.c.seleccion_id.in_(del_torneo),
                )
                .order_by(modelo.seleccion.c.nombre)
            )
            datos["similares"] = [fila["nombre"] for fila in companeras]
            todas = self._filas(
                select(*(tabla.c[r] for r in _RASGOS_ESTILO)).where(
                    tabla.c.seleccion_id.in_(del_torneo)
                )
            )
            media, rango = {}, {}
            for rasgo in _RASGOS_ESTILO:
                valores = [f[rasgo] for f in todas if f[rasgo] is not None]
                media[rasgo] = sum(valores) / len(valores) if valores else None
                rango[rasgo] = {
                    "min": min(valores) if valores else None,
                    "max": max(valores) if valores else None,
                }
            datos["media_torneo"] = media
            datos["rango_torneo"] = rango
        return _respuesta(
            datos,
            tabla,
            seleccion_id=seleccion_id,
            origen=None if origen == modelo.ORIGEN_EURO else origen,
        )

    def red_pases(self, partido_id, seleccion, dorsales=False):
        """`datos` tiene `nodos` (jugadores y posición media) y `aristas` (parejas).

        Con `dorsales`, cada nodo lleva el suyo (`None` si no fue titular) y su `apodo`. Lo pide el
        campo de la app; los agentes no, para que el Crítico no lo tome por una cifra.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        if seleccion_id is None:
            raise ValueError("red_pases necesita una selección")
        nodo = metricas.red_pases_nodo
        arista = metricas.red_pases_arista
        jugador = modelo.jugador
        nodos = (
            select(*nodo.c, jugador.c.nombre.label("jugador"))
            .join_from(nodo, jugador, nodo.c.jugador_id == jugador.c.id)
            .where(
                nodo.c.partido_id == partido_id, nodo.c.seleccion_id == seleccion_id
            )
            .order_by(nodo.c.pases.desc(), nodo.c.jugador_id)
        )
        tablas = [nodo, arista]
        if dorsales:
            titular = modelo.alineacion
            nodos = nodos.outerjoin(
                titular,
                (titular.c.partido_id == nodo.c.partido_id)
                & (titular.c.jugador_id == nodo.c.jugador_id),
            ).add_columns(jugador.c.apodo, titular.c.dorsal)
            tablas.append(titular)
        de = jugador.alias("de")
        a = jugador.alias("a")
        aristas = (
            select(*arista.c, de.c.nombre.label("de"), a.c.nombre.label("a"))
            .select_from(
                arista.join(de, arista.c.de_id == de.c.id).join(
                    a, arista.c.a_id == a.c.id
                )
            )
            .where(
                arista.c.partido_id == partido_id,
                arista.c.seleccion_id == seleccion_id,
            )
            .order_by(arista.c.pases.desc(), arista.c.de_id, arista.c.a_id)
        )
        return _respuesta(
            {"nodos": self._filas(nodos), "aristas": self._filas(aristas)},
            *tablas,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
        )

    def jugador_en_partido(self, partido_id, jugador_id):
        """Un jugador en un partido: quién es, cuánto jugó, sus cifras y sus acciones.

        Reutiliza `estadisticas_jugadores` y `xt_jugadores`: no calcula ninguna métrica.
        Los minutos salen de la alineación y de los cambios (y de una roja o una doble
        amarilla): el titular entra en el 0 y el suplente cuando lo cambian; sale al ser
        sustituido, al ser expulsado o al acabar el partido, que es el minuto del último
        evento sin la tanda de penaltis (con la prórroga, si la hubo). Los minutos son
        los de StatsBomb, que cuentan desde el inicio del partido.
        `acciones` trae la posición de cada acción de `ACCIONES_JUGADOR`, para el mapa,
        y `acciones_por_tipo` cuántas hay de cada tipo.
        Lanza `ValueError` si el jugador no jugó el partido.
        """
        self._comprobar_partido(partido_id)
        jugador_id = int(jugador_id)
        once = modelo.alineacion.c
        evento = modelo.evento.c
        cambio_tactico = modelo.cambio_tactico.c

        titular = self._filas(
            select(once.seleccion_id, once.dorsal).where(
                once.partido_id == partido_id, once.jugador_id == jugador_id
            )
        )
        cambios = self._filas(
            select(evento.seleccion_id, evento.minuto, evento.jugador_id)
            .where(
                evento.partido_id == partido_id,
                evento.tipo == "Substitution",
                or_(evento.jugador_id == jugador_id, evento.receptor_id == jugador_id),
            )
            .order_by(evento.periodo, evento.indice)
        )
        # En una `Substitution`, `jugador_id` es quien sale y `receptor_id` quien entra.
        entrada = next((c for c in cambios if c["jugador_id"] != jugador_id), None)
        if not titular and entrada is None:
            raise ValueError(f"El jugador {jugador_id} no jugó el partido {partido_id}")
        seleccion_id = (titular or [entrada])[0]["seleccion_id"]

        salidas = [c["minuto"] for c in cambios if c["jugador_id"] == jugador_id]
        [expulsion] = self._filas(
            select(func.min(evento.minuto).label("minuto")).where(
                evento.partido_id == partido_id,
                evento.jugador_id == jugador_id,
                evento.tipo.in_(["Foul Committed", "Bad Behaviour"]),
                evento.resultado.in_(["Red Card", "Second Yellow"]),
            )
        )
        if expulsion["minuto"] is not None:
            salidas.append(expulsion["minuto"])
        [final] = self._filas(
            select(func.max(evento.minuto).label("minuto")).where(
                evento.partido_id == partido_id, evento.periodo < TANDA_DE_PENALTIS
            )
        )
        desde = 0 if titular else entrada["minuto"]
        hasta = min(salidas, default=final["minuto"])

        dorsal = titular[0]["dorsal"] if titular else None
        if dorsal is None:
            # Un suplente no está en el once: su dorsal sale de un cambio de sistema
            # posterior a su entrada, en el que ya está en el campo.
            dorsales = self._filas(
                select(cambio_tactico.dorsal)
                .where(
                    cambio_tactico.partido_id == partido_id,
                    cambio_tactico.jugador_id == jugador_id,
                    cambio_tactico.dorsal.is_not(None),
                )
                .order_by(cambio_tactico.periodo, cambio_tactico.minuto)
            )
            dorsal = dorsales[0]["dorsal"] if dorsales else None

        [persona] = self._filas(
            select(modelo.jugador.c.nombre, modelo.jugador.c.apodo).where(
                modelo.jugador.c.id == jugador_id
            )
        )
        [seleccion] = self._filas(
            select(modelo.seleccion.c.nombre).where(modelo.seleccion.c.id == seleccion_id)
        )
        # Sin eventos (un suplente que no tocó el balón) no hay fila: todo a cero.
        [estadisticas] = self.estadisticas_jugadores(
            partido_id, seleccion=seleccion_id, jugador=jugador_id
        )["datos"] or [{nombre: 0 for nombre in ESTADISTICAS_JUGADOR}]
        xt = next(
            (
                {"xt": fila["xt"], "acciones": fila["acciones"]}
                for fila in self.xt_jugadores(
                    partido_id, seleccion=seleccion_id, limite=1000
                )["datos"]
                if fila["jugador_id"] == jugador_id
            ),
            None,
        )

        filas = self._filas(
            select(
                evento.tipo,
                evento.periodo,
                evento.minuto,
                evento.segundo,
                evento.x,
                evento.y,
                evento.fin_x,
                evento.fin_y,
                evento.xg,
                evento.resultado,
            )
            .where(
                evento.partido_id == partido_id,
                evento.jugador_id == jugador_id,
                evento.periodo < TANDA_DE_PENALTIS,
                evento.tipo.in_(list(ACCIONES_JUGADOR)),
                evento.x.is_not(None),
                evento.y.is_not(None),
            )
            .order_by(evento.periodo, evento.indice)
        )
        acciones = [{**fila, "tipo": ACCIONES_JUGADOR[fila["tipo"]]} for fila in filas]
        por_tipo = {tipo: 0 for tipo in ACCIONES_JUGADOR.values()}
        for accion in acciones:
            por_tipo[accion["tipo"]] += 1

        return _respuesta(
            {
                "jugador_id": jugador_id,
                "jugador": persona["nombre"],
                "apodo": persona["apodo"],
                "seleccion_id": seleccion_id,
                "seleccion": seleccion["nombre"],
                "titular": bool(titular),
                "dorsal": dorsal,
                "minutos": max(hasta - desde, 0),
                "estadisticas": {n: estadisticas[n] for n in ESTADISTICAS_JUGADOR},
                "xt": xt,
                "acciones": acciones,
                "acciones_por_tipo": por_tipo,
            },
            modelo.alineacion,
            modelo.evento,
            modelo.jugador,
            modelo.cambio_tactico,
            metricas.xt_jugador,
            partido_id=partido_id,
            jugador_id=jugador_id,
        )
