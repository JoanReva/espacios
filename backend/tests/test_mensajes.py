from datetime import datetime, timezone

import pytest

from conftest import como

RUTA = "/api/espacios/esp-001/mensajes"
INSERTAR = """
    INSERT INTO mensajes (id, espacio_id, autor_id, texto, enviado_en)
    VALUES (?, ?, ?, ?, ?)
"""


@pytest.mark.parametrize("usuario", ["u-laura", "u-marta"])
def test_participante_lee_historial_del_espacio_en_orden(client, conn, usuario):
    inicio = "2026-12-22T15:00:00Z"
    fin = "2026-12-22T15:01:00Z"
    with conn:
        conn.executemany(INSERTAR, [
            ("msg-2", "esp-001", "u-laura", "Gracias", fin),
            ("msg-3", "esp-001", "u-laura", "¿Revisamos?", inicio),
            ("msg-1", "esp-001", "u-marta", "Sí", inicio),
            # El mismo reporte y los mismos participantes, pero otra conversación.
            ("msg-4", "esp-004", "u-marta", "Otro espacio", inicio),
        ])

    laura = {"id": "u-laura", "nombre": "Laura Méndez", "empresa": "Pepsi"}
    marta = {"id": "u-marta", "nombre": "Marta Solís", "empresa": "Sabritas"}
    resp = client.get(RUTA, headers=como(usuario))
    assert resp.status_code == 200
    assert resp.json() == [
        {"id": "msg-3", "texto": "¿Revisamos?", "enviado_en": inicio, "autor": laura},
        {"id": "msg-1", "texto": "Sí", "enviado_en": inicio, "autor": marta},
        {"id": "msg-2", "texto": "Gracias", "enviado_en": fin, "autor": laura},
    ]


def test_historial_vacio(client):
    resp = client.get(RUTA, headers=como("u-marta"))
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.parametrize("headers, estado", [
    ({}, 401),
    (como("desconocido"), 401),
    (como("u-ruben"), 403),
    (como("u-diego"), 403),
])
def test_historial_requiere_participacion(client, headers, estado):
    assert client.get(RUTA, headers=headers).status_code == estado


def test_historial_espacio_inexistente(client):
    resp = client.get("/api/espacios/inexistente/mensajes", headers=como("u-laura"))
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Espacio no encontrado"


@pytest.mark.parametrize("usuario", ["u-laura", "u-marta"])
def test_historial_legible_en_cerrado(client, conn, usuario):
    with conn:
        conn.execute(INSERTAR, ("msg-1", "esp-005", "u-marta", "Informe", "2024-03-01T12:00:00Z"))
    resp = client.get("/api/espacios/esp-005/mensajes", headers=como(usuario))
    assert resp.status_code == 200
    assert [m["texto"] for m in resp.json()] == ["Informe"]


def test_baja_retira_lectura_pero_conserva_autoria(client, monkeypatch):
    invitados = "/api/espacios/esp-001/invitados"
    duena, ruben = como("u-laura"), como("u-ruben")
    datos = {"usuario_id": "u-ruben"}
    alta = client.post(invitados, headers=duena, json=datos)
    assert alta.status_code == 201
    mensaje = client.post(RUTA, headers=ruben, json={"texto": "Hola"})
    assert mensaje.status_code == 201
    assert client.delete(f"{invitados}/u-ruben", headers=duena).status_code == 204
    assert client.get(RUTA, headers=ruben).status_code == 403
    for headers in (duena, como("u-marta")):
        assert client.get(RUTA, headers=headers).json() == [mensaje.json()]

    monkeypatch.setattr("app.routers.espacios.ahora", lambda: "2099-01-01T00:00:00Z")
    nueva = client.post(invitados, headers=duena, json=datos)
    assert nueva.status_code == 201
    assert nueva.json()["invitado_en"] != alta.json()["invitado_en"]
    assert client.get(RUTA, headers=ruben).json() == [mensaje.json()]


def test_envio_usa_sesion_y_fecha_del_servidor(client):
    inicio = datetime.now(timezone.utc).replace(microsecond=0)
    enviados = []
    for usuario, nombre, empresa in [
        ("u-laura", "Laura Méndez", "Pepsi"),
        ("u-marta", "Marta Solís", "Sabritas"),
    ]:
        datos = {"texto": "Hola", "autor_id": "u-ruben", "enviado_en": "2000-01-01T00:00:00Z"}
        resp = client.post(RUTA, headers=como(usuario), json=datos)
        assert resp.status_code == 201
        mensaje = resp.json()
        assert mensaje["id"]
        fecha = datetime.strptime(mensaje["enviado_en"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        assert inicio <= fecha <= datetime.now(timezone.utc)
        assert mensaje == {
            "id": mensaje["id"], "texto": "Hola", "enviado_en": mensaje["enviado_en"],
            "autor": {"id": usuario, "nombre": nombre, "empresa": empresa},
        }
        enviados.append(mensaje)
    assert enviados[0]["id"] != enviados[1]["id"]
    assert client.get(RUTA, headers=como("u-marta")).json() == enviados


@pytest.mark.parametrize("texto", [
    "a", "  Hola \n mundo  ", "😀" * 1000, " " + "a" * 998 + " ", "e\u0301" * 500,
], ids=["uno", "espacios-y-salto", "emoji", "mil", "combinado"])
def test_envio_conserva_texto(client, conn, texto):
    resp = client.post(RUTA, headers=como("u-marta"), json={"texto": texto})
    assert resp.status_code == 201
    assert resp.json()["texto"] == texto
    assert conn.execute("SELECT texto FROM mensajes").fetchone()[0] == texto


@pytest.mark.parametrize("datos", [
    {}, {"texto": None}, {"texto": 42}, {"texto": ""}, {"texto": "   "},
    {"texto": "\t\r\n"}, {"texto": "\u00a0\u2003"}, {"texto": "\u0085"}, {"texto": "\ufeff"},
    {"texto": "😀" * 1001}, {"texto": "a" * 1000 + " "},
])
def test_envio_invalido_no_inserta(client, conn, datos):
    resp = client.post(RUTA, headers=como("u-laura"), json=datos)
    assert resp.status_code == 422
    assert conn.execute("SELECT COUNT(*) FROM mensajes").fetchone()[0] == 0


@pytest.mark.parametrize("headers, espacio, estado", [
    ({}, "esp-001", 401),
    (como("desconocido"), "esp-001", 401),
    (como("u-diego"), "esp-001", 403),
    (como("u-ruben"), "esp-001", 403),
    (como("u-laura"), "inexistente", 404),
    (como("u-laura"), "esp-005", 409),
    (como("u-marta"), "esp-005", 409),
    (como("u-ruben"), "esp-005", 403),
])
def test_envio_requiere_participacion_y_espacio_abierto(client, conn, headers, espacio, estado):
    resp = client.post(f"/api/espacios/{espacio}/mensajes", headers=headers, json={"texto": "Hola"})
    assert resp.status_code == estado
    assert conn.execute("SELECT COUNT(*) FROM mensajes").fetchone()[0] == 0
