"""El README no enlaza a ficheros que no existen y sus capturas pesan poco."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
README = (RAIZ / "README.md").read_text(encoding="utf-8")

ENLACES_OBLIGATORIOS = [
    ".github/workflows/ci.yml",
    "docs/arquitectura.md",
    "docs/api.md",
    "docs/accesibilidad.md",
    "docs/evaluacion-diciembre.md",
    "docs/formato-mi-partido.md",
]


def _rutas_locales():
    """Destinos del README que son rutas del repositorio (sin URL ni ancla)."""
    destinos = re.findall(r"\]\(([^)\s]+)\)", README)
    destinos += re.findall(r'(?:src|href)="([^"]+)"', README)
    for destino in destinos:
        if re.match(r"^(https?:|mailto:|#)", destino):
            continue
        yield destino.split("#")[0]


def test_los_enlaces_locales_del_readme_existen():
    rutas = set(_rutas_locales())
    assert rutas
    faltan = sorted(r for r in rutas if r and not (RAIZ / r).exists())
    assert not faltan, f"El README enlaza a ficheros que no existen: {faltan}"


def test_el_readme_enlaza_a_los_documentos_clave():
    rutas = set(_rutas_locales())
    for ruta in ENLACES_OBLIGATORIOS:
        assert ruta in rutas, f"Falta el enlace a {ruta}"


def test_las_capturas_del_readme_son_webp_de_menos_de_40_kb():
    capturas = [r for r in _rutas_locales() if r.startswith("docs/img/")]
    assert len(capturas) >= 15
    for ruta in capturas:
        assert ruta.endswith(".webp"), ruta
        peso = (RAIZ / ruta).stat().st_size
        assert peso < 40_000, f"{ruta} pesa {peso} bytes"
