"""La exportación de prueba que usa el recorrido del front (`app/scripts/demo.mjs`)."""

import json

from pizarra.api.respuestas import clave
from tests import exportar_demo_prueba as prueba


def test_exporta_la_final_con_lo_que_espera_el_front(tmp_path):
    manifiesto = prueba.exportar_final(tmp_path)

    assert manifiesto["partidos"] == 1
    replay = json.loads((tmp_path / f"api/partidos/{prueba.FINAL}/replay.json").read_text("utf-8"))
    assert sum(m["evento"] == "explicacion" for m in replay) == 1
    guardadas = json.loads((tmp_path / f"respuestas/{prueba.FINAL}.json").read_text("utf-8"))
    assert list(guardadas) == [clave(prueba.CON_RESPUESTA_PARTIDO)]
    assert clave(prueba.SIN_RESPUESTA_PARTIDO) not in guardadas
    torneo = json.loads((tmp_path / "respuestas/0.json").read_text("utf-8"))
    assert list(torneo) == [clave(prueba.CON_RESPUESTA_TORNEO)]
