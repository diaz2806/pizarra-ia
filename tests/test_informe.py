"""Informe de la final de la Euro 2024 con `LLMFalso` (SQLite, sin red ni modelo)."""

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from pizarra.agentes.analista import Analista
from pizarra.agentes.informe import generar_informe
from pizarra.agentes.llm import LLMFalso, LlamadaHerramienta, RespuestaLLM
from pizarra.gold import modelo
from tests.test_consultas import FINAL, consultas, engine  # noqa: F401  (fixtures)

SCRIPT = Path(__file__).parents[1] / "scripts" / "generar_informe.py"


def informe_con(consultas, respuestas=None):
    return generar_informe(
        FINAL, Analista(LLMFalso(respuestas), consultas), consultas
    )


def seccion(informe, titulo):
    return informe.split(f"## {titulo}\n")[1].split("\n## ")[0]


def test_tablas_con_las_cifras_de_gold(consultas):
    datos = seccion(informe_con(consultas), "Datos")

    assert "| 2024-07-14 | Final | Spain | 2-1 | England |" in datos
    assert "| Spain | 4-2-3-1 |" in datos
    metricas = consultas.metricas_partido(FINAL)["datos"]
    for fila in metricas:
        ppda = f"{fila['ppda']:.2f}".replace(".", ",")
        altura = f"{fila['altura_recuperacion']:.1f}".replace(".", ",")
        assert f"| {fila['seleccion']} | {ppda} | {altura} |" in datos

    tramos = [
        [celda.strip() for celda in linea.strip("|").split("|")]
        for linea in datos.split("### Dominio por tramos")[1].splitlines()[4:]
        if linea.startswith("|")
    ]
    assert len(tramos) == 12  # 6 tramos × 2 selecciones
    assert [fila[1] for fila in tramos[:2]] == ["Spain", "England"]
    assert sum(int(fila[3]) for fila in tramos if fila[1] == "Spain") == 16
    assert sum(int(fila[3]) for fila in tramos) == 25


def test_fuentes_y_cita(consultas):
    fuentes = seccion(informe_con(consultas), "Fuentes")

    for tabla in ("partido", "metrica_partido", "metrica_tramo"):
        assert f"- `gold.{tabla}` (" in fuentes
    assert "StatsBomb Open Data" in fuentes


def test_la_lectura_marca_solo_lo_que_no_se_verifica(consultas):
    pide_eventos = RespuestaLLM(
        llamadas=[
            LlamadaHerramienta("1", "eventos", {"partido_id": FINAL, "tipo": "Shot"})
        ]
    )
    informe = informe_con(
        consultas,
        [
            "Párrafo del planteamiento.",
            "Párrafo de la presión.",
            "Hubo 99 pases.",  # y dos reescrituras que tampoco pasan
            "Hubo 98 pases.",
            "## Fuentes\n\nHubo 97 pases.",
            pide_eventos,
            "Párrafo de los goles.",
        ],
    )
    lectura = seccion(informe, "Lectura táctica")

    parrafos = [p for p in lectura.split("\n\n") if p.strip()]
    assert [p.strip() for p in parrafos if not p.startswith(">")] == [
        "Párrafo del planteamiento.",
        "Párrafo de la presión.",
        "Fuentes Hubo 97 pases.",  # el modelo no puede abrir una sección
        "Párrafo de los goles.",
    ]
    [aviso] = [p for p in parrafos if p.startswith(">")]
    assert "no verificado" in aviso and "97" in aviso
    assert parrafos.index(aviso) == 3  # justo detrás de su párrafo
    assert "- `gold.evento` (" in seccion(informe, "Fuentes")


def test_partido_que_no_esta_en_gold(consultas):
    with pytest.raises(ValueError, match="No existe el partido"):
        generar_informe(1, Analista(LLMFalso([]), consultas), consultas)


def test_el_script_escribe_el_informe(engine, tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("generar_informe", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    # El script abre su propia conexión: copia de la base en memoria a un fichero.
    url = f"sqlite:///{(tmp_path / 'gold.db').as_posix()}"
    copia = create_engine(url)
    destino = modelo.preparar_engine(copia)
    modelo.crear_tablas(copia)
    with engine.connect() as origen, destino.begin() as conexion:
        origen = origen.execution_options(schema_translate_map={modelo.ESQUEMA: None})
        for tabla in modelo.metadata.sorted_tables:
            filas = [dict(f) for f in origen.execute(tabla.select()).mappings()]
            if filas:
                conexion.execute(tabla.insert(), filas)
    copia.dispose()

    monkeypatch.setenv("PIZARRA_DB_URL", url)
    monkeypatch.setenv("PIZARRA_LLM", "falso")
    monkeypatch.setattr(script, "CARPETA", tmp_path / "informes")

    script.main(["--partido", str(FINAL)])

    informe = (tmp_path / "informes" / f"{FINAL}.md").read_text(encoding="utf-8")
    assert "| Spain | 2-1 | England |" in informe
    assert "StatsBomb" in informe
