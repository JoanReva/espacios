import pytest

from conftest import como


def conteos(conn):
    return tuple(conn.execute(
        "SELECT (SELECT COUNT(*) FROM espacios), (SELECT COUNT(*) FROM espacio_invitados)"
    ).fetchone())


@pytest.mark.parametrize("reporte", [{}, {"reporte_id": "inexistente"}, {"reporte_id": "rep-004"}])
def test_reporte_debe_pertenecer_al_workspace(client, conn, reporte):
    antes = conteos(conn)
    datos = {"nombre": "Campaña", "invitados": ["u-marta"], **reporte}
    resp = client.post("/api/espacios", headers=como("u-laura"), json=datos)
    assert resp.status_code == 422
    assert conteos(conn) == antes


def test_relacion_historica_invalida_no_expone_reporte(client, conn):
    with conn:
        conn.execute("UPDATE espacios SET reporte_id = 'rep-004' WHERE id = 'esp-001'")
    for usuario in ("u-marta", "u-laura"):
        headers = como(usuario)
        detalle = client.get("/api/espacios/esp-001", headers=headers)
        assert detalle.status_code == 200
        assert detalle.json()["reporte"] is None
        assert client.get("/api/reportes/rep-004/html", headers=headers).status_code == 403
