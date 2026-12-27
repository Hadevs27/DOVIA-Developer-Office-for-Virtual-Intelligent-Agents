"""Shared pytest fixtures: isolated DOVIA data dir + FastAPI TestClient."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "dovia-data"
    monkeypatch.setenv("DOVIA_DATA_DIR", str(data_dir))
    from dovia.config import get_settings

    get_settings.cache_clear()
    from dovia import db as db_module

    db_module.reset_engine_for_tests()
    yield data_dir
    db_module.reset_engine_for_tests()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env, tmp_path):
    from fastapi.testclient import TestClient

    from dovia.api import create_app
    from dovia.config import get_settings

    app = create_app(get_settings())
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def workspace(tmp_path):
    ws = tmp_path / "proj"
    ws.mkdir()
    (ws / "README.md").write_text("# Demo\n", encoding="utf-8")
    return ws
