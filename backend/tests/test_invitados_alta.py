import pytest

from conftest import como


@pytest.mark.parametrize("invalido, codigo", [("inexistente", 404), ("u-diego", 422)])
@pytest.mark.parametrize("primero", [True, False])
def test_invitado_invalido_cancela_el_alta(client, conn, invalido, codigo, primero):
    invitados = [invalido, "u-marta"] if primero else ["u-marta", invalido]
    datos = {"nombre": "Campaña", "reporte_id": "rep-001", "invitados": invitados}
    resp = client.post("/api/espacios", headers=como("u-laura"), json=datos)
    assert resp.status_code == codigo
    assert conn.execute("SELECT COUNT(*) FROM espacios").fetchone()[0] == 10
    assert conn.execute("SELECT COUNT(*) FROM espacio_invitados").fetchone()[0] == 11


def test_claves_foraneas_activas(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("opciones", [{}, {"invitados": []}, {"invitados": ["u-marta", "u-sofia"]}])
def test_alta_con_invitados_opcionales(client, opciones):
    datos = {"nombre": "Campaña", "reporte_id": "rep-001", **opciones}
    headers = como("u-laura")
    resp = client.post("/api/espacios", headers=headers, json=datos)
    assert resp.status_code == 201
    detalle = client.get(f"/api/espacios/{resp.json()['id']}", headers=headers).json()
    assert detalle["estatus"] == "abierto"
    assert detalle["cerrado_en"] is None
    assert sorted(i["id"] for i in detalle["invitados"]) == opciones.get("invitados", [])
