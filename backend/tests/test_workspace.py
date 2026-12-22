from conftest import como


def test_sin_header_regresa_401(client):
    resp = client.get("/api/workspace")
    assert resp.status_code == 401


def test_cliente_no_ve_workspace(client):
    resp = client.get("/api/workspace", headers=como("u-marta"))
    assert resp.status_code == 403


def test_dueno_ve_su_workspace(client):
    resp = client.get("/api/workspace", headers=como("u-laura"))
    assert resp.status_code == 200
    datos = resp.json()
    assert datos["id"] == "ws-pepsi"
    assert datos["nombre"] == "Pepsi México"


def abiertos(client, usuario):
    resp = client.get("/api/workspace", headers=como(usuario))
    assert resp.status_code == 200
    return resp.json()["espacios_abiertos"]


def test_metrica_espacios_abiertos(client):
    assert (abiertos(client, "u-laura"), abiertos(client, "u-diego")) == (4, 2)


def test_alta_solo_incrementa_su_workspace(client):
    resp = client.post("/api/espacios", headers=como("u-laura"),
                       json={"nombre": "Campaña", "reporte_id": "rep-001"})
    assert resp.status_code == 201
    assert (abiertos(client, "u-laura"), abiertos(client, "u-diego")) == (5, 2)
