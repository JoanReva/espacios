import pytest

from conftest import como


def test_dueno_lista_sus_abiertos(client):
    resp = client.get("/api/espacios?estatus=abierto", headers=como("u-laura"))
    assert resp.status_code == 200
    ids = [e["id"] for e in resp.json()]
    assert ids == ["esp-003", "esp-002", "esp-001", "esp-004"]


def test_dueno_lista_sus_cerrados(client):
    resp = client.get("/api/espacios?estatus=cerrado", headers=como("u-laura"))
    assert resp.status_code == 200
    ids = [e["id"] for e in resp.json()]
    assert ids == ["esp-007", "esp-005", "esp-006"]


def test_cliente_ordena_abiertos_por_creacion(client):
    resp = client.get("/api/espacios?estatus=abierto", headers=como("u-sofia"))
    assert resp.status_code == 200
    assert [e["id"] for e in resp.json()] == ["esp-003", "esp-002", "esp-008"]


def test_cliente_ordena_cerrados_por_fecha_de_cierre(client, conn):
    with conn:
        conn.executemany(
            "INSERT INTO espacio_invitados (espacio_id, usuario_id, invitado_en) VALUES (?, ?, ?)",
            [
                ("esp-007", "u-sofia", "2023-12-01T15:05:00Z"),
                ("esp-010", "u-sofia", "2024-04-01T15:05:00Z"),
            ],
        )
    resp = client.get("/api/espacios?estatus=cerrado", headers=como("u-sofia"))
    assert resp.status_code == 200
    assert [e["id"] for e in resp.json()] == ["esp-007", "esp-010", "esp-006"]


def test_estatus_invalido_regresa_422(client):
    resp = client.get("/api/espacios?estatus=pausado", headers=como("u-laura"))
    assert resp.status_code == 422


def test_dueno_abre_espacio(client):
    resp = client.post(
        "/api/espacios",
        json={"nombre": "Sabritas Q3", "reporte_id": "rep-001", "invitados": ["u-marta"]},
        headers=como("u-laura"),
    )
    assert resp.status_code == 201
    datos = resp.json()
    assert datos["estatus"] == "abierto"
    assert datos["nombre"] == "Sabritas Q3"

    detalle = client.get(f"/api/espacios/{datos['id']}", headers=como("u-laura"))
    assert detalle.status_code == 200
    assert [i["id"] for i in detalle.json()["invitados"]] == ["u-marta"]


def test_cliente_no_puede_abrir_espacio(client):
    resp = client.post(
        "/api/espacios",
        json={"nombre": "Intento", "reporte_id": "rep-001"},
        headers=como("u-marta"),
    )
    assert resp.status_code == 403


@pytest.mark.parametrize("nombre", ["", "   ", "\t\n", "x" * 81])
def test_nombre_invalido_regresa_422(client, conn, nombre):
    resp = client.post(
        "/api/espacios",
        json={"nombre": nombre, "reporte_id": "rep-001"},
        headers=como("u-laura"),
    )
    assert resp.status_code == 422
    assert conn.execute("SELECT COUNT(*) FROM espacios").fetchone()[0] == 10


@pytest.mark.parametrize("nombre", ["x", "x" * 80, "  Prueba  "])
def test_nombre_valido_se_guarda_sin_espacios_exteriores(client, nombre):
    resp = client.post("/api/espacios", headers=como("u-laura"),
                       json={"nombre": nombre, "reporte_id": "rep-001"})
    assert resp.status_code == 201
    assert resp.json()["nombre"] == nombre.strip()


def test_invitado_ve_detalle(client):
    resp = client.get("/api/espacios/esp-001", headers=como("u-marta"))
    assert resp.status_code == 200
    assert resp.json()["reporte"]["id"] == "rep-001"


def test_no_invitado_no_ve_detalle(client):
    resp = client.get("/api/espacios/esp-001", headers=como("u-ruben"))
    assert resp.status_code == 403


def test_espacio_inexistente_regresa_404(client):
    resp = client.get("/api/espacios/esp-nope", headers=como("u-laura"))
    assert resp.status_code == 404
