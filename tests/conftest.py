import pytest


@pytest.fixture(autouse=True)
def _logs_en_temporal(tmp_path_factory, monkeypatch):
    """Los tests no escriben en `logs/` del repositorio."""
    monkeypatch.setenv("PIZARRA_LOGS", str(tmp_path_factory.mktemp("logs")))
