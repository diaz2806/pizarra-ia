"""Los agentes a veces dejan ficheros de depuración: que no lleguen a pre-deploy."""

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SOSPECHOSO = re.compile(r"(^|/)(tmp[-_]|scratch|_v\.py$|.*_tmp\.py$|.*\.bak$)")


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
