"""Evalúa al Analista con el set de regresión y al Observador con los momentos clave.

Hace cada pregunta de `eval/regresion/preguntas.yaml` al Analista y guarda un JSON y
un Markdown en `eval/resultados/`. Cada pregunta lleva su `partido_id` (por defecto, la
final, 3943043); se hacen las del partido pedido.

Variables de entorno:
  PIZARRA_DB_URL  base de datos con Gold (usuario de solo lectura). Obligatoria.
  PIZARRA_LLM     openai (por defecto: Ollama en local), anthropic o falso; con él,
                  PIZARRA_LLM_URL, PIZARRA_LLM_MODELO y PIZARRA_LLM_CLAVE.
  PIZARRA_JUEZ_MODELO  modelo del juez de las preguntas `tactica` (nota de 1 a 5);
                  si no se define, usa el mismo modelo que el Analista. Conviene uno
                  mayor que el evaluado (con Ollama, `qwen3:8b`).
  PIZARRA_DATOS   carpeta con los eventos de Silver para el Observador (data/).

Uso: python scripts/evaluar.py --partido 3943043
     python scripts/evaluar.py --partido 3942819 --borrador   (momentos clave)
     python scripts/evaluar.py --partido 3943077 --borrador   (final de la Copa América)
     python scripts/evaluar.py --directo 2101557527   (directo grabado en data/directo/)
     python scripts/evaluar.py --observador-todos   (Observador, por torneo; con
                     PIZARRA_DB_URL usa la rejilla de xT de Gold)
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

import yaml  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402

from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402
from pizarra.evaluacion import (  # noqa: E402
    crear_juez,
    directo_markdown,
    evaluar_directo,
    leer_lecturas,
    esperadas_de_gold,
    evaluar_caso,
    evaluar_observador,
    evaluar_observador_todos,
    informe_markdown,
    juzgar_caso,
    momentos_borrador,
    observador_todos_markdown,
    resumir,
)
from pizarra.gold.modelo import aviso_base_desactualizada, columnas_que_faltan  # noqa: E402
from pizarra.ingesta.bronze import ruta_bronze  # noqa: E402
from pizarra.ingesta.pipeline import leer_eventos_silver  # noqa: E402
from pizarra.metricas.calcular import rejilla_gold  # noqa: E402
from pizarra.torneos import EURO_2024, TORNEOS  # noqa: E402

PARTIDO_DE_LAS_PREGUNTAS = 3943043
PREGUNTAS = RAIZ / "eval" / "regresion" / "preguntas.yaml"
MOMENTOS = RAIZ / "eval" / "momentos_clave"
RESULTADOS = RAIZ / "eval" / "resultados"
VARIABLE_URL = "PIZARRA_DB_URL"


def _guardar(evaluacion, base):
    """Escribe el JSON y el Markdown de la evaluación (lo hecho hasta ahora)."""
    base.with_suffix(".json").write_text(
        json.dumps(evaluacion, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    base.with_suffix(".md").write_text(informe_markdown(evaluacion), encoding="utf-8")


def main(argumentos=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--partido", type=int, help="id del partido")
    parser.add_argument(
        "--observador-todos",
        action="store_true",
        help="no usa el Analista: mide al Observador en todos los partidos con "
        "momentos clave completados y escribe observador-<fecha>.md",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=RESULTADOS,
        help="carpeta de los resultados (por defecto, eval/resultados/)",
    )
    parser.add_argument(
        "--solo",
        help="ids de las preguntas que se hacen, separados por comas (p. ej. "
        "D14,D29,D30): para repetir solo lo que falló",
    )
    parser.add_argument(
        "--borrador",
        action="store_true",
        help="no evalúa: escribe el borrador de momentos clave del partido desde "
        "Silver (PIZARRA_DATOS) para completarlo a mano",
    )
    parser.add_argument(
        "--torneo",
        choices=[t.origen for t in TORNEOS],
        help="con --borrador, el torneo del partido (por defecto, el de las listas de "
        "partidos de Bronze, o la Euro)",
    )
    parser.add_argument(
        "--directo",
        type=int,
        help="no usa el Analista: vuelve a pasar por el Observador las lecturas de "
        "data/directo/<fixture>/ y mide aciertos y retraso del aviso (id del partido, "
        "2100000000 + fixture, o el fixture)",
    )
    opciones = parser.parse_args(argumentos)
    if opciones.directo is not None:
        _evaluar_directo(opciones.directo, opciones.salida)
        return
    if opciones.observador_todos:
        _observador_todos(opciones.salida)
        return
    if opciones.partido is None:
        parser.error("hace falta --partido o --observador-todos")
    partido_id = opciones.partido
    if opciones.borrador:
        _escribir_borrador(partido_id, opciones.torneo)
        return
    todas = yaml.safe_load(PREGUNTAS.read_text(encoding="utf-8"))
    preguntas = [
        p for p in todas if p.get("partido_id", PARTIDO_DE_LAS_PREGUNTAS) == partido_id
    ]
    if not preguntas:
        validos = sorted(
            {p.get("partido_id", PARTIDO_DE_LAS_PREGUNTAS) for p in todas}
        )
        parser.error(f"solo hay preguntas de los partidos {', '.join(map(str, validos))}")
    if opciones.solo:
        pedidas = {i.strip().upper() for i in opciones.solo.split(",") if i.strip()}
        desconocidas = pedidas - {p["id"] for p in preguntas}
        if desconocidas:
            parser.error(f"no hay preguntas {', '.join(sorted(desconocidas))}")
        preguntas = [p for p in preguntas if p["id"] in pedidas]

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    consultas = Consultas(url)
    faltan = columnas_que_faltan(consultas.engine)
    if faltan:
        raise SystemExit(aviso_base_desactualizada(faltan))
    try:
        consultas.partido(partido_id)
    except ValueError as error:
        raise SystemExit(f"{error} en Gold") from None
    # Lo esperado es lo que dice Gold hoy: si ha cambiado (p. ej. el xT entrenado con
    # Wyscout), se avisa y se evalúa contra el valor nuevo.
    preguntas, cambios = esperadas_de_gold(preguntas, consultas.engine)
    for clave, antes, ahora in cambios:
        print(f"Gold ha cambiado en {clave}: {antes} → {ahora}", flush=True)
    llm = crear_llm()
    juez = crear_juez()
    if not os.environ.get("PIZARRA_JUEZ_MODELO"):
        print(
            "Aviso: sin PIZARRA_JUEZ_MODELO, el juez es el mismo modelo que se evalúa "
            "y sus notas de las preguntas `tactica` son poco fiables.",
            flush=True,
        )

    # Primero el Observador: es inmediato y no depende del modelo.
    observador = _observador(partido_id)
    ahora = datetime.now()
    opciones.salida.mkdir(parents=True, exist_ok=True)
    base = opciones.salida / f"{partido_id}_{ahora:%Y%m%d-%H%M%S}"
    evaluacion = {
        "partido_id": partido_id,
        "fecha": ahora.isoformat(timespec="seconds"),
        "modelo": getattr(llm, "modelo", type(llm).__name__),
        "juez": getattr(juez, "modelo", type(juez).__name__),
        "completa": False,
        "resumen": resumir([]),
        "observador": observador,
        "casos": [],
    }
    casos = evaluacion["casos"]
    for numero, pregunta in enumerate(preguntas, 1):
        caso = evaluar_caso(pregunta, llm, consultas, partido_id)
        juzgar_caso(caso, juez)
        casos.append(caso)
        nota = f", nota {caso['nota']}" if caso.get("nota") is not None else ""
        print(
            f"[{numero}/{len(preguntas)}] {caso['id']}: {caso['resultado']}{nota} "
            f"({caso['segundos']} s)",
            flush=True,
        )
        # Se guarda tras cada caso: si se corta (Ctrl+C), lo hecho no se pierde.
        evaluacion["resumen"] = resumir(casos)
        evaluacion["completa"] = numero == len(preguntas)
        _guardar(evaluacion, base)
    if not preguntas:
        _guardar(evaluacion, base)

    for categoria, total in evaluacion["resumen"]["categorias"].items():
        if categoria == "tactica":
            print(
                f"{categoria}: nota media {total['nota_media']} sobre 5 "
                f"({total['juzgados']}/{total['casos']} juzgados)"
            )
            continue
        print(
            f"{categoria}: {total['porcentaje_acierto']} % de acierto "
            f"({total['aciertos']}/{total['casos']})"
        )
    print(f"Resultados en {base}.json y {base}.md")
    if all(caso["resultado"] == "error" for caso in casos):
        raise SystemExit("Todas las preguntas han fallado: ¿está disponible el modelo?")


def _evaluar_directo(numero, salida):
    """Escribe `directo-<partido>-<fecha>.md` con la evaluación de un directo grabado."""
    from pizarra.ingesta.directo import ID_BASE

    fixture = numero - ID_BASE if numero >= ID_BASE else numero
    partido_id = ID_BASE + fixture
    carpeta = Path(_datos()) / "directo" / str(fixture)
    lecturas = leer_lecturas(carpeta)
    if not lecturas:
        raise SystemExit(f"No hay lecturas grabadas en {carpeta}")
    evaluacion = evaluar_directo(lecturas, rejilla=None)
    ahora = datetime.now()
    salida.mkdir(parents=True, exist_ok=True)
    destino = salida / f"directo-{partido_id}-{ahora:%Y-%m-%d}.md"
    destino.write_text(
        directo_markdown(evaluacion, partido_id, f"{ahora:%Y-%m-%d}"), encoding="utf-8"
    )
    print(
        f"Directo {partido_id}: {evaluacion['lecturas']} lecturas, "
        f"{evaluacion['momentos']} momentos, retraso medio {evaluacion['retraso_medio']} s. "
        f"Resultados en {destino}"
    )
    return destino


def _datos():
    return os.environ.get("PIZARRA_DATOS") or RAIZ / "data"


def _rejilla():
    """La rejilla de xT de Gold si hay base, para que se mida `amenaza_sostenida`.

    Sin `PIZARRA_DB_URL`, sin rejilla o sin poder leerla, `None` (y se avisa): el
    Observador sigue midiéndose, pero esa regla no avisa.
    """
    url = os.environ.get(VARIABLE_URL)
    if not url:
        print("Aviso: sin PIZARRA_DB_URL no hay rejilla de xT; no se mide amenaza_sostenida.")
        return None
    try:
        rejilla = rejilla_gold(create_engine(url))
    except Exception as error:  # la URL puede llevar la clave: solo el tipo
        print(f"Aviso: no se ha podido leer la rejilla de xT ({type(error).__name__}).")
        return None
    if rejilla is None:
        print("Aviso: Gold no tiene rejilla de xT; no se mide amenaza_sostenida.")
    return rejilla


def _torneo_de(partido_id, datos, preferido=None):
    """Origen del torneo de un partido: el pedido o el de la lista de Bronze que lo tiene.

    Sin ninguna de las dos cosas, la Euro.
    """
    if preferido:
        return preferido
    for torneo in TORNEOS:
        ruta = ruta_bronze(datos, "partidos", f"{torneo.competicion_id}_{torneo.temporada_id}")
        try:
            lista = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        # Bronze guarda la lista como la da statsbombpy con fmt="dict" ({match_id: partido});
        # las fixtures de los tests, como lista. Valen las dos.
        partidos = lista.values() if isinstance(lista, dict) else lista
        if any(partido.get("match_id") == int(partido_id) for partido in partidos):
            return torneo.origen
    return EURO_2024.origen


def _observador_todos(salida, momentos=None):
    """Escribe `observador-<fecha>.md` con todos los momentos clave completados."""
    datos = _datos()
    resumen = evaluar_observador_todos(
        momentos or MOMENTOS,
        lambda partido_id: leer_eventos_silver(datos, partido_id),
        rejilla=_rejilla(),
    )
    fecha = f"{datetime.now():%Y-%m-%d}"
    salida.mkdir(parents=True, exist_ok=True)
    destino = salida / f"observador-{fecha}.md"
    destino.write_text(observador_todos_markdown(resumen, fecha), encoding="utf-8")
    print(
        f"Observador: {len(resumen['partidos'])} partidos medidos, "
        f"{len(resumen['sin_completar'])} sin completar. Resultados en {destino}"
    )
    return destino


def _escribir_borrador(partido_id, torneo=None):
    """Guarda `momentos_clave/<partido>.json` como borrador; no pisa uno existente.

    Vale para cualquier torneo con eventos en Silver (Euro o Copa América). El fichero
    lleva el `torneo` (origen) para agrupar la evaluación; sin `torneo`, se busca en las
    listas de partidos de Bronze.
    """
    destino = MOMENTOS / f"{partido_id}.json"
    if destino.exists():
        raise SystemExit(f"Ya existe {destino}: no se sobrescribe")
    try:
        eventos = leer_eventos_silver(_datos(), partido_id)
    except FileNotFoundError as error:
        raise SystemExit(f"Faltan los eventos de Silver: {error.filename}") from None
    fichero = {
        "partido_id": partido_id,
        "torneo": _torneo_de(partido_id, _datos(), torneo),
        "borrador": True,
        "nota": "BORRADOR generado con pizarra.evaluacion.momentos_borrador. "
        "Pendiente de completar a mano; al terminar, poner borrador a false. "
        "Datos: StatsBomb Open Data.",
        "momentos": momentos_borrador(eventos),
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(fichero, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Borrador en {destino}: {len(fichero['momentos'])} momentos")


def _observador(partido_id):
    """Evaluación del Observador, o `None` si faltan los eventos o los momentos."""
    datos = _datos()
    try:
        fichero = json.loads(
            (MOMENTOS / f"{partido_id}.json").read_text(encoding="utf-8")
        )
        eventos = leer_eventos_silver(datos, partido_id)
    except FileNotFoundError as error:
        print(f"Observador sin evaluar: no existe {error.filename}")
        return None
    return {
        **evaluar_observador(eventos, fichero["momentos"], rejilla=_rejilla()),
        "borrador": fichero["borrador"],
    }


if __name__ == "__main__":
    main()
