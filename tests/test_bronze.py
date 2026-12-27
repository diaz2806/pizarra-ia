"""Tests de la capa Bronze, sin red: ``statsbombpy`` va mockeado."""

import json
from unittest.mock import patch

import pytest

from pizarra.ingesta import bronze

# Como en statsbombpy con fmt='dict': diccionarios indexados por id.
PARTIDOS = {
    30: {"match_id": 30},
    10: {"match_id": 10},
    20: {"match_id": 20},
}
EVENTOS = {"uuid-1": {"id": "uuid-1", "player": "Dani Olmo", "location": [60.0, 40.0]}}
ALINEACIONES = {"772": {"team_name": "España", "lineup": []}}
FRAMES = [{"event_uuid": "uuid-1", "freeze_frame": []}]


@pytest.fixture
def sb():
    with patch.object(bronze, "sb") as falso:
        falso.matches.return_value = PARTIDOS
        falso.events.return_value = EVENTOS
        falso.lineups.return_value = ALINEACIONES
        falso.frames.return_value = FRAMES
        yield falso


def leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def test_descargar_partidos_guarda_en_su_ruta(tmp_path, sb):
    assert bronze.descargar_partidos(tmp_path, 55, 282) == [10, 20, 30]

    ruta = tmp_path / "bronze" / "partidos" / "55_282.json"
    assert leer(ruta) == {str(clave): valor for clave, valor in PARTIDOS.items()}
    sb.matches.assert_called_once_with(competition_id=55, season_id=282, fmt="dict")


def test_descargar_partido_guarda_el_json_tal_cual(tmp_path, sb):
    rutas = bronze.descargar_partido(tmp_path, 10)

    assert rutas == {
        tipo: tmp_path / "bronze" / tipo / "10.json"
        for tipo in ("eventos", "alineaciones", "frames360")
    }
    assert leer(rutas["eventos"]) == EVENTOS
    assert leer(rutas["alineaciones"]) == ALINEACIONES
    assert leer(rutas["frames360"]) == FRAMES
    sb.events.assert_called_once_with(match_id=10, fmt="dict")
    sb.lineups.assert_called_once_with(match_id=10, fmt="dict")
    sb.frames.assert_called_once_with(match_id=10, fmt="dict")


def test_no_vuelve_a_descargar_lo_que_existe(tmp_path, sb):
    for _ in range(2):
        assert bronze.descargar_partidos(tmp_path, 55, 282) == [10, 20, 30]
        bronze.descargar_partido(tmp_path, 10)

    for llamada in (sb.matches, sb.events, sb.lineups, sb.frames):
        assert llamada.call_count == 1


def test_solo_descarga_lo_que_falta(tmp_path, sb):
    rutas = bronze.descargar_partido(tmp_path, 10)
    rutas["frames360"].unlink()

    bronze.descargar_partido(tmp_path, 10)

    assert sb.events.call_count == 1
    assert sb.lineups.call_count == 1
    assert sb.frames.call_count == 2


def test_un_fallo_no_deja_fichero_y_se_reintenta(tmp_path, sb):
    sb.frames.side_effect = [ConnectionError, FRAMES]
    ruta = bronze.ruta_bronze(tmp_path, "frames360", 10)

    with pytest.raises(ConnectionError):
        bronze.descargar_partido(tmp_path, 10)
    assert not ruta.exists()

    bronze.descargar_partido(tmp_path, 10)
    assert leer(ruta) == FRAMES


def test_linea_de_comandos_respeta_el_limite(tmp_path, sb):
    bronze.main(["--limite", "2", "--base", str(tmp_path)])

    eventos = tmp_path / "bronze" / "eventos"
    assert sorted(ruta.name for ruta in eventos.iterdir()) == ["10.json", "20.json"]


class _Error404(Exception):
    """Como el HTTPError de requests con el que statsbombpy avisa de un 404."""

    def __init__(self, codigo=404):
        super().__init__(f"{codigo} Client Error")
        self.response = type("Respuesta", (), {"status_code": codigo})()


def test_un_partido_sin_360_se_descarga_igual(tmp_path, sb):
    sb.frames.side_effect = _Error404()

    rutas = bronze.descargar_partido(tmp_path, 10)

    assert set(rutas) == {"eventos", "alineaciones"}
    assert not bronze.ruta_bronze(tmp_path, "frames360", 10).exists()


def test_otro_error_al_bajar_el_360_no_se_esconde(tmp_path, sb):
    sb.frames.side_effect = _Error404(500)

    with pytest.raises(_Error404):
        bronze.descargar_partido(tmp_path, 10)


def test_solo_los_tipos_pedidos(tmp_path, sb):
    assert set(bronze.descargar_partido(tmp_path, 10, tipos=("eventos",))) == {"eventos"}
    sb.frames.assert_not_called()
