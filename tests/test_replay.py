"""Motor de replay con la final de la Euro 2024 y casos mínimos."""

import json
from pathlib import Path

import pandas as pd
import pytest

from pizarra.ingesta.silver import eventos_silver
from pizarra.replay import FuenteEventos, ReplaySource

RUTA = Path(__file__).parent / "fixtures" / "eventos_3943043.json"


@pytest.fixture(scope="module")
def eventos():
    return eventos_silver(json.loads(RUTA.read_text(encoding="utf-8")))


def jugada(index, period, minute, second):
    return {
        "index": index,
        "period": period,
        "minute": minute,
        "second": second,
    }


def reproducir(eventos, **opciones):
    """Devuelve los eventos emitidos y las esperas pedidas, sin dormir de verdad."""
    esperas = []
    fuente = ReplaySource(eventos, dormir=esperas.append, **opciones)
    return list(fuente), esperas


def orden(evento):
    return (evento["period"], evento["minute"], evento["second"], evento["index"])


def test_salen_todos_los_eventos_de_la_final_en_orden(eventos):
    # Barajados, para que el orden lo ponga la fuente.
    emitidos, _ = reproducir(eventos.sample(frac=1, random_state=0))
    assert len(emitidos) == 3304
    assert [orden(e) for e in emitidos] == sorted(orden(e) for e in emitidos)
    assert {e["id"] for e in emitidos} == set(eventos["id"])


def test_la_suma_de_esperas_es_la_duracion_entre_la_velocidad(eventos):
    _, esperas = reproducir(eventos, velocidad=30)
    # `timestamp` es el reloj de cada parte: sirve de comprobación independiente.
    duracion = (
        pd.to_timedelta(eventos["timestamp"])
        .groupby(eventos["period"])
        .max()
        .sum()
        .total_seconds()
    )
    assert sum(esperas) == pytest.approx(duracion / 30, rel=0.01)
    assert min(esperas) > 0


def test_los_huecos_salen_como_none(eventos):
    primero = next(iter(ReplaySource(eventos)))
    assert primero["tipo"] == "Starting XI"
    assert primero["x"] is None
    assert primero["player_id"] is None


def test_empezar_desde_un_minuto(eventos):
    todos, _ = reproducir(eventos)
    emitidos, _ = reproducir(eventos, desde_minuto=45)
    assert emitidos[0]["minute"] == 45
    assert emitidos == todos[len(todos) - len(emitidos) :]


def test_desde_un_minuto_no_se_salta_el_principio_de_la_segunda_parte():
    eventos = pd.DataFrame(
        [jugada(1, 1, 10, 0), jugada(2, 1, 46, 0), jugada(3, 2, 45, 0)]
    )
    emitidos, esperas = reproducir(eventos, desde_minuto=46)
    assert [e["index"] for e in emitidos] == [2, 3]
    assert esperas == []


def test_espera_proporcional_y_sin_descanso():
    eventos = pd.DataFrame(
        [
            jugada(1, 1, 0, 0),
            jugada(2, 1, 0, 20),
            jugada(3, 1, 0, 20),  # a la vez que el anterior: no se espera
            jugada(4, 1, 47, 0),
            jugada(5, 2, 45, 0),  # cambio de parte: tampoco
            jugada(6, 2, 45, 50),
        ]
    )
    _, esperas = reproducir(eventos, velocidad=10)
    assert esperas == [2.0, 280.0, 5.0]


def test_espera_antes_de_entregar_cada_evento():
    pasos = []
    eventos = pd.DataFrame([jugada(1, 1, 0, 0), jugada(2, 1, 0, 30)])
    for evento in ReplaySource(eventos, velocidad=1, dormir=pasos.append):
        pasos.append(f"evento {evento['index']}")
    assert pasos == ["evento 1", 30.0, "evento 2"]


@pytest.mark.parametrize("velocidad", [0, -1])
def test_velocidad_no_valida(eventos, velocidad):
    with pytest.raises(ValueError):
        ReplaySource(eventos, velocidad=velocidad)


def test_replay_source_es_una_fuente_de_eventos(eventos):
    assert isinstance(ReplaySource(eventos), FuenteEventos)
    with pytest.raises(TypeError):
        FuenteEventos()
