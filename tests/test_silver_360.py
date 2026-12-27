"""Silver, Gold y pipeline de los datos 360 (ADR 0018), con un fixture recortado."""

import json
import logging
import shutil
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select

from pizarra.gold import modelo
from pizarra.ingesta import pipeline
from pizarra.ingesta.bronze import ruta_bronze
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    areas_360_silver,
    cambio_tactico_silver,
    eventos_silver,
    fotos_360_silver,
)

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043
PASE = "9e7d4081-2230-4b76-af41-3b00d2cd6ab8"
RECEPCION = "fce8cc2d-8365-40ed-bae9-70578940b3ff"


def leer(nombre):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def frames():
    return leer(f"frames360_{FINAL}.json")


def test_fotos_una_fila_por_jugador_visible(frames):
    fotos = fotos_360_silver(frames)

    assert list(fotos.columns) == [
        "evento_id", "orden", "companero", "actor", "portero", "x", "y",
    ]
    assert fotos["evento_id"].value_counts().to_dict() == {PASE: 5, RECEPCION: 4}
    pase = fotos[fotos["evento_id"] == PASE].set_index("orden")
    assert pase.loc[0, ["companero", "actor", "portero"]].tolist() == [True, True, True]
    assert pase.loc[3, ["companero", "actor", "portero"]].tolist() == [False, False, False]
    assert (pase.loc[3, "x"], pase.loc[3, "y"]) == (30.2, 41.0)


def test_el_actor_esta_donde_el_evento(frames):
    """Las coordenadas 360 usan el mismo campo 120×80 que los eventos."""
    eventos = eventos_silver(leer(f"eventos_{FINAL}.json")).set_index("id")
    fotos = fotos_360_silver(frames)
    actores = fotos[fotos["actor"]]

    assert len(actores) == 2
    for _, actor in actores.iterrows():
        evento = eventos.loc[actor["evento_id"]]
        assert actor["x"] == pytest.approx(evento["x"], abs=0.1)
        assert actor["y"] == pytest.approx(evento["y"], abs=0.1)


def test_areas_pares_de_coordenadas(frames):
    areas = areas_360_silver(frames).set_index("evento_id")

    assert areas.loc[PASE, "poligono"] == [[0.0, 80.0], [0.0, 0.0], [62.5, 0.0], [70.0, 80.0]]
    assert len(areas) == 2


def test_acepta_el_diccionario_por_id(frames):
    como_dict = {foto["event_uuid"]: foto for foto in frames}
    sin_uuid = {clave: {k: v for k, v in foto.items() if k != "event_uuid"}
                for clave, foto in como_dict.items()}

    assert fotos_360_silver(sin_uuid).equals(fotos_360_silver(frames))


@pytest.mark.parametrize("vacio", [None, [], {}])
def test_sin_360_salen_tablas_vacias_validas(vacio):
    fotos = fotos_360_silver(vacio)
    areas = areas_360_silver(vacio)

    assert fotos.empty and "evento_id" in fotos
    assert areas.empty and list(areas.columns) == ["evento_id", "poligono"]


# --- Gold ---


@pytest.fixture(scope="module")
def silver(frames):
    crudo = leer(f"eventos_{FINAL}.json")
    partido = next(p for p in leer("partidos_55_282.json") if p["match_id"] == FINAL)
    partido_df = pd.DataFrame(
        [
            {
                "match_id": partido["match_id"],
                "match_date": partido["match_date"],
                "competition_stage": partido["competition_stage"]["name"],
                "home_team_id": partido["home_team"]["home_team_id"],
                "home_team": partido["home_team"]["home_team_name"],
                "away_team_id": partido["away_team"]["away_team_id"],
                "away_team": partido["away_team"]["away_team_name"],
                "home_score": partido["home_score"],
                "away_score": partido["away_score"],
            }
        ]
    )
    return (
        partido_df,
        eventos_silver(crudo),
        alineacion_silver(crudo),
        cambio_tactico_silver(crudo),
    )


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def contar(engine, tabla):
    with modelo.preparar_engine(engine).connect() as conexion:
        return conexion.execute(select(func.count()).select_from(tabla)).scalar()


def test_gold_carga_fotos_y_areas(engine, silver, frames):
    cargar_partido(
        engine, *silver,
        fotos_360_df=fotos_360_silver(frames), areas_360_df=areas_360_silver(frames),
    )

    assert contar(engine, modelo.foto_360) == 9
    assert contar(engine, modelo.area_visible_360) == 2
    with modelo.preparar_engine(engine).connect() as conexion:
        [area] = conexion.execute(
            select(modelo.area_visible_360).where(modelo.area_visible_360.c.evento_id == PASE)
        ).fetchall()
    assert area.partido_id == FINAL
    assert area.poligono[1] == [0.0, 0.0]


def test_gold_recargar_no_duplica(engine, silver, frames):
    for _ in range(2):
        cargar_partido(
            engine, *silver,
            fotos_360_df=fotos_360_silver(frames), areas_360_df=areas_360_silver(frames),
        )

    assert contar(engine, modelo.foto_360) == 9
    assert contar(engine, modelo.area_visible_360) == 2


def test_gold_un_partido_sin_360_carga_igual(engine, silver):
    cargar_partido(engine, *silver)

    assert contar(engine, modelo.evento) == 3304
    assert contar(engine, modelo.foto_360) == 0
    assert contar(engine, modelo.area_visible_360) == 0


def test_gold_carga_por_lotes(engine, silver, monkeypatch):
    from pizarra.ingesta import gold

    monkeypatch.setattr(gold, "LOTE_360", 2)
    frames = [
        {
            "event_uuid": PASE,
            "visible_area": [0, 0, 1, 1],
            "freeze_frame": [
                {"teammate": bool(i % 2), "actor": i == 0, "keeper": False, "location": [i, i]}
                for i in range(7)
            ],
        }
    ]
    cargar_partido(engine, *silver, fotos_360_df=fotos_360_silver(frames))

    assert contar(engine, modelo.foto_360) == 7


# --- Pipeline ---


@pytest.fixture
def base(tmp_path):
    for tipo, identificador, fixture in (
        ("partidos", "55_282", "partidos_55_282.json"),
        ("eventos", FINAL, f"eventos_{FINAL}.json"),
    ):
        destino = ruta_bronze(tmp_path, tipo, identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, destino)
    return tmp_path


def poner_360(base):
    destino = ruta_bronze(base, "frames360", FINAL)
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / f"frames360_{FINAL}.json", destino)


def test_pipeline_lleva_el_360_hasta_gold(base, engine):
    poner_360(base)

    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    assert contar(engine, modelo.foto_360) == 9
    assert contar(engine, modelo.area_visible_360) == 2


def test_pipeline_sin_fichero_360_carga_sin_filas(base, engine):
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    assert contar(engine, modelo.evento) == 3304
    assert contar(engine, modelo.foto_360) == 0


def test_pipeline_olvida_el_silver_360_si_desaparece_el_bronze(base, engine):
    poner_360(base)
    pipeline.transformar_partido(base, FINAL)
    ruta_bronze(base, "frames360", FINAL).unlink()

    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    assert contar(engine, modelo.foto_360) == 0


def test_calidad_avisa_si_un_partido_de_la_euro_no_tiene_360(base, engine, caplog):
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    with caplog.at_level(logging.WARNING, logger=pipeline.__name__):
        pipeline.comprobar_calidad(engine, partidos_esperados=1)

    assert f"sin datos 360: [{FINAL}]" in caplog.text


def test_calidad_no_avisa_si_tiene_360(base, engine, caplog):
    poner_360(base)
    pipeline.transformar_partido(base, FINAL)
    pipeline.cargar_silver(engine, base, FINAL)

    with caplog.at_level(logging.WARNING, logger=pipeline.__name__):
        pipeline.comprobar_calidad(engine, partidos_esperados=1)

    assert "360" not in caplog.text


def test_una_foto_girada_se_pone_en_el_sentido_de_su_evento():
    """En la final real, 166 de 2882 fotos vienen giradas 180° respecto a su evento."""
    import pandas as pd

    from pizarra.ingesta.silver import areas_360_silver, fotos_360_silver, fotos_volteadas

    frames = [
        {  # actor en el simétrico del evento (100, 20): girada
            "event_uuid": "girada",
            "visible_area": [10.0, 10.0, 30.0, 10.0, 30.0, 70.0],
            "freeze_frame": [
                {"teammate": True, "actor": True, "keeper": False, "location": [20.0, 60.0]},
                {"teammate": False, "actor": False, "keeper": False, "location": [25.0, 55.0]},
            ],
        },
        {  # actor donde el evento: bien
            "event_uuid": "bien",
            "visible_area": [],
            "freeze_frame": [
                {"teammate": True, "actor": True, "keeper": False, "location": [50.0, 40.0]},
            ],
        },
        {  # sin actor: no se puede saber, se deja
            "event_uuid": "sin_actor",
            "visible_area": [],
            "freeze_frame": [
                {"teammate": False, "actor": False, "keeper": False, "location": [5.0, 5.0]},
            ],
        },
    ]
    eventos = pd.DataFrame(
        {"id": ["girada", "bien", "sin_actor"], "x": [100.0, 50.0, 60.0], "y": [20.0, 40.0, 40.0]}
    )

    volteadas = fotos_volteadas(frames, eventos)
    fotos = fotos_360_silver(frames, volteadas)
    areas = areas_360_silver(frames, volteadas)

    assert volteadas == {"girada"}
    girada = fotos[fotos.evento_id == "girada"][["x", "y"]].values.tolist()
    assert girada == [[100.0, 20.0], [95.0, 25.0]]
    assert fotos[fotos.evento_id == "sin_actor"][["x", "y"]].values.tolist() == [[5.0, 5.0]]
    assert areas.set_index("evento_id").loc["girada", "poligono"] == [
        [110.0, 70.0], [90.0, 70.0], [90.0, 10.0]
    ]
    assert fotos_volteadas(frames, None) == frozenset()
