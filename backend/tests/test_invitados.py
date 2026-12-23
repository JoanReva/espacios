from datetime import datetime, timezone

import pytest

from conftest import como, solicitudes_simultaneas

ESPACIO = "/api/espacios/esp-001"
INVITADOS = f"{ESPACIO}/invitados"
DUENA = como("u-laura")
RUBEN = como("u-ruben")
DATOS = {"usuario_id": "u-ruben"}
MARTA = como("u-marta")
BAJA_MARTA = ("DELETE", f"{INVITADOS}/u-marta", DUENA, None)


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
        client, ("POST", INVITADOS, DUENA, DATOS), ("POST", INVITADOS, DUENA, {"usuario_id": otro}),
    )
    assert sorted(r.status_code for r in respuestas) == ([201, 409] if otro == "u-ruben" else [201, 201])
    invitados = client.get(ESPACIO, headers=DUENA).json()["invitados"]
    assert sorted(i["id"] for i in invitados) == sorted({"u-marta", "u-ruben", otro})
    assert all(r.json() in invitados for r in respuestas if r.status_code == 201)


def test_cierre_e_invitacion_simultaneos(client):
    cierre, alta = solicitudes_simultaneas(
        client, ("POST", f"{ESPACIO}/cerrar", DUENA, None), ("POST", INVITADOS, DUENA, DATOS),
    )
    assert cierre.status_code == 200
    assert alta.status_code == 201
    detalle = client.get(ESPACIO, headers=RUBEN).json()
    assert detalle["estatus"] == "cerrado"
    assert detalle["cerrado_en"] == cierre.json()["cerrado_en"]
    assert alta.json() in detalle["invitados"]


@pytest.mark.parametrize("estatus", ["abierto", "cerrado"])
def test_baja_revoca_acceso_sin_alterar_el_espacio(client, estatus):
    if estatus == "cerrado":
        assert client.post(f"{ESPACIO}/cerrar", headers=DUENA).status_code == 200
    antes = client.get(ESPACIO, headers=DUENA).json()
    workspace = client.get("/api/workspace", headers=DUENA).json()
    assert client.post(INVITADOS, headers=DUENA, json=DATOS).status_code == 201
    lista = f"/api/espacios?estatus={estatus}"
    assert [e["id"] for e in client.get(lista, headers=RUBEN).json()] == ["esp-001"]
    recursos = (ESPACIO, f"{ESPACIO}/mensajes", "/api/reportes/rep-001/html")
    for ruta in recursos:
        assert client.get(ruta, headers=RUBEN).status_code == 200

    baja = client.delete(f"{INVITADOS}/u-ruben", headers=DUENA)
    assert baja.status_code == 204
    assert baja.content == b""
    assert client.get(lista, headers=RUBEN).json() == []
    for ruta in recursos:
        assert client.get(ruta, headers=RUBEN).status_code == 403
    assert client.post(f"{ESPACIO}/mensajes", headers=RUBEN, json={"texto": "Después"}).status_code == 403
    assert client.get(ESPACIO, headers=MARTA).json() == antes
    assert client.get("/api/workspace", headers=DUENA).json() == workspace
    assert client.delete(f"{INVITADOS}/u-ruben", headers=DUENA).status_code == 404


@pytest.mark.parametrize(("headers", "espacio", "destino", "estado"), [
    ({}, "esp-001", "u-marta", 401),
    (como("desconocido"), "esp-001", "u-marta", 401),
    (MARTA, "esp-001", "u-marta", 403),
    (como("u-sofia"), "esp-003", "u-carlos", 403),
    (RUBEN, "esp-001", "u-marta", 403),
    (como("u-diego"), "esp-001", "u-marta", 403),
    (como("u-diego"), "esp-001", "inexistente", 403),
    (DUENA, "inexistente", "u-marta", 404),
    (DUENA, "esp-001", "u-ruben", 404),
    (DUENA, "esp-001", "inexistente", 404),
    (DUENA, "esp-001", "u-laura", 404),
])
def test_baja_rechazada_no_modifica_invitaciones(client, conn, headers, espacio, destino, estado):
    consulta = "SELECT * FROM espacio_invitados ORDER BY espacio_id, usuario_id"
    antes = conn.execute(consulta).fetchall()
    resp = client.delete(f"/api/espacios/{espacio}/invitados/{destino}", headers=headers)
    assert resp.status_code == estado
    if estado == 404:
        esperado = "Espacio no encontrado" if espacio == "inexistente" else "El cliente no está invitado a este espacio"
        assert resp.json()["detail"] == esperado
    assert conn.execute(consulta).fetchall() == antes


@pytest.mark.parametrize("otro", ["u-marta", "u-ruben"])
def test_bajas_simultaneas(client, otro):
    assert client.post(INVITADOS, headers=DUENA, json=DATOS).status_code == 201
    respuestas = solicitudes_simultaneas(client, BAJA_MARTA, ("DELETE", f"{INVITADOS}/{otro}", DUENA, None))
    repetida = otro == "u-marta"
    assert sorted(r.status_code for r in respuestas) == ([204, 404] if repetida else [204, 204])
    invitados = client.get(ESPACIO, headers=DUENA).json()["invitados"]
    assert [i["id"] for i in invitados] == (["u-ruben"] if repetida else [])


def test_baja_y_envio_simultaneos(client):
    ruta = f"{ESPACIO}/mensajes"
    baja, envio = solicitudes_simultaneas(client, BAJA_MARTA, ("POST", ruta, MARTA, {"texto": "En paralelo"}))
    assert baja.status_code == 204
    assert envio.status_code in (201, 403)
    assert client.get(ruta, headers=DUENA).json() == ([envio.json()] if envio.status_code == 201 else [])
    assert client.post(ruta, headers=MARTA, json={"texto": "Después"}).status_code == 403


def test_baja_y_cierre_simultaneos(client):
    baja, cierre = solicitudes_simultaneas(client, BAJA_MARTA, ("POST", f"{ESPACIO}/cerrar", DUENA, None))
    assert baja.status_code == 204
    assert cierre.status_code == 200
    detalle = client.get(ESPACIO, headers=DUENA).json()
    assert detalle["estatus"] == "cerrado"
    assert detalle["cerrado_en"] == cierre.json()["cerrado_en"]
    assert detalle["invitados"] == []


def test_baja_y_alta_simultaneas(client):
    alta = ("POST", INVITADOS, DUENA, {"usuario_id": "u-marta"})
    baja, invitacion = solicitudes_simultaneas(client, BAJA_MARTA, alta)
    assert baja.status_code == 204
    assert invitacion.status_code in (201, 409)
    invitados = client.get(ESPACIO, headers=DUENA).json()["invitados"]
    assert invitados == ([invitacion.json()] if invitacion.status_code == 201 else [])


def test_baja_y_lectura_del_detalle_simultaneas(client):
    antes = client.get(ESPACIO, headers=MARTA).json()
    baja, lectura = solicitudes_simultaneas(client, BAJA_MARTA, ("GET", ESPACIO, MARTA, None))
    assert baja.status_code == 204
    assert lectura.status_code in (200, 403)
    if lectura.status_code == 200:
        assert lectura.json() == antes
    assert client.get(ESPACIO, headers=MARTA).status_code == 403
