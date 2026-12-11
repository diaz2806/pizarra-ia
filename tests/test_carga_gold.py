"""Carga en Gold con el fixture de la final de la Euro 2024 (SQLite, sin red)."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError

from pizarra.gold import modelo
from pizarra.ingesta.gold import cargar_partido
from pizarra.ingesta.silver import (
    alineacion_silver,
    cambio_tactico_silver,
    eventos_silver,
)

FIXTURES = Path(__file__).parent / "fixtures"
FINAL = 3943043


def leer(nombre):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def crudo():
    return leer(f"eventos_{FINAL}.json")


@pytest.fixture(scope="module")
def final(crudo):
    """Los cuatro DataFrames de entrada, en el orden de `cargar_partido`."""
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

    # Para que un mal orden de borrado o de carga haga fallar los tests.
    @event.listens_for(engine, "connect")
    def activar_claves_ajenas(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    modelo.crear_tablas(engine)
    yield engine
    engine.dispose()


def consultar(engine, consulta):
    with modelo.preparar_engine(engine).connect() as conexion:
        return conexion.execute(consulta).fetchall()


def conteos(engine):
    return {
        tabla.name: consultar(engine, select(func.count()).select_from(tabla))[0][0]
        for tabla in modelo.metadata.sorted_tables
    }


def test_carga_la_final(engine, crudo, final):
    cargar_partido(engine, *final)

    total = conteos(engine)
    assert total["seleccion"] == 2
    assert total["partido"] == 1
    assert total["evento"] == 3304
    assert total["alineacion"] == 22
    assert total["cambio_tactico"] == len(final[3]) > 0

    [partido] = consultar(engine, select(modelo.partido))
    assert (partido.id, partido.fecha, partido.fase) == (FINAL, date(2024, 7, 14), "Final")
    assert (partido.local_id, partido.goles_local, partido.goles_visitante) == (772, 2, 1)

    jugadores = {e["player"]["id"] for e in crudo if "player" in e}
    jugadores |= set(final[2]["jugador_id"])
    assert jugadores <= {fila.id for fila in consultar(engine, select(modelo.jugador))}


def test_valores_de_los_eventos(engine, crudo, final):
    cargar_partido(engine, *final)
    filas = {fila.id: fila for fila in consultar(engine, select(modelo.evento))}

    for original in crudo:
        fila = filas[original["id"]]
        tipo = original["type"]["name"].removesuffix("*")
        clave = {"Goal Keeper": "goalkeeper", "50/50": "50_50"}.get(
            tipo, tipo.lower().replace(" ", "_")
        )
        detalle = original.get(clave, {})
        assert fila.subtipo == detalle.get("type", {}).get("name")
        assert fila.resultado == detalle.get("outcome", detalle.get("card", {})).get(
            "name"
        )
        assert fila.jugador_id == original.get("player", {}).get("id")
        receptor = detalle.get("recipient", detalle.get("replacement", {}))
        assert fila.receptor_id == receptor.get("id")
        assert fila.xg == detalle.get("statsbomb_xg")
        assert (fila.indice, fila.segundo) == (original["index"], original["second"])

    # Que las comprobaciones anteriores no pasen por estar todo vacío.
    assert any(f.subtipo == "Tackle" for f in filas.values())
    assert any(f.tipo == "Goal Keeper" and f.subtipo for f in filas.values())


def test_el_cambio_tactico_lleva_el_momento_de_su_evento(engine, crudo, final):
    cargar_partido(engine, *final)
    momentos = {e["id"]: (e["period"], e["minute"], e["second"]) for e in crudo}

    for fila in consultar(engine, select(modelo.cambio_tactico)):
        assert (fila.periodo, fila.minuto, fila.segundo) == momentos[fila.evento_id]


def test_cargar_dos_veces_no_duplica(engine, final):
    cargar_partido(engine, *final)
    primera = conteos(engine)

    cargar_partido(engine, *final)

    assert conteos(engine) == primera


def test_recargar_no_toca_otros_partidos(engine, final):
    partido_df, eventos, alineacion, cambios = final

    def otro_id(columna):
        return "x" + columna.str[1:]

    otro = (
        partido_df.assign(match_id=1),
        eventos.assign(id=otro_id(eventos["id"])),
        alineacion,
        cambios.assign(evento_id=otro_id(cambios["evento_id"])),
    )
    cargar_partido(engine, *final)
    cargar_partido(engine, *otro)
    antes = conteos(engine)

    cargar_partido(engine, *final)

    assert conteos(engine) == antes
    assert antes["partido"] == 2
    assert antes["evento"] == 2 * len(eventos)


def test_si_falla_se_conserva_lo_anterior(engine, final):
    partido_df, eventos, alineacion, cambios = final
    cargar_partido(engine, *final)
    antes = conteos(engine)

    repetida = pd.concat([alineacion, alineacion.head(1)])
    with pytest.raises(IntegrityError):
        cargar_partido(engine, partido_df, eventos, repetida, cambios)

    assert conteos(engine) == antes


def test_sin_cambios_tacticos(engine, final):
    partido_df, eventos, alineacion, cambios = final

    cargar_partido(engine, partido_df, eventos, alineacion, cambios.iloc[0:0])

    assert conteos(engine)["cambio_tactico"] == 0


def test_admite_la_url_de_conexion(tmp_path, final):
    url = f"sqlite:///{(tmp_path / 'gold.db').as_posix()}"
    engine = create_engine(url)
    modelo.crear_tablas(engine)

    cargar_partido(url, *final)

    assert conteos(engine)["evento"] == 3304
    engine.dispose()


def test_rechaza_mas_de_un_partido(engine, final):
    partido_df, *resto = final

    with pytest.raises(ValueError):
        cargar_partido(engine, pd.concat([partido_df, partido_df]), *resto)
