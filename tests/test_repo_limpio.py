"""Los agentes a veces dejan ficheros de depuración: que no lleguen a pre-deploy."""

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SOSPECHOSO = re.compile(r"(^|/)(tmp[-_]|scratch|_v\.py$|[^/]*[-_]tmp\.|.*\.bak$)")


def test_el_patron_detecta_los_temporales_en_cualquier_extension():
    for nombre in ["app/scripts/depurar-tmp.mjs", "x/a_tmp.py", "a-tmp.json", "tmp-a.js", "tmp_a.js"]:
        assert SOSPECHOSO.search(nombre), nombre
    for nombre in ["app/scripts/captura.mjs", "docs/tmpl.md", "pizarra/atmp.py"]:
        assert not SOSPECHOSO.search(nombre), nombre


def sueltos_mjs_en_app(raiz: Path) -> list[str]:
    """Scripts `.mjs` sueltos en la raíz de `app/` (los buenos viven en `app/scripts/`)."""
    return sorted(p.name for p in (raiz / "app").glob("*.mjs"))


def test_el_detector_de_mjs_sueltos_ve_un_fichero_nuevo(tmp_path):
    (tmp_path / "app" / "scripts").mkdir(parents=True)
    (tmp_path / "app" / "scripts" / "captura.mjs").write_text("")
    assert sueltos_mjs_en_app(tmp_path) == []
    (tmp_path / "app" / "_conv.mjs").write_text("")
    assert sueltos_mjs_en_app(tmp_path) == ["_conv.mjs"]


def test_no_hay_mjs_sueltos_en_app():
    assert sueltos_mjs_en_app(RAIZ) == [], "Mueve el script a app/scripts/ o bórralo"


def test_no_hay_ficheros_de_depuracion_en_el_repo():
    try:
        ficheros = subprocess.run(
            ["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        import pytest

        pytest.skip("sin git: no se puede listar el repo")
    sueltos = [f for f in ficheros if SOSPECHOSO.search(f)]
    assert sueltos == [], f"Ficheros de depuración en el repo: {sueltos}"
