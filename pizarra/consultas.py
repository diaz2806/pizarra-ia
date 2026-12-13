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

from sqlalchemy import and_, case, create_engine, distinct, func, or_, select

from pizarra.gold import metricas, modelo
from pizarra.metricas.dominio import TRAMOS

# El mismo formato ("4-2-3-1") que la formación inicial de las métricas.
from pizarra.metricas.formaciones import _presentar as presentar_formacion

MAX_JUGADORES = 25
ORDEN_TRAMOS = [etiqueta for parte in TRAMOS.values() for etiqueta, _ in parte]
TANDA_DE_PENALTIS = 5  # `periodo` que no forma parte del juego


def _respuesta(datos, *tablas, **filtros):
    """`filtros` sin valor (`None`) no se han aplicado y no se anotan."""
    return {
        "datos": datos,
        "fuente": {
            "tabla": ", ".join(tabla.fullname for tabla in tablas),
            "filtros": {k: v for k, v in filtros.items() if v is not None},
        },
    }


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


def _con_seleccion(tabla):
    """Filas de una tabla de métricas con el nombre de su selección."""
    return select(*tabla.c, modelo.seleccion.c.nombre.label("seleccion")).join_from(
        tabla, modelo.seleccion, tabla.c.seleccion_id == modelo.seleccion.c.id
    )


class Consultas:
    def __init__(self, engine):
        """`engine` es un `Engine` o la URL de conexión."""
        if isinstance(engine, str):
            engine = create_engine(engine)
        self._engine = modelo.preparar_engine(engine)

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

    def listar_partidos(self, fase=None):
        """Partidos por fecha; `fase` como en StatsBomb (`Group Stage`, `Final`…)."""
        consulta = _consulta_partidos()
        if fase is not None:
            consulta = consulta.where(
                func.lower(modelo.partido.c.fase) == fase.lower()
            )
        datos = self._filas(consulta)
        for fila in datos:
            fila["fecha"] = fila["fecha"].isoformat()
        return _respuesta(datos, modelo.partido, fase=fase)

    def partido(self, partido_id):
        """Fecha, fase, selecciones y marcador de un partido."""
        self._comprobar_partido(partido_id)
        [fila] = self._filas(
            _consulta_partidos().where(modelo.partido.c.id == partido_id)
        )
        fila["fecha"] = fila["fecha"].isoformat()
        return _respuesta(fila, modelo.partido, id=partido_id)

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
        """PPDA, altura de recuperación y formación inicial de cada selección."""
        return self._metricas(metricas.metrica_partido, partido_id, seleccion)

    def metricas_tramos(self, partido_id, seleccion=None):
        """Pases completados, tiros, xG y field tilt por tramo, en orden de juego."""
        respuesta = self._metricas(metricas.metrica_tramo, partido_id, seleccion)
        respuesta["datos"].sort(key=lambda fila: ORDEN_TRAMOS.index(fila["tramo"]))
        return respuesta

    def resumen_partido(self, partido_id, seleccion=None, periodo=None):
        """Totales por selección, agregados en SQL.

        Los goles incluyen los `Own Goal For`; un tiro a puerta es gol o parada.
        Una parte que no se ha jugado deja `datos` vacío, no a cero.
        """
        self._comprobar_partido(partido_id)
        seleccion_id = self._seleccion_id(seleccion)
        evento = modelo.evento.c
        cambio = modelo.cambio_tactico.c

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
            "xg": func.sum(case((tiro, evento.xg), else_=0.0)),
            "pases": contar(pase),
            "pases_completados": contar(pase, evento.resultado.is_(None)),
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

        # StatsBomb repite el evento en una fila por jugador.
        cambios = (
            select(
                cambio.seleccion_id,
                func.count(distinct(cambio.evento_id)).label("cambios"),
            )
            .where(filtro(cambio))
            .group_by(cambio.seleccion_id)
        )
        por_seleccion = {
            fila["seleccion_id"]: fila["cambios"] for fila in self._filas(cambios)
        }
        for fila in datos:
            fila["xg"] = round(float(fila["xg"]), 2)
            fila["cambios_de_sistema"] = por_seleccion.get(fila["seleccion_id"], 0)
            fila["cambios_de_sistema_partido"] = sum(por_seleccion.values())
        return _respuesta(
            datos,
            modelo.evento,
            modelo.cambio_tactico,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            periodo=periodo,
        )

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

    def xt_jugadores(self, partido_id, seleccion=None, limite=MAX_JUGADORES):
        """xT de cada jugador en un partido, de más a menos.

        La rejilla del xT se ajusta con los eventos de cada partido: solo se compara
        dentro del mismo partido.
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
        if seleccion_id is not None:
            consulta = consulta.where(tabla.c.seleccion_id == seleccion_id)
        datos = self._filas(consulta)
        respuesta = _respuesta(
            datos[:limite],
            tabla,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
            limite=limite,
        )
        respuesta["fuente"]["truncado"] = len(datos) > limite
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
        return _respuesta(
            self._filas(consulta),
            tabla,
            partido_id=partido_id,
            seleccion_id=seleccion_id,
        )

    def estilo_juego(self, seleccion):
        """Estilo de juego de una selección en todo el torneo.

        `datos` trae su `grupo`, la `etiqueta`, los rasgos (medias por partido) y
        `similares`: las otras selecciones del mismo grupo. Vacío si no se han
        calculado los estilos.
        """
        seleccion_id = self._seleccion_id(seleccion)
        if seleccion_id is None:
            raise ValueError("estilo_juego necesita una selección")
        tabla = metricas.estilo_seleccion
        filas = self._filas(
            _con_seleccion(tabla).where(tabla.c.seleccion_id == seleccion_id)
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
                )
                .order_by(modelo.seleccion.c.nombre)
            )
            datos["similares"] = [fila["nombre"] for fila in companeras]
        return _respuesta(datos, tabla, seleccion_id=seleccion_id)

    def red_pases(self, partido_id, seleccion, dorsales=False):
        """`datos` tiene `nodos` (jugadores y posición media) y `aristas` (parejas).

        Con `dorsales`, cada nodo lleva el suyo (`None` si no fue titular). Lo pide el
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
            ).add_columns(titular.c.dorsal)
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
