"""Exportador estático: la API real, guardada como ficheros para una demo sin servidor.

`exportar` llama con el `TestClient` de FastAPI a cada endpoint GET de la API y guarda
la respuesta tal cual en ``destino/api/...``, con la misma ruta que el endpoint
(`/api/partidos/3943043/tiros` -> ``api/partidos/3943043/tiros.json``). No hay una
segunda implementación ni se recalcula ninguna cifra: el estático es lo que responde la API.

Formato de lo exportado (lo lee el cliente estático de la app):

- ``api/**/*.json``: el cuerpo JSON del endpoint, byte a byte.
- ``api/torneos.json``: la lista de torneos. La Euro va en las rutas de siempre; cada
  torneo más (ADR 0016) guarda su lista de partidos, el ranking y los goleadores en
  ``api/torneos/<origen>/{partidos,ranking,goleadores}.json`` (un fichero no lleva
  ``?torneo=``). Las demás rutas llevan el id del partido o el nombre de la selección.
- ``api/partidos/<id>/informe/datos.json``: el informe por secciones (JSON). Como el
  Markdown, solo se exporta si el informe ya está generado.
- ``api/.../informe.md`` y ``api/selecciones/<nombre>/{informe,rival}.md``: los informes
  son Markdown, no JSON; se guardan con su contenido tal cual.
- ``api/partidos/<id>/replay.json``: lista ordenada de ``{"evento": ..., "datos": ...}``
  con lo que emite `/replay` (eventos y alertas), más las ``explicacion`` verificadas
  que haya en la caché. Los eventos van con sus minutos y segundos: los tiempos de la
  reproducción los pone el cliente.
- ``api/partidos/<id>/foto-360/<evento_id>.json``: la foto 360 (ADR 0018) de los eventos con
  alerta y de los momentos clave de ``eval/momentos_clave/`` (un momento es un minuto y segundo
  de una selección: entran las fotos de los eventos de ese instante). Solo esas, para no inflar
  la demo; un evento sin foto no se exporta ni se anota como omitido. Los datos 360 son
  abiertos y se citan a StatsBomb. ``fotos-360?desde=&hasta=`` no se exporta: el estático no
  filtra.
- ``respuestas/<clave>.json`` y ``explicaciones/<clave>.json``: las cachés verificadas del
  Analista (la clave 0 es el torneo).
- ``manifiesto.json``: fecha, partidos, ficheros con su tamaño, tamaño total, fuente y
  lo omitido.

Los endpoints POST de «Mi partido» (`/api/mi-partido` y `/api/mi-partido/comprobar`) no se
exportan: el estático no procesa ficheros. Su cliente lo dice con un aviso (`AVISO_SIN_SUBIDA`).

`/api/salud` tampoco se exporta (decisión de T261225-sdah): informa de si la base está al día,
y una demo sin servidor ni base no tiene nada que vigilar; un `{"estado": "ok"}` guardado sería
una afirmación falsa sobre un servicio que no existe. La app no la consulta.

El exportador nunca llama al modelo: un informe que no esté ya generado en ``informes/``
se omite y queda anotado en el manifiesto.
"""

import json
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient

from pizarra.api.app import CLAVE_TORNEO, RAIZ
from pizarra.api.proactivo import claves_alerta
from pizarra.torneos import EURO_2024, TORNEOS

FUENTE = "StatsBomb Open Data"
VELOCIDAD_REPLAY = 1000  # la máxima de la API: el cliente aplica los tiempos

registro = logging.getLogger(__name__)


def _compacto(datos):
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _guardar(ruta, contenido):
    """Escribe `contenido` (bytes) de una vez: nadie puede leer un fichero a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=ruta.parent, suffix=".tmp", delete=False) as f:
        temporal = Path(f.name)
        f.write(contenido)
    temporal.replace(ruta)


def _mensajes(texto):
    """Pares (nombre, datos) de un texto de Server-Sent Events."""
    salida = []
    for bloque in texto.strip().split("\n\n"):
        if not bloque.strip():
            continue
        nombre, contenido = bloque.split("\n", 1)
        salida.append(
            (
                nombre.removeprefix("event: "),
                json.loads(contenido.removeprefix("data: ")),
            )
        )
    return salida


def _leer_json(ruta):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        registro.warning("No se puede leer %s; se ignora", ruta)
        return {}


def _verificadas(ruta):
    """Lo verificado de un fichero de caché (`{clave: respuesta}`)."""
    return {
        clave: respuesta
        for clave, respuesta in _leer_json(ruta).items()
        if isinstance(respuesta, dict) and respuesta.get("verificada") is True
    }


class _Exportacion:
    def __init__(self, app, destino, informes):
        self.cliente = TestClient(app)
        self.destino = Path(destino)
        self.informes = Path(informes)
        self.ficheros = {}  # ruta relativa -> tamaño
        self.omitidos = []

    def escribir(self, relativa, contenido):
        _guardar(self.destino / relativa, contenido)
        self.ficheros[Path(relativa).as_posix()] = len(contenido)

    def omitir(self, que, motivo):
        registro.warning("Se omite %s: %s", que, motivo)
        self.omitidos.append({"ruta": que, "motivo": motivo})

    def traer(self, ruta, markdown=False, generado=None, relativa=None):
        """Guarda la respuesta del GET `ruta` tal cual; devuelve el cuerpo JSON o `None`.

        `generado`: el fichero de `informes/` que debe existir para pedirlo. Sin él, la
        API llamaría al modelo para escribir el informe, y el exportador nunca lo hace.
        `relativa`: dónde guardarla si no es la ruta del endpoint (los `?torneo=`).
        """
        if generado is not None and not Path(generado).is_file():
            self.omitir(ruta, "informe sin generar")
            return None
        respuesta = self.cliente.get(quote(ruta, safe="/?=&"))
        if respuesta.status_code != 200:
            self.omitir(ruta, f"la API responde {respuesta.status_code}")
            return None
        if relativa is None:
            relativa = ruta.lstrip("/") + (".md" if markdown else ".json")
        self.escribir(relativa, respuesta.content)
        return None if markdown else respuesta.json()

    def alineacion(self, app, partido_id, seleccion):
        """Ids de titulares y suplentes que entraron de `seleccion` en el partido.

        Incluye, por tanto, a los goleadores del torneo que jugaron este partido: su página
        es `/partido/<id>/jugador/<jid>`, así que solo existe en los partidos donde jugaron.
        """
        try:
            filas = app.state.gold().alineaciones(partido_id, seleccion)["datos"]
        except Exception as error:  # noqa: BLE001 - un fallo no debe tumbar la exportación
            self.omitir(f"alineaciones de {seleccion} en {partido_id}", str(error))
            return set()
        return {
            fila["jugador_id"]
            for grupo in ("titulares", "suplentes")
            for fila in filas[grupo]
            if fila.get("jugador_id") is not None
        }

    def foto(self, partido_id, evento_id):
        """Guarda la foto 360 de un evento si la tiene; sin foto no es un fallo."""
        ruta = f"/api/partidos/{partido_id}/foto-360/{evento_id}"
        respuesta = self.cliente.get(quote(ruta, safe="/"))
        if respuesta.status_code == 404:
            return
        if respuesta.status_code != 200:
            self.omitir(ruta, f"la API responde {respuesta.status_code}")
            return
        self.escribir(ruta.lstrip("/") + ".json", respuesta.content)

    def fotos_de_alertas(self, partido_id, alertas):
        """Fotos de los eventos de las alertas (`evento_id` y `evento_ids`)."""
        ids = set()
        for alerta in alertas:
            datos = alerta.get("datos") or {}
            if datos.get("evento_id"):
                ids.add(datos["evento_id"])
            ids.update(datos.get("evento_ids") or [])
        for evento_id in sorted(ids):
            self.foto(partido_id, evento_id)

    def fotos_de_momentos(self, partido_id, momentos):
        """Fotos de los eventos que ocurren en el minuto y segundo de cada momento clave."""
        for momento in momentos:
            minuto = momento["minuto"]
            ruta = f"/api/partidos/{partido_id}/fotos-360?desde={minuto}&hasta={minuto}"
            respuesta = self.cliente.get(ruta)
            if respuesta.status_code != 200:
                continue
            for evento in respuesta.json()["datos"]:
                if (
                    evento["segundo"] == momento["segundo"]
                    and evento["seleccion"] == momento["seleccion"]
                ):
                    self.foto(partido_id, evento["evento_id"])

    def replay(self, partido_id):
        ruta = f"/api/partidos/{partido_id}/replay?velocidad={VELOCIDAD_REPLAY}"
        respuesta = self.cliente.get(ruta)
        if respuesta.status_code != 200:
            self.omitir(ruta, f"la API responde {respuesta.status_code}")
            return
        mensajes = [
            {"evento": nombre, "datos": datos}
            for nombre, datos in _mensajes(respuesta.text)
        ]
        self.fotos_de_alertas(
            partido_id, [m["datos"] for m in mensajes if m["evento"] == "alerta"]
        )
        explicaciones = _verificadas(self.informes / "explicaciones" / f"{partido_id}.json")
        if explicaciones:
            extra = []
            for posicion, mensaje in enumerate(mensajes):
                if mensaje["evento"] != "alerta":
                    continue
                datos = mensaje["datos"]
                clave = next(
                    (c for c in claves_alerta(_Alerta(datos)) if c in explicaciones), None
                )
                if clave is not None:
                    pedida = {
                        c: datos.get(c) for c in ("minuto", "segundo", "tipo", "seleccion", "periodo")
                    }
                    extra.append(
                        (
                            posicion,
                            {
                                "evento": "explicacion",
                                "datos": {"alerta": pedida, "respuesta": explicaciones[clave]},
                            },
                        )
                    )
            # Cada explicación va justo detrás de su alerta.
            for desplazamiento, (posicion, mensaje) in enumerate(extra):
                mensajes.insert(posicion + 1 + desplazamiento, mensaje)
        self.escribir(
            f"api/partidos/{partido_id}/replay.json", _compacto(mensajes)
        )

    def caches(self, claves):
        for carpeta in ("respuestas", "explicaciones"):
            origen = self.informes / carpeta
            if not origen.is_dir():
                continue
            for fichero in sorted(origen.glob("*.json")):
                if not fichero.stem.isdigit() or int(fichero.stem) not in claves:
                    continue
                verificadas = _verificadas(fichero)
                if verificadas:
                    self.escribir(f"{carpeta}/{fichero.name}", _compacto(verificadas))


class _Alerta:
    """Lo mínimo de una alerta que necesita `clave_alerta`."""

    def __init__(self, datos):
        self.minuto = datos["minuto"]
        self.segundo = datos["segundo"]
        self.tipo = datos["tipo"]
        self.seleccion = datos["seleccion"]
        self.periodo = datos.get("periodo")


def exportar(
    app,
    destino,
    partidos=None,
    informes=RAIZ / "informes",
    momentos=RAIZ / "eval" / "momentos_clave",
):
    """Exporta la API de `app` a `destino`. `partidos`: ids a exportar (todos si es `None`).
    `momentos`: carpeta de los momentos clave, de los que se exportan las fotos 360.

    Devuelve el manifiesto, que también queda en ``destino/manifiesto.json``.
    """
    exportacion = _Exportacion(app, destino, informes)
    lista = exportacion.traer("/api/partidos")
    if lista is None:
        raise RuntimeError("La API no lista los partidos: ¿está configurada la base de datos?")
    exportacion.traer("/api/torneos")
    existentes = {fila["id"] for fila in lista["datos"]}
    # La Euro va en las rutas de siempre; cada torneo más, en `api/torneos/<origen>/...`
    # (un fichero no puede llevar `?torneo=`). El resto de rutas llevan el id del partido
    # o el nombre de la selección, que no se repiten entre torneos.
    # Selección -> origen, para su estilo. Las de la Euro, de la Euro aunque jueguen otro.
    torneo_de = {
        nombre: EURO_2024.origen
        for fila in lista["datos"]
        for nombre in (fila["local"], fila["visitante"])
    }
    for torneo in TORNEOS:
        if torneo.origen == EURO_2024.origen:
            continue
        carpeta = f"api/torneos/{torneo.origen}"
        consulta = f"?torneo={torneo.origen}"
        de_torneo = exportacion.traer(
            f"/api/partidos{consulta}", relativa=f"{carpeta}/partidos.json"
        )
        exportacion.traer(
            f"/api/torneo/ranking{consulta}", relativa=f"{carpeta}/ranking.json"
        )
        exportacion.traer(
            f"/api/torneo/goleadores{consulta}", relativa=f"{carpeta}/goleadores.json"
        )
        for fila in (de_torneo or {}).get("datos", []):
            existentes.add(fila["id"])
            # Una selección de varios torneos (Argentina: Copa y Mundial) se queda con el primero.
            for nombre in (fila["local"], fila["visitante"]):
                torneo_de.setdefault(nombre, torneo.origen)
    if partidos is None:
        ids = sorted(existentes)
    else:
        ids = sorted(set(partidos))
        desconocidos = [i for i in ids if i not in existentes]
        if desconocidos:
            raise ValueError(f"No existen los partidos {desconocidos}")

    exportacion.traer("/api/torneo/ranking")
    exportacion.traer("/api/torneo/goleadores")

    selecciones = {}  # nombre -> id
    for partido_id in ids:
        base = f"/api/partidos/{partido_id}"
        detalle = exportacion.traer(base)
        if detalle is None:
            continue
        exportacion.traer(f"{base}/metricas")
        exportacion.traer(f"{base}/tiros")
        exportacion.traer(f"{base}/xt-jugadores")
        exportacion.traer(f"{base}/xt-zonas")
        exportacion.traer(f"{base}/tactica")
        exportacion.traer(f"{base}/rivales-superados")
        exportacion.traer(f"{base}/presion-al-recibir")
        exportacion.traer(
            f"{base}/informe",
            markdown=True,
            generado=exportacion.informes / f"{partido_id}.md",
        )
        # Nunca llama al modelo: sin el .md sale con las cifras y el texto vacío.
        exportacion.traer(f"{base}/informe/datos")
        jugadores = set()
        for lado in ("local", "visitante"):
            nombre = detalle["datos"][lado]
            selecciones[nombre] = detalle["datos"][f"{lado}_id"]
            red = exportacion.traer(f"{base}/red-pases/{nombre}")
            if red:
                jugadores.update(nodo["jugador_id"] for nodo in red["datos"]["nodos"])
            # Quien juega sin completar pases (o los goleadores) también tiene enlace.
            jugadores.update(exportacion.alineacion(app, partido_id, nombre))
        for jugador_id in sorted(jugadores):
            exportacion.traer(f"{base}/jugadores/{jugador_id}")
        exportacion.replay(partido_id)
        fichero = Path(momentos) / f"{partido_id}.json"
        if fichero.is_file():
            exportacion.fotos_de_momentos(
                partido_id, _leer_json(fichero).get("momentos", [])
            )

    for nombre, ident in sorted(selecciones.items()):
        base = f"/api/selecciones/{nombre}"
        origen = torneo_de.get(nombre, EURO_2024.origen)
        consulta = "" if origen == EURO_2024.origen else f"?torneo={origen}"
        for ruta, carpeta in (("informe", "selecciones"), ("rival", "rivales")):
            exportacion.traer(
                f"{base}/{ruta}{consulta}",
                markdown=True,
                generado=exportacion.informes / carpeta / f"{ident}.md",
                relativa=f"api/selecciones/{nombre}/{ruta}.md",
            )
        exportacion.traer(
            f"{base}/estilo{consulta}", relativa=f"api/selecciones/{nombre}/estilo.json"
        )

    exportacion.caches({CLAVE_TORNEO, *ids})

    manifiesto = {
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fuente": FUENTE,
        "partidos": len(ids),
        "partidos_ids": ids,
        "ficheros": dict(sorted(exportacion.ficheros.items())),
        "omitidos": exportacion.omitidos,
    }
    manifiesto["tamano_total"] = sum(manifiesto["ficheros"].values())
    _guardar(Path(destino) / "manifiesto.json", _compacto(manifiesto))
    return manifiesto
