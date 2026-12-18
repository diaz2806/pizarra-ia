"""Informe de selección con `LLMFalso` (SQLite, sin red ni modelo)."""

import pytest

from pizarra.agentes.analista import Analista
from pizarra.agentes.informe_seleccion import generar_informe_seleccion
from pizarra.agentes.llm import LLMFalso
from tests.test_consultas import FINAL, consultas, engine  # noqa: F401  (fixtures)


def informe_con(consultas, respuestas=None, seleccion="Spain"):
    return generar_informe_seleccion(
        seleccion, Analista(LLMFalso(respuestas), consultas), consultas
    )


def seccion(informe, titulo):
    return informe.split(f"## {titulo}\n")[1].split("\n## ")[0]


def coma(valor, decimales):
    return f"{valor:.{decimales}f}".replace(".", ",")


def test_la_tabla_sale_de_gold(consultas):
    datos = seccion(informe_con(consultas), "Datos")

    metrica = consultas.metricas_partido(FINAL, "Spain")["datos"][0]
    tramos = consultas.metricas_tramos(FINAL, "Spain")["datos"]
    tilt = sum(t["field_tilt"] for t in tramos) / len(tramos)
    fila = (
        f"| 2024-07-14 | Final | England | 2-1 | Victoria | "
        f"{metrica['formacion_inicial']} | {coma(metrica['ppda'], 2)} | "
        f"{coma(tilt, 1)} |"
    )
    assert fila in datos
    assert f"| {metrica['formacion_inicial']} | 1 |" in datos
    assert f"| {coma(metrica['ppda'], 2)} | {coma(tilt, 1)} |" in datos
    assert "Fuentes" not in datos


def test_los_partidos_sin_metricas_salen_sin_dato(consultas):
    datos = seccion(informe_con(consultas), "Datos")
    partidos = consultas.listar_partidos()["datos"]
    propios = [p for p in partidos if 0 < len({p["local"], p["visitante"]} & {"Spain"})]

    filas = [
        linea
        for linea in datos.split("### Formaciones usadas")[0].splitlines()
        if linea.startswith("| 20")
    ]
    assert len(filas) == len(propios)


def test_una_cifra_sin_respaldo_se_rechaza(consultas):
    informe = informe_con(
        consultas,
        [
            "Hubo 99 pases.",
            "Hubo 98 pases.",
            "Hubo 97 pases.",  # el tercer intento tampoco pasa
            "Presionó mucho.",
        ],
    )
    lectura = seccion(informe, "Lectura táctica")

    assert "Presionó mucho." in lectura
    [aviso] = [p for p in lectura.split("\n\n") if p.startswith(">")]
    assert "no verificado" in aviso and "97" in aviso


def test_una_cifra_de_las_medias_se_verifica(consultas):
    metrica = consultas.metricas_partido(FINAL, "Spain")["datos"][0]
    informe = informe_con(
        consultas, [f"Su PPDA medio fue {coma(metrica['ppda'], 2)}.", "Sin cifras."]
    )

    assert "no verificado" not in informe
    assert "gold.metrica_partido" in seccion(informe, "Fuentes")
    assert "StatsBomb Open Data" in informe


def test_seleccion_por_id_y_desconocida(consultas):
    assert "# Informe de selección: Spain" in informe_con(consultas, seleccion="Spain")
    [ident] = {
        p["local_id"] if p["local"] == "Spain" else p["visitante_id"]
        for p in consultas.listar_partidos()["datos"]
        if "Spain" in (p["local"], p["visitante"])
    }
    assert "# Informe de selección: Spain" in informe_con(consultas, seleccion=ident)
    with pytest.raises(ValueError):
        informe_con(consultas, seleccion="Atlantis")
