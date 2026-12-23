from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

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


def solicitudes_simultaneas(client, *solicitudes):
    inicio = Barrier(len(solicitudes))

    def solicitar(solicitud):
        metodo, ruta, headers, datos = solicitud
        inicio.wait(timeout=5)
        return client.request(metodo, ruta, headers=headers, json=datos)

    with ThreadPoolExecutor(max_workers=len(solicitudes)) as executor:
        return list(executor.map(solicitar, solicitudes))
