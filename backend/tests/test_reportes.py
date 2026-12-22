import pytest

from conftest import como

HTML = "/api/reportes/rep-001/html"


@pytest.mark.parametrize("usuario", ["u-laura", "u-marta"])
def test_html_para_dueno_e_invitado(client, usuario):
    for resp in (client.get(HTML, headers=como(usuario)), client.get(HTML, params={"usuario_id": usuario})):
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/html")
        assert "SABRITAS FOOD PAIRING" in resp.text


@pytest.mark.parametrize("query, headers, codigo", [
    ("", {}, 401),
    ("?usuario_id=desconocido", {}, 401),
    ("?usuario_id=u-ruben", {}, 403),
    ("?usuario_id=u-diego", {}, 403),
    ("?usuario_id=u-laura", como("u-ruben"), 403),
    ("?usuario_id=u-laura", como("desconocido"), 401),
])
def test_html_requiere_permiso(client, query, headers, codigo):
    assert client.get(HTML + query, headers=headers).status_code == codigo


def test_reporte_inexistente(client):
    assert client.get("/api/reportes/inexistente/html", headers=como("u-laura")).status_code == 404


def test_reporte_compartido_hasta_la_ultima_invitacion(client, conn):
    with conn:
        conn.execute("DELETE FROM espacio_invitados WHERE espacio_id IN ('esp-001', 'esp-004')")
    # Marta conserva la invitación al espacio cerrado esp-005.
    assert client.get(HTML, headers=como("u-marta")).status_code == 200
    with conn:
        conn.execute("DELETE FROM espacio_invitados WHERE espacio_id = 'esp-005'")
    assert client.get(HTML, headers=como("u-marta")).status_code == 403
