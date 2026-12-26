import pytest


@pytest.fixture(autouse=True)
def _sin_modelo_xg_del_disco(monkeypatch):
    """Los tests no dependen de un `modelos/xg.joblib` que haya en la carpeta: sin
    modelo, `xg_propio` queda nulo. Los que lo necesitan lo pasan o lo parchean."""
    monkeypatch.setattr("pizarra.metricas.xg.cargar_modelo", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _logs_en_temporal(tmp_path_factory, monkeypatch):
    """Los tests no escriben en `logs/` del repositorio."""
    monkeypatch.setenv("PIZARRA_LOGS", str(tmp_path_factory.mktemp("logs")))
