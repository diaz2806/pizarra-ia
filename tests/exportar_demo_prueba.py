"""Exportación de prueba para el front: la final del fixture, en el formato de T701.

Lo usa `app/scripts/demo-test.mjs` (y las capturas en modo estático):

    python -m tests.exportar_demo_prueba CARPETA

Monta el Gold de la final en SQLite en memoria, escribe unos informes y unas respuestas
verificadas de mentira (sin modelo) y llama a `pizarra.estatico.exportar`. Solo hay
respuesta guardada para algunas de las preguntas propuestas, a propósito: la demo debe
enseñar únicamente esas.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from pizarra import estatico
from pizarra.agentes.llm import LLMFalso
from pizarra.api import app as api
from pizarra.api.proactivo import clave_alerta
from pizarra.api.respuestas import clave
from pizarra.consultas import Consultas
from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043

# Con respuesta guardada (el resto de propuestas no la tienen).
CON_RESPUESTA_PARTIDO = "¿Cómo presionó cada selección?"
CON_RESPUESTA_TORNEO = "¿Con qué resultado ganó España la semifinal?"
SIN_RESPUESTA_PARTIDO = "¿Qué cambió después del descanso?"
TEXTO_RESPUESTA = "Respuesta guardada de prueba, verificada contra Gold."


def _respuesta(texto, tabla):
    return {
        "texto": texto,
        "fuentes": [{"tabla": tabla, "filtros": {"partido_id": FINAL}}],
        "veredicto": {"ok": True, "cifras_sin_respaldo": [], "cifras_respaldadas": []},
        "verificada": True,
        "modelo": "prueba",
    }


def _escribir(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def exportar_final(destino):
    """Exporta la final a `destino`; devuelve el manifiesto."""
    with tempfile.TemporaryDirectory() as temporal:
        base = Path(temporal) / "data"
        for tipo, identificador, fixture in (
            ("partidos", "55_282", "partidos_55_282.json"),
            ("eventos", FINAL, f"eventos_{FINAL}.json"),
        ):
            ruta = ruta_bronze(base, tipo, identificador)
            ruta.parent.mkdir(parents=True)
            shutil.copy(FIXTURES / fixture, ruta)
        pipeline.transformar_partido(base, FINAL)
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        modelo.crear_tablas(engine)
        pipeline.cargar_silver(engine, base, FINAL)
        pipeline.cargar_metricas_silver(engine, base, FINAL)
        consultas = Consultas(engine)

        informes = Path(temporal) / "informes"
        final = consultas.partido(FINAL)["datos"]
        (informes / "selecciones").mkdir(parents=True)
        (informes / f"{FINAL}.md").write_text(
            "# Informe de la final\n\nEspaña ganó 2-1 a Inglaterra.\n", encoding="utf-8"
        )
        for lado, nombre in (("local_id", "España"), ("visitante_id", "Inglaterra")):
            (informes / "selecciones" / f"{final[lado]}.md").write_text(
                f"# Informe de selección: {nombre}\n", encoding="utf-8"
            )
        _escribir(
            informes / "respuestas" / f"{FINAL}.json",
            {clave(CON_RESPUESTA_PARTIDO): _respuesta(TEXTO_RESPUESTA, "gold.metrica_partido")},
        )
        _escribir(
            informes / "respuestas" / "0.json",
            {clave(CON_RESPUESTA_TORNEO): _respuesta(TEXTO_RESPUESTA, "gold.partido")},
        )

        app = api.crear_app(
            consultas=consultas,
            datos=base,
            llm=LLMFalso(),
            informes=informes,
            dormir=lambda segundos: None,
            proactivo=False,
        )
        # Una explicación proactiva, para el replay: la del primer gol.
        flujo = TestClient(app).get(f"/api/partidos/{FINAL}/replay?velocidad={api.VELOCIDAD_MAXIMA}")
        alerta = None
        for bloque in flujo.text.strip().split("\n\n"):
            nombre, contenido = bloque.split("\n", 1)
            datos = json.loads(contenido.removeprefix("data: "))
            if nombre == "event: alerta" and datos["tipo"] == "gol":
                alerta = datos
                break
        _escribir(
            informes / "explicaciones" / f"{FINAL}.json",
            {
                clave_alerta(type("A", (), alerta)): _respuesta(
                    "Explicación guardada de prueba.", "alerta del Observador"
                )
            },
        )
        manifiesto = estatico.exportar(app, destino, [FINAL], informes=informes)
        engine.dispose()
        return manifiesto


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python -m tests.exportar_demo_prueba CARPETA")
    resultado = exportar_final(Path(sys.argv[1]))
    print(f"{len(resultado['ficheros'])} ficheros, {resultado['tamano_total']} bytes")
