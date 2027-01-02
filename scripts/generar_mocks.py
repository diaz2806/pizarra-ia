"""Genera los datos de ejemplo del frontend (`app/src/mocks/datos/`).

Salen de `tests/fixtures/` pasando por el mismo código que usará la API: pipeline,
`Consultas`, `ReplaySource`, `Observador`, `Analista` (con `LLMFalso`) e informe.
Sin red, sin base de datos real y sin LLM real. Datos de StatsBomb Open Data.

Uso: python scripts/generar_mocks.py
"""

import json
import shutil
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pandas as pd  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

from pizarra.agentes.analista import MAX_REESCRITURAS, Analista  # noqa: E402
from pizarra.agentes.informe import _numero, datos_informe, generar_informe  # noqa: E402
from pizarra.agentes.informe_seleccion import generar_informe_seleccion  # noqa: E402
from pizarra.agentes.llm import LLMFalso, LlamadaHerramienta, RespuestaLLM  # noqa: E402
from pizarra.agentes.observador import Observador, xt_de_eventos  # noqa: E402
from pizarra.agentes.rival import preparar_rival  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402
from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import pipeline  # noqa: E402
from pizarra.ingesta.bronze import ruta_bronze  # noqa: E402
from pizarra.ingesta import subida  # noqa: E402
from pizarra.ingesta.silver import partido_silver  # noqa: E402
from pizarra.metricas.calcular import cargar_estilos, cargar_rejilla  # noqa: E402
from pizarra.metricas.xt import rejilla_xt  # noqa: E402
from pizarra.replay.fuente import ReplaySource  # noqa: E402
from pizarra.selecciones import nombre_es  # noqa: E402

FINAL = 3943043
FIXTURES = RAIZ / "tests" / "fixtures"
DESTINO = RAIZ / "app" / "src" / "mocks" / "datos"

# Campo del replay -> columna de Silver.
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
}


def guardar(nombre, contenido):
    if not isinstance(contenido, str):
        contenido = json.dumps(contenido, ensure_ascii=False, separators=(",", ":"))
    (DESTINO / nombre).write_text(contenido + "\n", encoding="utf-8", newline="\n")


def lista_partidos(consultas):
    """Los 51 partidos con la forma de `Consultas.listar_partidos`.

    En la base temporal solo se cargan los eventos de la final, así que los demás
    partidos se toman de la lista del fixture.
    """
    crudos = json.loads(
        (FIXTURES / "partidos_55_282.json").read_text(encoding="utf-8")
    )
    filas = []
    for crudo in crudos:
        [fila] = partido_silver(crudos, crudo["match_id"]).to_dict("records")
        filas.append(
            {
                "id": fila["match_id"],
                "fecha": str(fila["match_date"])[:10],
                "fase": fila["competition_stage"],
                "local_id": fila["home_team_id"],
                "visitante_id": fila["away_team_id"],
                "goles_local": fila["home_score"],
                "goles_visitante": fila["away_score"],
                "local": fila["home_team"],
                "visitante": fila["away_team"],
            }
        )
    filas.sort(key=lambda fila: (fila["fecha"], fila["id"]))
    return {"datos": filas, "fuente": consultas.listar_partidos()["fuente"]}


ID_SUBIDO = 2_000_000_001  # el primero de los identificadores de los partidos subidos (ADR 0010)


def lista_subidos(partidos):
    """Un partido subido de ejemplo para «Mi partido»: la final, con otro id y `origen`.

    Así, en el modo de ejemplo, abrirlo enseña las pantallas de la final.
    """
    [final] = [fila for fila in partidos["datos"] if fila["id"] == FINAL]
    subido = {**final, "id": ID_SUBIDO, "origen": "subido"}
    return {
        "datos": [subido],
        "fuente": {"tabla": "gold.partido", "filtros": {"origen": "subido"}},
    }


ID_SUBIDO_CLUB = ID_SUBIDO + 1
# Dos clubes inventados (ni la Euro ni logos reales): prueban un partido subido con equipos que
# no están en `estilos/selecciones` (T1303).
CLUB_LOCAL = "Deportivo Aurora"
CLUB_VISITANTE = "Racing Marea"


def subido_con_clubes(partidos):
    """El partido subido de ejemplo con equipos desconocidos: la final con otro id y otros nombres.

    No va en la lista de subidos (la demo de «Mi partido» sigue con uno): se abre por su id.
    El cliente de ejemplo cambia España e Inglaterra por estos nombres en el resto de datos.
    """
    [final] = [fila for fila in partidos["datos"] if fila["id"] == FINAL]
    subido = {
        **final,
        "id": ID_SUBIDO_CLUB,
        "origen": "subido",
        "local": CLUB_LOCAL,
        "visitante": CLUB_VISITANTE,
        "fase": "Liga",
    }
    return {"datos": subido, "fuente": {"tabla": "gold.partido", "filtros": {"id": ID_SUBIDO_CLUB}}}


ID_CON_TANDA = ID_SUBIDO + 3


def partido_con_tanda(partidos):
    """Un partido de ejemplo que se decide en los penaltis (T2601): la final, con otro id.

    La fixture no trae ningún partido con tanda, así que se parte de la final con 1–1 en el
    juego y una tanda de 4–5, la forma de `Consultas.partido` con penaltis. Se abre por su id
    y enseña las pantallas de la final.
    """
    [final] = [fila for fila in partidos["datos"] if fila["id"] == FINAL]
    return {
        "datos": {
            **final,
            "id": ID_CON_TANDA,
            "fase": "Quarter-finals",
            "goles_local": 1,
            "goles_visitante": 1,
            "penaltis_local": 4,
            "penaltis_visitante": 5,
        },
        "fuente": {
            "tabla": "gold.partido, gold.evento",
            "filtros": {"id": ID_CON_TANDA},
        },
    }


ID_SUBIDO_WYSCOUT = ID_SUBIDO + 2


def xg_propio_de_ejemplo(tiros):
    """Los tiros de la final con un `xg_propio` de ejemplo (ADR 0017).

    El Gold de ejemplo no tiene modelo entrenado (`scripts/entrenar_xg.py` necesita
    descargar cuatro torneos), así que en los datos de ejemplo el xG propio se inventa a
    partir del de StatsBomb: lo justo para que el interruptor «xG StatsBomb | xG propio» y
    las notas de la app salgan en las capturas. No es el modelo de verdad.
    """
    copia = json.loads(json.dumps(tiros))
    for tiro in copia["datos"]:
        if tiro.get("xg") is not None:
            tiro["xg_propio"] = round(min(0.95, tiro["xg"] * 0.85 + 0.02), 2)
    return copia


def subido_sin_xg(partidos, metricas, tiros=None):
    """Un partido subido de Wyscout de ejemplo (T1402): la final, con otro id y sin xG.

    Wyscout no trae xG, así que `resumen_partido` lo manda como `null` (no 0). Aquí se
    parte de las métricas de la final y se quita el xG, que es lo que haría Gold con un
    partido cuyos tiros no lo tienen. Se abre por su id, no sale en la lista de subidos.
    """
    [final] = [fila for fila in partidos["datos"] if fila["id"] == FINAL]
    partido = {
        "datos": {**final, "id": ID_SUBIDO_WYSCOUT, "origen": "subido", "fase": "Liga"},
        "fuente": {"tabla": "gold.partido", "filtros": {"id": ID_SUBIDO_WYSCOUT}},
    }
    sin_xg = json.loads(json.dumps(metricas))
    for fila in sin_xg["resumen"]["datos"]:
        fila["xg"] = None
    for fila in sin_xg["tramos"]["datos"]:
        fila["xg"] = None
    resultado = {"partido": partido, "metricas": sin_xg}
    if tiros is not None:
        # Como llegarían de la API: sin xG de StatsBomb y con el propio (`fuente_xg`).
        sin_statsbomb = json.loads(json.dumps(tiros))
        for tiro in sin_statsbomb["datos"]:
            tiro["xg"] = None
            tiro["fuente_xg"] = "propio" if tiro.get("xg_propio") is not None else None
        resultado["tiros"] = sin_statsbomb
    return resultado


def jugadores(consultas):
    """`Consultas.jugador_en_partido` de cada titular y suplente de la final, por id."""
    ids = []
    for seleccion in ("Spain", "England"):
        datos = consultas.alineaciones(FINAL, seleccion)["datos"]
        ids += [f["jugador_id"] for f in datos["titulares"] + datos["suplentes"]]
    return {str(i): consultas.jugador_en_partido(FINAL, i) for i in sorted(set(ids))}


def replay(base):
    """Mensajes del replay en el orden en que los emitiría la API."""
    eventos = pd.read_pickle(Path(base) / "silver" / "eventos" / f"{FINAL}.pkl")
    # Sin Gold no hay `gold.xt_rejilla`: el xT de cada acción sale de una rejilla
    # entrenada con la propia final, como en los tests. Así el mock trae las alertas
    # `amenaza_sostenida` sin editarlo a mano.
    observador = Observador(xt_por_evento=xt_de_eventos(eventos))
    mensajes, alertas = [], []
    for evento in ReplaySource(eventos, velocidad=1, dormir=lambda _: None):
        datos = {campo: evento.get(columna) for campo, columna in CAMPOS_EVENTO.items()}
        # Como la API: el *outcome* o, en faltas y conductas, la tarjeta.
        datos["resultado"] = (
            evento.get("shot_outcome")
            or evento.get("pass_outcome")
            or evento.get("foul_committed_card")
            or evento.get("bad_behaviour_card")
        )
        mensajes.append({"evento": "evento", "datos": datos})
        for alerta in observador.procesar(evento):
            alertas.append(alerta)
            mensajes.append({"evento": "alerta", "datos": asdict(alerta)})
    return mensajes, alertas


def ejemplo_como_funciona(consultas):
    """La pregunta de «Cómo funciona» (T1101): una llamada real a `metricas_partido` y
    una respuesta cuyas cifras comprueba el Crítico contra esa consulta."""
    pregunta = "¿Quién presionó más en la final?"
    herramienta = "metricas_partido"
    llm = LLMFalso(
        [
            RespuestaLLM(
                llamadas=[LlamadaHerramienta("1", herramienta, {"partido_id": FINAL})]
            ),
            "España presionó más: su PPDA fue 5,7 frente a 9,7 de Inglaterra.",
        ]
    )
    respuesta = Analista(llm, consultas).responder(pregunta, FINAL)
    assert respuesta.verificada and respuesta.veredicto.cifras_respaldadas
    return {
        "pregunta": pregunta,
        "herramienta": herramienta,
        "respuesta": asdict(respuesta),
    }


def _frase_alerta(alerta):
    """El guion del Analista para una alerta, según su tipo (T2701).

    Solo usa cifras de la propia alerta (el Crítico las comprueba contra ella) y los
    tipos que el replay de ejemplo no trae van sin cifras, porque no se pueden verificar.
    """
    d = alerta.datos
    quien = nombre_es(alerta.seleccion)
    if alerta.tipo == "gol":
        return (
            f"Gol de {quien} en el minuto {alerta.minuto}: lo marca {d['jugador']} con un "
            f"tiro de xG {_numero(d['xg'], 2)}. Es una ocasión de las que se convierten "
            "poco, así que el mérito está en el remate más que en la jugada previa."
        )
    if alerta.tipo == "amenaza_sostenida":
        return (
            f"{quien} sostiene la amenaza: suma un xT de {_numero(d['xt'], 2)} en "
            f"{d['acciones']} acciones entre los minutos {d['desde_minuto']} y "
            f"{d['hasta_minuto']}. Está instalada cerca del área rival y encadena "
            "jugadas peligrosas sin soltar la posesión."
        )
    if alerta.tipo == "cambio_dominio":
        return (
            f"{quien} se hace con el dominio: su field tilt pasa de "
            f"{_numero(d['field_tilt_anterior'], 0)} a {_numero(d['field_tilt'], 0)}, con "
            f"{d['pases_ultimo_tercio']} de sus {d['pases_ultimo_tercio_total']} pases en "
            "el último tercio. Junta el juego arriba y empuja al rival hacia su área."
        )
    if alerta.tipo == "racha_tiros":
        return (
            f"{quien} encadena {d['tiros']} tiros en {d['segundos']} segundos. Es una racha "
            "de presión sobre la portería rival: el partido se juega cerca de su área."
        )
    if alerta.tipo == "cambio_sistema":
        return (
            f"{quien} cambia de dibujo y pasa a un {d['formacion']}. Busca reorganizar a "
            "sus jugadores para cambiar el ritmo del partido."
        )
    if alerta.tipo == "penalti":
        return f"Penalti para {quien}: una ocasión clara que cambia el partido."
    if alerta.tipo == "ocasion":
        return f"Ocasión de {quien}: llega con ventaja al remate y obliga a defender atrás."
    if alerta.tipo == "expulsion":
        return f"Expulsión en {quien}: se queda con uno menos y tendrá que defender más bajo."
    raise AssertionError(f"Sin guion para la alerta {alerta.tipo}")


def explicaciones(consultas, alertas):
    """Una explicación del Analista por alerta del replay, con el guion de su tipo (T2701).

    La clave es `tipo@minuto:segundo`. El Crítico tiene que darlas por verificadas.
    """
    resultado = {}
    for alerta in alertas:
        guion = _frase_alerta(alerta)
        # Repetido por si el Crítico lo rechaza: así falla el `assert` con su veredicto.
        llm = LLMFalso([guion] * (MAX_REESCRITURAS + 1))
        respuesta = Analista(llm, consultas).explicar(alerta, FINAL)
        assert respuesta.verificada, (alerta.tipo, respuesta.veredicto)
        clave = f"{alerta.tipo}@{alerta.minuto}:{alerta.segundo}"
        resultado[clave] = asdict(respuesta)
    return resultado


def _pregunta_con_guion(consultas, pregunta, herramienta, texto, argumentos=None):
    """Una pregunta propuesta: una llamada real a la herramienta y un texto con sus cifras."""
    llm = LLMFalso(
        [
            RespuestaLLM(
                llamadas=[
                    LlamadaHerramienta(
                        "1", herramienta, {"partido_id": FINAL, **(argumentos or {})}
                    )
                ]
            ),
            texto,
        ]
    )
    respuesta = Analista(llm, consultas).responder(pregunta, FINAL)
    assert respuesta.verificada and not respuesta.veredicto.cifras_sin_respaldo, (
        pregunta,
        respuesta.veredicto,
    )
    return asdict(respuesta)


def preguntas_propuestas(consultas):
    """Las preguntas propuestas del chat (`Pregunta/propuestas.json`) con su guion (T2701).

    Las cifras salen de lo que devuelven las herramientas, no están escritas a mano.
    """
    propuestas = json.loads(
        (RAIZ / "app" / "src" / "componentes" / "Pregunta" / "propuestas.json").read_text(
            encoding="utf-8"
        )
    )
    resumen = {f["seleccion"]: f for f in consultas.resumen_partido(FINAL)["datos"]}
    esp, ing = resumen["Spain"], resumen["England"]
    ppda = {f["seleccion"]: f["ppda"] for f in consultas.metricas_partido(FINAL)["datos"]}
    tramos = {
        (f["tramo"], f["seleccion"]): f for f in consultas.metricas_tramos(FINAL)["datos"]
    }
    ultimo = {s: tramos[("75-90+", s)] for s in SELECCIONES}
    descanso = {s: tramos[("45-60", s)] for s in SELECCIONES}
    assert esp["tiros"] > ing["tiros"] and ppda["Spain"] < ppda["England"]
    assert ultimo["Spain"]["field_tilt"] > ultimo["England"]["field_tilt"]
    assert descanso["England"]["tiros"] == 0 < descanso["Spain"]["tiros"]
    guiones = {
        "¿Cómo llegaron los goles?": (
            "resumen_partido",
            f"España marcó {esp['goles']} goles y Inglaterra {ing['goles']}. España llegó "
            f"con {esp['tiros']} tiros y un xG de {_numero(esp['xg'], 2)}; Inglaterra, con "
            f"{ing['tiros']} tiros y un xG de {_numero(ing['xg'], 2)}. El resultado "
            "premia a quien generó las ocasiones más claras.",
        ),
        "¿Cómo presionó cada selección?": (
            "metricas_partido",
            f"España presionó más: su PPDA fue {_numero(ppda['Spain'], 1)} frente a "
            f"{_numero(ppda['England'], 1)} de Inglaterra. Cuanto menor es el PPDA, "
            "menos pases deja hacer al rival antes de intervenir.",
        ),
        "¿Quién dominó el último tramo?": (
            "metricas_tramos",
            f"España dominó el último tramo: su field tilt fue "
            f"{_numero(ultimo['Spain']['field_tilt'], 1)} frente a "
            f"{_numero(ultimo['England']['field_tilt'], 1)} de Inglaterra, que aun así "
            f"tiró {ultimo['England']['tiros']} veces por {ultimo['Spain']['tiros']} de "
            "España.",
        ),
        "¿Qué cambió después del descanso?": (
            "metricas_tramos",
            f"Tras el descanso, España disparó {descanso['Spain']['tiros']} veces en el "
            f"primer cuarto de hora, con un xG de {_numero(descanso['Spain']['xg'], 2)}, "
            "mientras Inglaterra no logró tirar. España salió a por el partido.",
        ),
    }
    assert set(guiones) == set(propuestas), "Falta el guion de alguna pregunta propuesta"
    return {
        pregunta: _pregunta_con_guion(consultas, pregunta, *guiones[pregunta])
        for pregunta in propuestas
    }


# Párrafos del informe de partido (`informe.PREGUNTAS`) y de selección: sin cifras, porque
# las del informe ya están en sus tablas (T2701).
LECTURA_PARTIDO = (
    "Las dos selecciones empezaron con el mismo dibujo; la diferencia estuvo en quién "
    "llevó la iniciativa con el balón, que fue España.",
    "España presionó más: dejó menos pases al rival antes de intervenir. Inglaterra, en "
    "cambio, recuperó el balón más arriba en el campo.",
    "El dominio fue de España en la primera parte; en la segunda Inglaterra tuvo tramos "
    "de más presencia en campo rival, pero el último tramo volvió a ser español.",
    "España marcó más goles y generó más ocasiones; Inglaterra respondió con un gol que "
    "mantuvo el partido abierto.",
)
LECTURA_SELECCION = {
    "Spain": (
        "El recorrido de España en estos datos se apoya en tener el balón y presionar "
        "para recuperarlo.",
        "Sus medias de PPDA y field tilt apuntan a una selección que presiona y juega "
        "en campo rival.",
    ),
    "England": (
        "El recorrido de Inglaterra en estos datos se apoya en un juego más directo y "
        "reactivo.",
        "Sus medias de PPDA y field tilt describen una selección que, en la final, "
        "presionó menos y jugó menos en campo rival que su rival.",
    ),
}


SELECCIONES = ("Spain", "England")
# Con las dos selecciones de la final no hay torneo que agrupar en `ESTILOS_K` (3) estilos:
# se agrupan en dos. Es una decisión solo de los datos de ejemplo.
ESTILOS_K_EJEMPLO = 2


def selecciones(engine, consultas):
    """Estilo, informe y «Preparar rival» de España e Inglaterra, de la fixture (T2503).

    Mismas funciones que la API: `Consultas.estilo_juego`, `generar_informe_seleccion` y
    `preparar_rival`, con el LLM falso. Lo que la fixture no puede dar se calcula igual
    sobre lo que hay: `media_torneo` y `rango_torneo` son solo de las dos selecciones de la
    final (no de las 24), los rasgos son los de ese único partido, `partidos` vale 1 y
    `similares` sale vacío si cada una queda en su grupo.
    """
    cargar_estilos(engine, k=ESTILOS_K_EJEMPLO)
    resultado = {}
    for nombre in SELECCIONES:
        estilo = consultas.estilo_juego(nombre)
        assert estilo["datos"], f"Sin estilo de {nombre} en el Gold de ejemplo"
        informe = generar_informe_seleccion(
            nombre, Analista(LLMFalso(list(LECTURA_SELECCION[nombre])), consultas), consultas
        )
        assert "Párrafo no verificado" not in informe, informe
        ppda = consultas.metricas_partido(FINAL, nombre)["datos"][0]["ppda"]
        # El LLM falso recomienda con una cifra que sí está en los datos de la ficha.
        recomendacion = (
            f"- Presionar alto en la salida de balón (su PPDA medio es {_numero(ppda, 2)})."
        )
        rival = preparar_rival(
            nombre, Analista(LLMFalso([recomendacion]), consultas), consultas
        )
        assert "Recomendación rechazada" not in rival, rival
        resultado[nombre] = {"informe": informe, "rival": rival, "estilo": estilo}
    return resultado


def comprobar():
    """`/api/mi-partido/comprobar` con la fixture de StatsBomb y la de Wyscout (T2503)."""
    wyscout = FIXTURES / "wyscout_partido"
    return {
        "statsbomb": subida.comprobar_subido(
            (FIXTURES / f"eventos_{FINAL}.json").read_bytes(),
            alineaciones=(FIXTURES / f"alineaciones_{FINAL}.json").read_bytes(),
        ),
        "wyscout": subida.comprobar_subido(
            (wyscout / "eventos.json").read_bytes(),
            partido=(wyscout / "partido.json").read_bytes(),
            jugadores=(wyscout / "jugadores.json").read_bytes(),
        ),
    }


def explicacion_rechazada(consultas, alerta):
    """Una explicación con una cifra que no está en los datos: el Crítico la rechaza."""
    # El Analista reescribe si el Crítico rechaza: el modelo falso insiste en cada intento.
    texto = "Con el cambio de sistema, el PPDA de la selección bajó a 6,2."
    llm = LLMFalso([texto] * (MAX_REESCRITURAS + 1))
    respuesta = Analista(llm, consultas).explicar(alerta, FINAL)
    assert not respuesta.verificada and "6,2" in respuesta.veredicto.cifras_sin_respaldo
    return asdict(respuesta)


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as base:
        for tipo, identificador, fixture in (
            ("partidos", "55_282", "partidos_55_282.json"),
            ("eventos", FINAL, f"eventos_{FINAL}.json"),
        ):
            destino = ruta_bronze(base, tipo, identificador)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(FIXTURES / fixture, destino)
        engine = create_engine("sqlite://")
        modelo.crear_tablas(engine)
        pipeline.transformar_partido(base, FINAL)
        pipeline.cargar_silver(engine, base, FINAL)
        pipeline.cargar_metricas_silver(engine, base, FINAL)
        consultas = Consultas(engine)

        partidos = lista_partidos(consultas)
        guardar("partidos.json", partidos)
        guardar("subidos.json", lista_subidos(partidos))
        guardar("subido-clubes.json", subido_con_clubes(partidos))
        guardar("partido-tanda.json", partido_con_tanda(partidos))
        metricas_final = {
            "partido": consultas.metricas_partido(FINAL),
            "tramos": consultas.metricas_tramos(FINAL),
            "resumen": consultas.resumen_partido(FINAL),
        }
        guardar("metricas.json", metricas_final)
        guardar("subido-wyscout.json", subido_sin_xg(partidos, metricas_final, xg_propio_de_ejemplo(consultas.tiros(FINAL))))
        guardar(
            "red-pases.json",
            {
                nombre: consultas.red_pases(FINAL, nombre, dorsales=True)
                for nombre in ("Spain", "England")
            },
        )
        guardar("xt-jugadores.json", consultas.xt_ranking(FINAL))
        tiros_final = xg_propio_de_ejemplo(consultas.tiros(FINAL))
        guardar("tiros.json", tiros_final)
        # Sin Gold completo no hay `gold.xt_rejilla`: se carga la entrenada con la propia
        # final (como el xT del replay) para que la capa Amenaza tenga datos.
        eventos_final = pd.read_pickle(Path(base) / "silver" / "eventos" / f"{FINAL}.pkl")
        cargar_rejilla(engine, rejilla_xt(eventos_final), "final (datos de ejemplo)")
        guardar("xt-zonas.json", consultas.xt_zonas(FINAL))
        # «La Euro en datos» con lo que hay en el Gold de ejemplo (la final y las dos
        # semifinales): cifras reales de esos partidos, no inventadas.
        guardar(
            "torneo.json",
            {
                "nota": "Generado del Gold de ejemplo: solo la final y las semifinales.",
                "ranking": consultas.ranking_torneo(),
                "goleadores": consultas.goleadores_torneo(),
            },
        )
        # Cada jugador que pisó el campo en la final, para la página de jugador.
        guardar("jugadores.json", jugadores(consultas))
        mensajes, alertas = replay(base)
        guardar("replay.json", mensajes)
        gol = next(alerta for alerta in alertas if alerta.tipo == "gol")
        guardar("selecciones.json", selecciones(engine, consultas))
        guardar("comprobar.json", comprobar())
        preguntas = preguntas_propuestas(consultas)
        explicacion_gol = explicaciones(consultas, [gol])[f"gol@{gol.minuto}:{gol.segundo}"]
        guardar(
            "respuestas.json",
            {
                "explicar": explicacion_gol,
                "explicaciones": explicaciones(consultas, alertas),
                # Una alerta táctica: las de gol tienen texto de respaldo (#275).
                "rechazada": explicacion_rechazada(
                    consultas, next(a for a in alertas if a.tipo == "cambio_sistema")
                ),
                "preguntas": preguntas,
                "pregunta": next(iter(preguntas.values())),
                "ejemplo": ejemplo_como_funciona(consultas),
            },
        )
        # Solo lo que usa «Un ejemplo de verdad» (Cómo funciona): importar replay.json
        # entero metía 689 KB de mocks en los builds de API y estático.
        amenaza = next(a for a in alertas if a.tipo == "amenaza_sostenida")
        guardar(
            "ejemplo-como-funciona.json",
            {"alerta": asdict(amenaza), "ejemplo": ejemplo_como_funciona(consultas)},
        )
        markdown = generar_informe(
            FINAL, Analista(LLMFalso(list(LECTURA_PARTIDO)), consultas), consultas
        )
        assert "Párrafo no verificado" not in markdown, markdown
        guardar("informe.json", {"markdown": markdown})
        # El informe por secciones (`/informe/datos`): las mismas consultas, las alertas del
        # replay de arriba y el Markdown de ejemplo para la descarga.
        guardar("informe-datos.json", datos_informe(FINAL, consultas, alertas, markdown))
        engine.dispose()
    print(f"Datos de ejemplo en {DESTINO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
