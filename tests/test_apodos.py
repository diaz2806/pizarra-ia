import json
import shutil
from pathlib import Path

from sqlalchemy import create_engine, select

from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.apodos import apodos_de_alineaciones, rellenar_todos
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.torneos import COPA_AMERICA_2024

FIXTURES = Path(__file__).parent / "fixtures"
FINAL_COPA = 3943077


def test_apodos_de_la_alineacion():
    alineaciones = json.loads((FIXTURES / f"alineaciones_{FINAL_COPA}.json").read_text("utf-8"))
    apodos = apodos_de_alineaciones(alineaciones)
    lautaro = next(i for i, a in apodos.items() if a == "Lautaro Martínez")
    assert isinstance(lautaro, int)
    # Como dict por equipo (fmt="dict" de statsbombpy) da lo mismo.
    por_equipo = {e["team_name"]: e for e in alineaciones}
    assert apodos_de_alineaciones(por_equipo) == apodos
    # Sin apodo no hay entrada.
    assert apodos_de_alineaciones([{"lineup": [{"player_id": 1, "player_nickname": None}]}]) == {}


def _bronze(base):
    for tipo, ident, fixture in (
        ("partidos", "223_282", "partidos_223_282.json"),
        ("eventos", FINAL_COPA, f"eventos_{FINAL_COPA}.json"),
        ("alineaciones", FINAL_COPA, f"alineaciones_{FINAL_COPA}.json"),
    ):
        ruta = ruta_bronze(base, tipo, ident)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, ruta)


def _apodo(engine, nombre):
    with engine.connect() as conexion:
        return conexion.execute(
            select(modelo.jugador.c.apodo).where(modelo.jugador.c.nombre == nombre)
        ).scalar_one()


def test_el_pipeline_guarda_los_apodos(tmp_path):
    _bronze(tmp_path)
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)

    pipeline.transformar_partido(tmp_path, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_silver(engine, tmp_path, FINAL_COPA, COPA_AMERICA_2024)

    assert _apodo(engine, "Lautaro Javier Martínez") == "Lautaro Martínez"
    engine.dispose()


def test_rellenar_los_apodos_de_un_gold_ya_cargado(tmp_path):
    _bronze(tmp_path)
    engine = modelo.preparar_engine(create_engine("sqlite://"))
    modelo.crear_tablas(engine)
    pipeline.transformar_partido(tmp_path, FINAL_COPA, COPA_AMERICA_2024)
    pipeline.cargar_silver(engine, tmp_path, FINAL_COPA, COPA_AMERICA_2024)
    with modelo.preparar_engine(engine).begin() as conexion:
        conexion.execute(modelo.jugador.update().values(apodo=None))

    ficheros, apodos = rellenar_todos(engine, tmp_path)

    assert ficheros == 1 and apodos > 20
    assert _apodo(engine, "Lautaro Javier Martínez") == "Lautaro Martínez"
    engine.dispose()
