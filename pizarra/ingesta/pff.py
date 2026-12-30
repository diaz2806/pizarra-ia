"""Seguimiento de PFF FC del Mundial 2022 (ADR 0020): lectura y paso a Gold.

PFF da, por partido, `{id}.jsonl.bz2` (un fotograma por línea, a 29,97 por segundo),
su `metadata` y sus `rosters`. Las posiciones van en metros, con el origen en el centro
del campo y la `y` hacia arriba. Aquí se pasan a las coordenadas de StatsBomb (120 × 80),
cada selección en las suyas (ataca hacia x = 120), y se toma uno de cada `CADA` fotogramas.
"""

import bz2
import json
import unicodedata
from pathlib import Path

from sqlalchemy import delete, insert, select

from pizarra.gold import modelo

# Uno de cada 6 fotogramas de PFF (29,97 por segundo): unos 5 por segundo.
CADA = 6
LARGO_PFF, ANCHO_PFF = 105.0, 68.0
LARGO, ANCHO = 120.0, 80.0

# Nombres de PFF que StatsBomb escribe de otra forma.
ALIAS = {
    "korea republic": "south korea",
    "usa": "united states",
    "ir iran": "iran",
}


def _normal(nombre):
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    nombre = sin_tildes.casefold().strip()
    return ALIAS.get(nombre, nombre)


def _abrir(ruta):
    ruta = Path(ruta)
    if ruta.suffix == ".bz2":
        return bz2.open(ruta, "rt", encoding="utf-8")
    return open(ruta, encoding="utf-8")


def leer_metadata(ruta):
    """El partido de un `metadata` de PFF (una lista de uno o el diccionario)."""
    with _abrir(ruta) as fichero:
        datos = json.load(fichero)
    if isinstance(datos, list):
        datos = datos[0]
    return {
        "id": int(datos["id"]),
        "fecha": str(datos["date"])[:10],
        "local": datos["homeTeam"]["name"],
        "local_id": str(datos["homeTeam"]["id"]),
        "visitante": datos["awayTeam"]["name"],
        "visitante_id": str(datos["awayTeam"]["id"]),
        "local_empieza_izquierda": bool(datos["homeTeamStartLeft"]),
        "local_empieza_izquierda_prorroga": datos.get("homeTeamStartLeftExtraTime"),
    }


def leer_rosters(ruta):
    """`[{equipo_id, dorsal, nombre, portero}]` de un `rosters` de PFF."""
    with _abrir(ruta) as fichero:
        datos = json.load(fichero)
    return [
        {
            "equipo_id": str(fila["team"]["id"]),
            "dorsal": int(fila["shirtNumber"]),
            "nombre": fila["player"]["nickname"],
            "portero": fila.get("positionGroupType") == "GK",
        }
        for fila in datos
    ]


def local_ataca_derecha(meta, periodo):
    """Si el local de PFF ataca hacia +x (la derecha) en `periodo`.

    Empezar a la izquierda es atacar hacia la derecha. En la segunda parte se cambia de
    campo; en la prórroga manda `homeTeamStartLeftExtraTime` (si falta, como en la primera
    parte) y en su segunda parte se cambia otra vez.
    """
    if periodo in (1, 2):
        inicio = meta["local_empieza_izquierda"]
        return inicio if periodo == 1 else not inicio
    prorroga = meta["local_empieza_izquierda_prorroga"]
    inicio = meta["local_empieza_izquierda"] if prorroga is None else bool(prorroga)
    return inicio if periodo == 3 else not inicio


def a_statsbomb(x, y, ataca_derecha):
    """De metros de PFF a 120 × 80 de StatsBomb, para quien ataca hacia `ataca_derecha`.

    StatsBomb tiene el origen en la esquina y la `y` hacia abajo, atacando hacia x = 120.
    """
    if not ataca_derecha:
        x, y = -x, -y
    return (
        round((x + LARGO_PFF / 2) * LARGO / LARGO_PFF, 2),
        round((ANCHO_PFF / 2 - y) * ANCHO / ANCHO_PFF, 2),
    )


def _jugadores(fotograma, clave):
    suavizados = fotograma.get(f"{clave}Smoothed")
    return suavizados if suavizados else fotograma.get(clave) or []


def _balon(fotograma):
    balones = fotograma.get("ballsSmoothed") or fotograma.get("balls") or []
    if isinstance(balones, dict):
        balones = [balones]
    balones = [b for b in balones if b and b.get("x") is not None]
    return balones[0] if balones else None


def fotogramas(lineas, cada=CADA):
    """Uno de cada `cada` fotogramas de las líneas de un `.jsonl` de PFF (el primero, sí).

    Solo se lee el JSON de los que se quedan. Se saltan las líneas vacías y los
    fotogramas sin periodo (antes del saque o en el descanso).
    """
    for i, linea in enumerate(lineas):
        if i % cada or not linea.strip():
            continue
        fotograma = json.loads(linea)
        if fotograma.get("period") is None:
            continue
        yield fotograma


def filas_de_seguimiento(meta, partido_id, lista_fotogramas, invertido=False):
    """Las filas de `gold.seguimiento` de un partido.

    `invertido`: el local de PFF es el visitante de StatsBomb. Cada selección va en sus
    coordenadas y el balón en las del local de StatsBomb.
    """
    filas = []
    for fotograma in lista_fotogramas:
        periodo = int(fotograma["period"])
        derecha_pff_local = local_ataca_derecha(meta, periodo)

        def posiciones(clave, ataca_derecha):
            return [
                [int(j["jerseyNum"]), *a_statsbomb(j["x"], j["y"], ataca_derecha)]
                for j in _jugadores(fotograma, clave)
                if j.get("x") is not None and str(j.get("jerseyNum", "")).isdigit()
            ]

        casa = posiciones("homePlayers", derecha_pff_local)
        fuera = posiciones("awayPlayers", not derecha_pff_local)
        local, visitante = (fuera, casa) if invertido else (casa, fuera)
        derecha_local = (not derecha_pff_local) if invertido else derecha_pff_local
        balon = _balon(fotograma)
        bx, by = a_statsbomb(balon["x"], balon["y"], derecha_local) if balon else (None, None)
        filas.append(
            {
                "partido_id": partido_id,
                "t": round(float(fotograma["periodGameClockTime"]), 2),
                "periodo": periodo,
                "balon_x": bx,
                "balon_y": by,
                "local": local,
                "visitante": visitante,
            }
        )
    # Un mismo instante de un periodo puede repetirse: se queda el primero.
    vistos, unicas = set(), []
    for fila in filas:
        clave = (fila["periodo"], fila["t"])
        if clave not in vistos:
            vistos.add(clave)
            unicas.append(fila)
    return unicas


def partido_de_statsbomb(meta, partidos):
    """`(partido_id, invertido)` del partido de StatsBomb que es este de PFF.

    `partidos`: `[{id, fecha, local, visitante}]` de Gold. Cuadra la fecha y las dos
    selecciones; `invertido` si el local de PFF es el visitante de StatsBomb. `None` si
    no hay ninguno.
    """
    casa, fuera = _normal(meta["local"]), _normal(meta["visitante"])
    for partido in partidos:
        if str(partido["fecha"])[:10] != meta["fecha"]:
            continue
        local, visitante = _normal(partido["local"]), _normal(partido["visitante"])
        if (local, visitante) == (casa, fuera):
            return partido["id"], False
        if (local, visitante) == (fuera, casa):
            return partido["id"], True
    return None


def _mismo_jugador(nombre_pff, candidato):
    """Si el nombre de PFF («Lionel Messi») es el jugador de StatsBomb: su apodo igual, o
    todas sus palabras dentro del nombre completo («Lionel Andrés Messi Cuccittini»)."""
    pff = _normal(nombre_pff).split()
    if not pff:
        return False
    if candidato.get("apodo") and _normal(candidato["apodo"]).split() == pff:
        return True
    completo = set(_normal(candidato.get("nombre") or "").split())
    return set(pff) <= completo


def jugadores_de_seguimiento(meta, rosters, partido_id, ids_seleccion, invertido, alineacion=(), candidatos=()):
    """Las filas de `gold.seguimiento_jugador`.

    `ids_seleccion`: `(local_id, visitante_id)` de StatsBomb. `alineacion`:
    `[{seleccion_id, dorsal, jugador_id}]` de StatsBomb (el once), para poner su
    `jugador_id` por el dorsal. A los demás (los que entraron de cambio) se les busca por el
    nombre entre los `candidatos` (`[{seleccion_id, jugador_id, nombre, apodo}]`, los
    jugadores del partido en StatsBomb), solo si hay uno y solo uno que cuadre.
    """
    local_id, visitante_id = ids_seleccion
    casa_sb, fuera_sb = (visitante_id, local_id) if invertido else (local_id, visitante_id)
    de_equipo = {meta["local_id"]: casa_sb, meta["visitante_id"]: fuera_sb}
    por_dorsal = {(a["seleccion_id"], a["dorsal"]): a["jugador_id"] for a in alineacion}
    filas, vistos = [], set()
    for jugador in rosters:
        seleccion_id = de_equipo.get(jugador["equipo_id"])
        clave = (seleccion_id, jugador["dorsal"])
        if seleccion_id is None or clave in vistos:
            continue
        vistos.add(clave)
        jugador_id = por_dorsal.get(clave)
        if jugador_id is None:
            cuadran = [
                c["jugador_id"]
                for c in candidatos
                if c["seleccion_id"] == seleccion_id and _mismo_jugador(jugador["nombre"], c)
            ]
            jugador_id = cuadran[0] if len(set(cuadran)) == 1 else None
        filas.append(
            {
                "partido_id": partido_id,
                "seleccion_id": seleccion_id,
                "dorsal": jugador["dorsal"],
                "nombre": jugador["nombre"],
                "portero": jugador["portero"],
                "jugador_id": jugador_id,
            }
        )
    return filas


def guardar_seguimiento(engine, partido_id, filas, jugadores, lote=2000):
    """Sustituye el seguimiento de `partido_id` en Gold."""
    with engine.begin() as conexion:
        conexion.execute(delete(modelo.seguimiento).where(modelo.seguimiento.c.partido_id == partido_id))
        conexion.execute(
            delete(modelo.seguimiento_jugador).where(
                modelo.seguimiento_jugador.c.partido_id == partido_id
            )
        )
        for inicio in range(0, len(filas), lote):
            conexion.execute(insert(modelo.seguimiento), filas[inicio : inicio + lote])
        if jugadores:
            conexion.execute(insert(modelo.seguimiento_jugador), jugadores)


def leer_partido(tracking, cada=CADA):
    """Los fotogramas muestreados de un fichero de seguimiento (`.jsonl` o `.jsonl.bz2`)."""
    with _abrir(tracking) as fichero:
        return list(fotogramas(fichero, cada))


def _buscar(carpeta, nombres, partido):
    """El fichero de `partido` con alguno de los `nombres`: `nombre/{id}.json` o
    `{nombre}_{id}.json` (la carpeta de Gradient Sports se llama `roster`; la de kloppy,
    `rosters`)."""
    for nombre in nombres:
        for patron in (f"**/{nombre}/{partido}.json", f"**/{nombre}_{partido}.json"):
            encontrados = sorted(Path(carpeta).glob(patron))
            if encontrados:
                return encontrados[0]
    return None


def ficheros(carpeta):
    """`[(id, tracking, metadata, rosters)]` de los partidos de PFF que hay en `carpeta`.

    El seguimiento es `{id}.jsonl.bz2` (o `.jsonl`) en cualquier subcarpeta; su metadata y
    sus rosters, `metadata/{id}.json` y `rosters/{id}.json` o `roster/{id}.json` (o
    `metadata_{id}.json`…).
    Un partido sin alguno de los tres no sale.
    """
    vistos = {}
    for ruta in sorted(Path(carpeta).glob("**/*.jsonl*")):
        nombre = ruta.name.split(".")[0]
        if nombre.isdigit() and ruta.name.endswith((".jsonl", ".jsonl.bz2")):
            vistos.setdefault(int(nombre), ruta)
    salida = []
    for partido, tracking in sorted(vistos.items()):
        meta = _buscar(carpeta, ("metadata",), partido)
        rosters = _buscar(carpeta, ("rosters", "roster"), partido)
        if meta and rosters:
            salida.append((partido, tracking, meta, rosters))
    return salida


def cargar_carpeta(engine, carpeta, origen, aviso=print):
    """Carga en Gold el seguimiento de los partidos de `carpeta` que estén en `origen`.

    Devuelve los `partido_id` cargados. Avisa (con `aviso`) de los que no cuadran.
    """
    partido, seleccion = modelo.partido.c, modelo.seleccion
    local, visitante = seleccion.alias("l"), seleccion.alias("v")
    with engine.connect() as conexion:
        partidos = [
            dict(fila._mapping)
            for fila in conexion.execute(
                select(
                    partido.id,
                    partido.fecha,
                    partido.local_id,
                    partido.visitante_id,
                    local.c.nombre.label("local"),
                    visitante.c.nombre.label("visitante"),
                )
                .join_from(modelo.partido, local, partido.local_id == local.c.id)
                .join(visitante, partido.visitante_id == visitante.c.id)
                .where(partido.origen == origen)
            )
        ]
        alineacion = [
            dict(fila._mapping)
            for fila in conexion.execute(
                select(
                    modelo.alineacion.c.partido_id,
                    modelo.alineacion.c.seleccion_id,
                    modelo.alineacion.c.dorsal,
                    modelo.alineacion.c.jugador_id,
                )
            )
        ]
        # Quién jugó cada partido en StatsBomb (para los cambios, que no están en el once).
        evento, jugador = modelo.evento.c, modelo.jugador.c
        candidatos = [
            dict(fila._mapping)
            for fila in conexion.execute(
                select(
                    evento.partido_id,
                    evento.seleccion_id,
                    evento.jugador_id,
                    jugador.nombre,
                    jugador.apodo,
                )
                .distinct()
                .join_from(modelo.evento, modelo.jugador, evento.jugador_id == jugador.id)
                .where(evento.partido_id.in_([p["id"] for p in partidos]))
            )
        ]
    cargados = []
    for id_pff, tracking, ruta_meta, ruta_rosters in ficheros(carpeta):
        meta = leer_metadata(ruta_meta)
        cruce = partido_de_statsbomb(meta, partidos)
        if cruce is None:
            aviso(f"PFF {id_pff} ({meta['local']} - {meta['visitante']}, {meta['fecha']}): no está en Gold")
            continue
        partido_id, invertido = cruce
        fila = next(p for p in partidos if p["id"] == partido_id)
        filas = filas_de_seguimiento(meta, partido_id, leer_partido(tracking), invertido)
        jugadores = jugadores_de_seguimiento(
            meta,
            leer_rosters(ruta_rosters),
            partido_id,
            (fila["local_id"], fila["visitante_id"]),
            invertido,
            [a for a in alineacion if a["partido_id"] == partido_id],
            [c for c in candidatos if c["partido_id"] == partido_id],
        )
        guardar_seguimiento(engine, partido_id, filas, jugadores)
        aviso(f"PFF {id_pff} -> partido {partido_id}: {len(filas)} fotogramas")
        cargados.append(partido_id)
    return cargados
