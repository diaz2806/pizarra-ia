"""Responde de antemano las preguntas propuestas de la app para un partido.

Las respuestas verificadas se guardan en `informes/respuestas/<partido_id>.json` y la
API las sirve al momento (ver `pizarra.api.respuestas`). Las que ya están guardadas
con el mismo modelo no se repiten. Con `--alertas`, explica además las alertas del
Observador (`informes/explicaciones/`), para que en el replay salgan al instante.

Lee Gold de la base de datos de ``PIZARRA_DB_URL`` (usuario de solo lectura) y usa
el modelo que indique ``PIZARRA_LLM``.

Uso: python scripts/precalentar.py --partido 3943043 [--alertas]
"""

import argparse
from collections import Counter
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))  # para importar `pizarra` al lanzarlo como script

from pizarra.agentes.analista import Analista  # noqa: E402
from pizarra.agentes.llm import crear_llm  # noqa: E402
from pizarra.api.app import _alertas  # noqa: E402
from pizarra.api.proactivo import precalentar_alertas  # noqa: E402
from pizarra.api.respuestas import Respuestas, precalentar, propuestas  # noqa: E402
from pizarra.consultas import Consultas  # noqa: E402
from pizarra.gold.modelo import aviso_base_desactualizada, columnas_que_faltan  # noqa: E402
from pizarra.ingesta.gold import resultado_eventos  # noqa: E402
from pizarra.ingesta.pipeline import leer_eventos_silver  # noqa: E402
from pizarra.metricas.calcular import rejilla_gold  # noqa: E402

CARPETA = RAIZ / "informes" / "respuestas"
EXPLICACIONES = RAIZ / "informes" / "explicaciones"
VARIABLE_URL = "PIZARRA_DB_URL"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--partido", type=int, required=True, help="id del partido")
    parser.add_argument(
        "--alertas", action="store_true", help="explicar también las alertas del partido"
    )
    args = parser.parse_args(argumentos)

    url = os.environ.get(VARIABLE_URL)
    if not url:
        raise SystemExit(f"Define la variable de entorno {VARIABLE_URL}")
    consultas = Consultas(url)
    faltan = columnas_que_faltan(consultas.engine)
    if faltan:
        raise SystemExit(aviso_base_desactualizada(faltan))
    analista = Analista(crear_llm(), consultas)
    preguntas = propuestas()
    verificadas = precalentar(args.partido, analista, Respuestas(CARPETA), preguntas)
    print(f"{verificadas} de {len(preguntas)} preguntas listas para la app.")
    if args.alertas:
        base = os.environ.get("PIZARRA_DATOS") or RAIZ / "data"
        eventos = leer_eventos_silver(base, args.partido)
        # La misma rejilla de xT que usa la API en el replay: sin ella no salen las
        # alertas `amenaza_sostenida` y el replay pediría sus explicaciones en vivo.
        rejilla = rejilla_gold(consultas.engine)
        if rejilla is None:
            print("Aviso: gold.xt_rejilla está vacía; no habrá alertas de amenaza.")
        alertas = list(
            _alertas(eventos.assign(resultado=resultado_eventos(eventos)), rejilla)
        )
        tipos = Counter(alerta.tipo for alerta in alertas)
        print("Alertas por tipo: " + ", ".join(f"{t} {n}" for t, n in sorted(tipos.items())))
        explicadas = precalentar_alertas(
            args.partido, analista, Respuestas(EXPLICACIONES), alertas
        )
        print(f"{explicadas} de {len(alertas)} alertas explicadas para el replay.")


if __name__ == "__main__":
    main()
