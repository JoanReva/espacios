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


def test_baja_retira_lectura_pero_conserva_autoria(client, conn):
    with conn:
        conn.execute(INSERTAR, ("msg-1", "esp-001", "u-marta", "Hola", "2026-12-22T12:00:00Z"))
        conn.execute("DELETE FROM espacio_invitados WHERE espacio_id = 'esp-001' AND usuario_id = 'u-marta'")
    assert client.get(RUTA, headers=como("u-marta")).status_code == 403
    resp = client.get(RUTA, headers=como("u-laura"))
    assert resp.status_code == 200
    assert resp.json()[0]["autor"]["id"] == "u-marta"
