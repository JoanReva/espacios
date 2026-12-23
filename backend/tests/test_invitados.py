from datetime import datetime, timezone

import pytest

from conftest import como, solicitudes_simultaneas

ESPACIO = "/api/espacios/esp-001"
INVITADOS = f"{ESPACIO}/invitados"
DUENA = como("u-laura")
RUBEN = como("u-ruben")
DATOS = {"usuario_id": "u-ruben"}


def test_invitar_concede_acceso_solo_al_espacio_indicado(client, conn):
    mensajes = f"{ESPACIO}/mensajes"
    reporte = "/api/reportes/rep-001/html"
    anterior = client.post(mensajes, headers=DUENA, json={"texto": "Antes de invitar"})
    assert anterior.status_code == 201
    for ruta in (ESPACIO, mensajes, reporte):
        assert client.get(ruta, headers=RUBEN).status_code == 403
    assert client.get("/api/espacios", headers=RUBEN).json() == []
    antes = client.get(ESPACIO, headers=DUENA).json()
    workspace = client.get("/api/workspace", headers=DUENA).json()
    inicio = datetime.now(timezone.utc).replace(microsecond=0)

    resp = client.post(INVITADOS, headers=DUENA, json=DATOS)
    assert resp.status_code == 201
    invitado = resp.json()
    fecha = invitado["invitado_en"]
    assert inicio <= datetime.strptime(fecha, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)
    assert invitado == {"id": "u-ruben", "nombre": "Rubén Ortega", "empresa": "Walmart", "invitado_en": fecha}
    assert conn.execute(
        "SELECT invitado_en FROM espacio_invitados WHERE espacio_id = ? AND usuario_id = ?",
        ("esp-001", "u-ruben"),
    ).fetchone()[0] == fecha
    assert client.get(ESPACIO, headers=RUBEN).json() == {**antes, "invitados": [*antes["invitados"], invitado]}
    assert client.get("/api/workspace", headers=DUENA).json() == workspace
    assert [e["id"] for e in client.get("/api/espacios", headers=RUBEN).json()] == ["esp-001"]
    assert client.get(reporte, headers=RUBEN).status_code == 200
    assert client.get("/api/espacios/esp-005", headers=RUBEN).status_code == 403
    assert client.get(mensajes, headers=RUBEN).json() == [anterior.json()]
    assert client.post(mensajes, headers=RUBEN, json={"texto": "Ya entré"}).status_code == 201
    assert client.post(INVITADOS, headers=RUBEN, json={"usuario_id": "u-elena"}).status_code == 403


@pytest.mark.parametrize(("headers", "datos", "estado"), [
    ({}, DATOS, 401),
    (como("desconocido"), DATOS, 401),
    (como("u-marta"), DATOS, 403),
    (RUBEN, DATOS, 403),
    (como("u-diego"), DATOS, 403),
    (como("u-diego"), {"usuario_id": "inexistente"}, 403),
    (DUENA, {"usuario_id": "inexistente"}, 404),
    (DUENA, {"usuario_id": ""}, 404),
    (DUENA, {"usuario_id": "   "}, 404),
    (DUENA, {"usuario_id": "u-laura"}, 422),
    (DUENA, {"usuario_id": "u-diego"}, 422),
    (DUENA, None, 422),
    (DUENA, {}, 422),
    (DUENA, {"usuario_id": None}, 422),
    (DUENA, {"usuario_id": 123}, 422),
    (DUENA, {"usuario_id": "u-marta"}, 409),
])
def test_invitacion_rechazada_no_modifica_participantes(client, conn, headers, datos, estado):
    consulta = "SELECT * FROM espacio_invitados ORDER BY espacio_id, usuario_id"
    antes = conn.execute(consulta).fetchall()
    resp = client.post(INVITADOS, headers=headers, json=datos)
    assert resp.status_code == estado
    if estado == 404:
        assert resp.json()["detail"] == "Usuario invitado no encontrado"
    assert conn.execute(consulta).fetchall() == antes


def test_invitar_en_espacio_inexistente(client):
    resp = client.post("/api/espacios/inexistente/invitados", headers=DUENA, json=DATOS)
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Espacio no encontrado"


def test_duplicado_conserva_fecha_y_permite_otros_workspaces(client, monkeypatch):
    alta = client.post(INVITADOS, headers=DUENA, json=DATOS)
    assert alta.status_code == 201
    monkeypatch.setattr("app.routers.espacios.ahora", lambda: "2099-01-01T00:00:00Z")
    assert client.post(INVITADOS, headers=DUENA, json=DATOS).status_code == 409
    assert client.post("/api/espacios/esp-008/invitados", headers=como("u-diego"), json=DATOS).status_code == 201
    assert {e["id"] for e in client.get("/api/espacios", headers=RUBEN).json()} == {"esp-001", "esp-008"}
    invitados = client.get(ESPACIO, headers=DUENA).json()["invitados"]
    assert [i for i in invitados if i["id"] == "u-ruben"] == [alta.json()]


def test_invitar_en_cerrado_conserva_historial_y_cierre(client):
    mensajes = f"{ESPACIO}/mensajes"
    previo = client.post(mensajes, headers=DUENA, json={"texto": "Historial"})
    assert previo.status_code == 201
    cerrado = client.post(f"{ESPACIO}/cerrar", headers=DUENA).json()
    resp = client.post(INVITADOS, headers=DUENA, json=DATOS)
    assert resp.status_code == 201
    assert client.get(ESPACIO, headers=RUBEN).json() == {**cerrado, "invitados": [*cerrado["invitados"], resp.json()]}
    assert client.get(mensajes, headers=RUBEN).json() == [previo.json()]
    assert client.post(mensajes, headers=RUBEN, json={"texto": "Después"}).status_code == 409
    assert client.get("/api/reportes/rep-001/html", headers=RUBEN).status_code == 200


@pytest.mark.parametrize("otro", ["u-ruben", "u-carlos"])
def test_invitaciones_simultaneas(client, otro):
    respuestas = solicitudes_simultaneas(
        client, (INVITADOS, DUENA, DATOS), (INVITADOS, DUENA, {"usuario_id": otro}),
    )
    assert sorted(r.status_code for r in respuestas) == ([201, 409] if otro == "u-ruben" else [201, 201])
    invitados = client.get(ESPACIO, headers=DUENA).json()["invitados"]
    assert sorted(i["id"] for i in invitados) == sorted({"u-marta", "u-ruben", otro})
    assert all(r.json() in invitados for r in respuestas if r.status_code == 201)


def test_cierre_e_invitacion_simultaneos(client):
    cierre, alta = solicitudes_simultaneas(client, (f"{ESPACIO}/cerrar", DUENA, None), (INVITADOS, DUENA, DATOS))
    assert cierre.status_code == 200
    assert alta.status_code == 201
    detalle = client.get(ESPACIO, headers=RUBEN).json()
    assert detalle["estatus"] == "cerrado"
    assert detalle["cerrado_en"] == cierre.json()["cerrado_en"]
    assert alta.json() in detalle["invitados"]
