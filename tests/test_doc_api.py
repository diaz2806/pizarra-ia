"""`docs/api.md` está al día con el esquema OpenAPI de la API (sin servidor ni base de datos)."""

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _generador():
    spec = importlib.util.spec_from_file_location(
        "generar_doc_api", RAIZ / "scripts" / "generar_doc_api.py"
    )
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_doc_api_al_dia():
    esperado = _generador().generar()
    actual = (RAIZ / "docs" / "api.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert actual == esperado, (
        "docs/api.md está desactualizado. Ejecuta: python scripts/generar_doc_api.py"
    )


def test_doc_api_cubre_todos_los_endpoints():
    from pizarra.api.app import app

    texto = _generador().generar()
    for ruta, operaciones in app.openapi()["paths"].items():
        for metodo in operaciones:
            assert f"## `{metodo.upper()} {ruta}`" in texto


def test_doc_api_es_estable():
    generador = _generador()
    assert generador.generar() == generador.generar()
