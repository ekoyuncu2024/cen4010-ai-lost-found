import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def client(tmp_path, monkeypatch):
    db=tmp_path/"test.db"
    monkeypatch.setenv("LOSTFOUND_DB",str(db))
    import app.config as cfg
    object.__setattr__(cfg.SETTINGS,"database_path",str(db))
    from app.main import app
    return TestClient(app)
