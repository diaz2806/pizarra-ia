"""DAG de ingesta de la Euro 2024: Bronze → Silver → Gold → métricas → estilos. Se lanza a mano.

Antes de los partidos, la rejilla de xT se entrena una vez con Wyscout (`data/wyscout`,
ver el README); si ya está en Gold o faltan los ficheros, la tarea no hace nada. Las
métricas (incluido xT) se calculan por partido; los estilos de juego, una vez para
todo el torneo, cuando todos los partidos tienen ya sus métricas. Al final se indexa el
RAG (fichas de los partidos e informes, con embeddings de Ollama).

La conexión a PostgreSQL es `pizarra_db` (variable `AIRFLOW_CONN_PIZARRA_DB`).
"""

import sys
from contextlib import contextmanager
from pathlib import Path

import pendulum
from airflow.decorators import dag, task, task_group
from airflow.hooks.base import BaseHook
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# /opt/airflow en el contenedor: ahí están montados `pizarra/` y `data/`, y Airflow
# no lo incluye por sí solo en la ruta de importación.
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.append(str(RAIZ))

from pizarra.gold import modelo  # noqa: E402
from pizarra.ingesta import pipeline  # noqa: E402
from pizarra.ingesta.bronze import descargar_partido, descargar_partidos  # noqa: E402

BASE = RAIZ / "data"


@contextmanager
def _engine_gold():
    conexion = BaseHook.get_connection("pizarra_db")
    # No vale `conexion.get_uri()`: empieza por `postgres://` y SQLAlchemy lo rechaza.
    engine = create_engine(
        URL.create(
            "postgresql+psycopg2",
            username=conexion.login,
            password=conexion.password,
            host=conexion.host,
            port=conexion.port,
            database=conexion.schema,
        )
    )
    try:
        yield engine
    finally:
        engine.dispose()


@dag(
    dag_id="pizarra_ingesta",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,  # dos ejecuciones a la vez se pisarían los ficheros
    max_active_tasks=4,  # cada partido ocupa bastante memoria
    tags=["pizarra"],
)
def pizarra_ingesta():
    @task
    def crear_tablas():
        with _engine_gold() as engine:
            modelo.crear_tablas(engine)

    @task(retries=2)
    def listar_partidos():
        return descargar_partidos(BASE)

    @task(retries=2)
    def bronze(match_id):
        descargar_partido(BASE, match_id)
        return match_id

    @task
    def silver(match_id):
        pipeline.transformar_partido(BASE, match_id)
        return match_id

    @task
    def gold(match_id):
        with _engine_gold() as engine:
            pipeline.cargar_silver(engine, BASE, match_id)
        return match_id

    @task
    def metricas(match_id):
        with _engine_gold() as engine:
            pipeline.cargar_metricas_silver(engine, BASE, match_id)

    @task
    def entrenar_xt():
        # Una vez: la rejilla de xT con Wyscout (data/wyscout); si ya está, no repite.
        with _engine_gold() as engine:
            return pipeline.entrenar_xt_gold(engine, BASE)

    @task
    def xg_propio():
        # xG propio (ADR 0017) de lo que ya está en Gold; sin modelo no hace nada.
        # Los partidos que se cargan después lo calculan al cargarse.
        with _engine_gold() as engine:
            return pipeline.calcular_xg_propio_gold(engine, BASE)

    @task
    def estilos():
        # De todo el torneo: solo tiene sentido con las métricas de todos los partidos.
        with _engine_gold() as engine:
            pipeline.cargar_estilos_gold(engine)

    @task
    def indexar_rag():
        # Fichas de los 51 partidos (e informes que haya) con sus embeddings, para el
        # RAG. Va al final: necesita las métricas y los estilos ya en Gold.
        with _engine_gold() as engine:
            return pipeline.indexar_rag_gold(engine, RAIZ / "informes")

    @task
    def comprobar_calidad():
        with _engine_gold() as engine:
            pipeline.comprobar_calidad(engine)

    # Grupo mapeado: cada partido avanza sin esperar a los demás.
    @task_group
    def partido(match_id):
        metricas(gold(silver(bronze(match_id))))

    partidos = listar_partidos()
    # Las métricas de cada partido leen la rejilla de xT: se entrena antes.
    crear_tablas() >> entrenar_xt() >> xg_propio() >> partidos
    partido.expand(match_id=partidos) >> estilos() >> comprobar_calidad() >> indexar_rag()


pizarra_ingesta()
