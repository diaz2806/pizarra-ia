"""El DAG se importa sin errores y encadena las tareas. Se salta sin Airflow."""

from pathlib import Path

import pytest

pytest.importorskip("airflow")

from airflow.models import DagBag  # noqa: E402

DAGS = Path(__file__).resolve().parents[1] / "dags"


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=str(DAGS), include_examples=False)


def test_no_hay_errores_de_importacion(dagbag):
    assert dagbag.import_errors == {}
    assert "pizarra_ingesta" in dagbag.dags


def test_tareas_y_orden(dagbag):
    dag = dagbag.dags["pizarra_ingesta"]
    anteriores = {
        "entrenar_xt": "crear_tablas",
        "xg_propio": "entrenar_xt",
        "listar_partidos": "xg_propio",
        "partido.bronze": "listar_partidos",
        "partido.silver": "partido.bronze",
        "partido.gold": "partido.silver",
        "partido.metricas": "partido.gold",
        "estilos": "partido.metricas",
        "comprobar_calidad": "estilos",
        "indexar_rag": "comprobar_calidad",
    }

    assert set(dag.task_ids) == {"crear_tablas", *anteriores}
    for tarea, anterior in anteriores.items():
        assert anterior in dag.get_task(tarea).upstream_task_ids
    assert dag.schedule_interval is None
