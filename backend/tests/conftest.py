import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", tmp_path / "test.db")
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def conn(client):
    conexion = db.get_conn()
    try:
        yield conexion
    finally:
        conexion.close()


def como(usuario_id: str) -> dict:
    """Headers para actuar como un usuario del seed."""
    return {"X-User-Id": usuario_id}
