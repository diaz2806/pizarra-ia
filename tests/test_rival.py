"""Ficha «Preparar rival» con `LLMFalso` (SQLite, sin red ni modelo)."""

import pytest

from pizarra.agentes.analista import Analista
from pizarra.agentes.llm import LLMFalso
from pizarra.agentes.rival import preparar_rival
from tests.test_consultas import FINAL, consultas, engine  # noqa: F401  (fixtures)


def ficha_con(consultas, respuestas=None, seleccion="Spain"):
    return preparar_rival(seleccion, Analista(LLMFalso(respuestas), consultas), consultas)


def seccion(ficha, titulo):
    return ficha.split(f"## {titulo}\n")[1].split("\n## ")[0]


def coma(valor, decimales):
    return f"{valor:.{decimales}f}".replace(".", ",")


def test_la_ficha_tiene_sus_secciones_y_cifras_de_gold(consultas):
    ficha = ficha_con(consultas)
    metrica = consultas.metricas_partido(FINAL, "Spain")["datos"][0]
    tramos = consultas.metricas_tramos(FINAL, "Spain")["datos"]
    bajo = min(tramos, key=lambda t: t["field_tilt"])

    for titulo in (
        "Formación habitual",
        "Altura de presión",
        "Tramos en que baja",
        "Cómo se le hace daño",
        "Fuentes",
    ):
        assert f"## {titulo}\n" in ficha
    assert f"{metrica['formacion_inicial']}, en 1 de 1 partido(s)." in ficha
    presion = seccion(ficha, "Altura de presión")
    assert f"| {coma(metrica['ppda'], 2)} | " in presion
    assert coma(metrica["altura_recuperacion"], 1) in presion
    assert f"Baja en el tramo {bajo['tramo']}" in seccion(ficha, "Tramos en que baja")
    assert "gold.metrica_tramo" in seccion(ficha, "Fuentes")
    assert "StatsBomb Open Data" in ficha


def test_una_recomendacion_con_su_cifra_se_acepta(consultas):
    metrica = consultas.metricas_partido(FINAL, "Spain")["datos"][0]
    ppda = coma(metrica["ppda"], 2)
    ficha = ficha_con(
        consultas, [f"- Salir rápido: su PPDA medio es {ppda}.\n- Atacar por bandas (0)."]
    )

    daño = seccion(ficha, "Cómo se le hace daño")
    assert f"- Salir rápido: su PPDA medio es {ppda}." in daño
    assert "rechazada" not in daño


def test_el_critico_rechaza_la_recomendacion_con_cifra_inventada(consultas):
    inventada = [
        "- Presionarle: concede 99 tiros por partido.",
        "- Presionarle: concede 98 tiros por partido.",
        "- Presionarle: concede 97 tiros por partido.",
    ]
    ficha = ficha_con(consultas, ["\n".join(inventada)] * 3)

    daño = seccion(ficha, "Cómo se le hace daño")
    assert "> ⚠️ **Recomendación rechazada**" in daño
    assert "97" in daño
    assert "\n- Presionarle" not in daño  # no entra como recomendación


def test_una_recomendacion_sin_cifra_se_rechaza(consultas):
    ficha = ficha_con(consultas, ["- Hay que presionarle más."])

    daño = seccion(ficha, "Cómo se le hace daño")
    assert "Recomendación rechazada** (no cita ninguna cifra)" in daño
    assert "\n- Hay que presionarle más" not in daño


def test_seleccion_por_id_desconocida_y_sin_metricas(consultas):
    assert "# Preparar rival: Spain" in ficha_con(consultas, seleccion="Spain")
    with pytest.raises(ValueError):
        ficha_con(consultas, seleccion="Atlantis")
    with pytest.raises(ValueError):
        ficha_con(consultas, seleccion="Portugal")  # sin métricas en el fixture
