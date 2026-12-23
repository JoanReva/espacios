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


def test_reporte_compartido_hasta_la_ultima_invitacion(client):
    # La última autorización de Marta procede de un espacio cerrado.
    marta = como("u-marta")
    for espacio, estado_html in [("esp-001", 200), ("esp-004", 200), ("esp-005", 403)]:
        ruta = f"/api/espacios/{espacio}"
        assert client.get(ruta, headers=marta).status_code == 200
        assert client.delete(f"{ruta}/invitados/u-marta", headers=como("u-laura")).status_code == 204
        assert client.get(ruta, headers=marta).status_code == 403
        assert client.get(f"{ruta}/mensajes", headers=marta).status_code == 403
        assert client.get(HTML, headers=marta).status_code == estado_html
        assert client.get(HTML, params={"usuario_id": "u-marta"}).status_code == estado_html
