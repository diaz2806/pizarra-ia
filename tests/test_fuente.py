"""`FuenteDirecto` con lectores falsos que devuelven un partido cada vez más largo."""

import pandas as pd
import pytest

from pizarra.replay import FuenteEventos
from pizarra.replay.fuente import FuenteDirecto


def evento(identificador, minute, index):
    return {"id": identificador, "index": index, "period": 1, "minute": minute, "second": 0}


TODOS = [evento("a", 1, 1), evento("b", 5, 2), evento("c", 9, 3), evento("d", 12, 4)]


def lectores(vueltas):
    """Lectores que, en la vuelta n, devuelven `vueltas[n]` = (eventos, estado, estadísticas).

    La última vuelta se repite si se pide una más.
    """
    contador = {"n": 0}

    def actual():
        return vueltas[min(contador["n"], len(vueltas) - 1)]

    def leer_estado():
        return actual()[1]

    def leer_eventos():
        return None if actual()[0] is None else pd.DataFrame(actual()[0])

    def leer_estadisticas():
        # La vuelta termina al leer las estadísticas, lo último que lee la fuente.
        _, _, estadisticas = actual()
        contador["n"] += 1
        return estadisticas

    return leer_eventos, leer_estado, leer_estadisticas


def estado(codigo, minuto):
    return {"estado": codigo, "minuto": minuto}


def stats(minuto, tiros):
    return {"minuto": minuto, "segundo": 0, "periodo": 1, "por_seleccion": {"X": {"tiros": tiros}}}


def test_es_una_fuente_de_eventos():
    assert issubclass(FuenteDirecto, FuenteEventos)


def test_entrega_cada_evento_una_sola_vez_y_en_orden():
    vueltas = [
        (None, estado("NS", None), None),
        (TODOS[1::-1], estado("1H", 5), None),  # llegan desordenados
        (TODOS[:3], estado("1H", 9), None),
        (TODOS, estado("FT", 90), None),
    ]
    esperas = []
    fuente = FuenteDirecto(*lectores(vueltas), cada=7, dormir=esperas.append)

    assert [e["id"] for e in fuente] == ["a", "b", "c", "d"]
    assert esperas == [7, 7, 7]  # entre vueltas, no después de la última


def test_termina_con_cualquier_estado_final():
    for final in ("FT", "AET", "PEN"):
        fuente = FuenteDirecto(*lectores([(TODOS, estado(final, 120), None)]), dormir=pytest.fail)
        assert len(list(fuente)) == 4


def test_no_termina_en_el_descanso():
    vueltas = [(TODOS[:2], estado("HT", 45), None), (TODOS, estado("FT", 90), None)]
    esperas = []
    fuente = FuenteDirecto(*lectores(vueltas), dormir=esperas.append)
    assert len(list(fuente)) == 4
    assert len(esperas) == 1


def test_entregas_trae_estado_y_estadisticas_nuevas():
    primera, segunda = stats(5, 1), stats(9, 2)
    vueltas = [
        (TODOS[:1], estado("1H", 5), primera),
        (TODOS[:2], estado("1H", 9), primera),  # la misma instantánea: no se repite
        (TODOS[:3], estado("1H", 12), segunda),
        (TODOS, estado("FT", 90), segunda),
    ]
    fuente = FuenteDirecto(*lectores(vueltas), dormir=lambda s: None)

    clases = [(clase, dato.get("id") or dato.get("estado") or dato["minuto"])
              for clase, dato in fuente.entregas()]
    assert clases == [
        ("evento", "a"), ("estadisticas", 5), ("estado", "1H"),
        ("evento", "b"), ("estado", "1H"),
        ("evento", "c"), ("estadisticas", 9), ("estado", "1H"),
        ("evento", "d"), ("estado", "FT"),
    ]


def test_un_evento_entregado_no_se_altera_por_quien_lo_consume():
    vueltas = [(TODOS[:1], estado("1H", 5), None), (TODOS, estado("FT", 90), None)]
    fuente = FuenteDirecto(*lectores(vueltas), dormir=lambda s: None)
    recibidos = list(fuente)
    assert recibidos[0] == {"id": "a", "index": 1, "period": 1, "minute": 1, "second": 0}


def test_cada_debe_ser_positivo():
    with pytest.raises(ValueError):
        FuenteDirecto(None, None, None, cada=0)


def test_si_el_directo_deja_de_grabar_el_flujo_termina():
    """`scripts/directo.py` parado (cupo, un fallo): el SSE no se queda esperando siempre."""
    quieto = {"estado": "2H", "minuto": 63, "actualizado": "12:00"}
    vueltas = [(TODOS, quieto, None)] * 10
    fuente = FuenteDirecto(*lectores(vueltas), cada=5, dormir=lambda s: None, sin_noticias=20)

    estados = [dato for clase, dato in fuente.entregas() if clase == "estado"]

    assert estados[-1]["estado"] == "SIN_DATOS"
    assert all("actualizado" not in e for e in estados)
    assert len(estados) == 5  # 0, 5, 10, 15 s quieto y, a los 20, se da por parado


def test_en_el_descanso_no_se_da_por_parado():
    vueltas = [
        (TODOS, {"estado": "HT", "minuto": 45, "actualizado": str(n // 60)}, None)
        for n in range(0, 900, 5)
    ] + [(TODOS, {"estado": "FT", "minuto": 90, "actualizado": "fin"}, None)]
    fuente = FuenteDirecto(*lectores(vueltas), cada=5, dormir=lambda s: None)

    estados = [dato["estado"] for clase, dato in fuente.entregas() if clase == "estado"]

    assert "SIN_DATOS" not in estados and estados[-1] == "FT"
