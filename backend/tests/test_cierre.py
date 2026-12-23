from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest

from conftest import como

ESPACIO = "/api/espacios/esp-001"
MENSAJES = f"{ESPACIO}/mensajes"
DUENA = como("u-laura")
INVITADA = como("u-marta")


def test_cierre_actualiza_detalle_listas_y_metrica(client, monkeypatch):
    antes = client.get(ESPACIO, headers=DUENA).json()
    abiertos = client.get("/api/workspace", headers=DUENA).json()["espacios_abiertos"]
    inicio = datetime.now(timezone.utc).replace(microsecond=0)

    resp = client.post(f"{ESPACIO}/cerrar", headers=DUENA)
    assert resp.status_code == 200
    detalle = resp.json()
    fecha = datetime.strptime(detalle["cerrado_en"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert inicio <= fecha <= datetime.now(timezone.utc)
    assert detalle == {**antes, "estatus": "cerrado", "cerrado_en": detalle["cerrado_en"]}
    assert client.get(ESPACIO, headers=DUENA).json() == detalle
    assert client.get(ESPACIO, headers=INVITADA).json() == detalle
    monkeypatch.setattr("app.routers.espacios.ahora", lambda: "2099-01-01T00:00:00Z")
    assert client.post(f"{ESPACIO}/cerrar", headers=DUENA).status_code == 409
    assert client.get(ESPACIO, headers=DUENA).json() == detalle
    assert client.get("/api/workspace", headers=DUENA).json()["espacios_abiertos"] == abiertos - 1
    for headers in (DUENA, INVITADA):
        lista = client.get("/api/espacios?estatus=abierto", headers=headers).json()
        assert "esp-001" not in [e["id"] for e in lista]
        lista = client.get("/api/espacios?estatus=cerrado", headers=headers).json()
        assert lista[0]["id"] == "esp-001"


@pytest.mark.parametrize(("headers", "id_espacio", "estado"), [
    ({}, "esp-001", 401),
    (como("desconocido"), "esp-001", 401),
    (INVITADA, "esp-001", 403),
    (como("u-ruben"), "esp-001", 403),
    (como("u-diego"), "esp-001", 403),
    (DUENA, "inexistente", 404),
    (DUENA, "esp-005", 409),
    (INVITADA, "esp-005", 403),
])
def test_cierre_rechazado_no_modifica_el_espacio(client, conn, headers, id_espacio, estado):
    consulta = "SELECT estatus, cerrado_en FROM espacios WHERE id = ?"
    antes = conn.execute(consulta, (id_espacio,)).fetchone()
    resp = client.post(f"/api/espacios/{id_espacio}/cerrar", headers=headers)
    assert resp.status_code == estado
    if estado == 404:
        assert resp.json()["detail"] == "Espacio no encontrado"
    assert conn.execute(consulta, (id_espacio,)).fetchone() == antes


def test_historial_sigue_legible_y_no_admite_envios_despues_del_cierre(client):
    enviado = client.post(MENSAJES, headers=INVITADA, json={"texto": "Antes del cierre"})
    assert enviado.status_code == 201
    assert client.post(f"{ESPACIO}/cerrar", headers=DUENA).status_code == 200
    for headers in (DUENA, INVITADA):
        assert client.post(MENSAJES, headers=headers, json={"texto": "Después"}).status_code == 409
        resp = client.get(MENSAJES, headers=headers)
        assert resp.status_code == 200
        assert resp.json() == [enviado.json()]


def solicitudes_simultaneas(client, *solicitudes):
    inicio = Barrier(len(solicitudes))

    def solicitar(solicitud):
        ruta, headers, datos = solicitud
        inicio.wait(timeout=5)
        return client.post(ruta, headers=headers, json=datos)

    with ThreadPoolExecutor(max_workers=len(solicitudes)) as executor:
        return list(executor.map(solicitar, solicitudes))


def test_cierres_simultaneos_tienen_un_solo_exito(client):
    solicitud = (f"{ESPACIO}/cerrar", DUENA, None)
    respuestas = solicitudes_simultaneas(client, solicitud, solicitud)
    assert sorted(resp.status_code for resp in respuestas) == [200, 409]
    ganador = next(resp for resp in respuestas if resp.status_code == 200)
    assert client.get(ESPACIO, headers=DUENA).json() == ganador.json()


def test_cierre_y_envio_simultaneos_son_consistentes(client):
    cierre, envio = solicitudes_simultaneas(
        client,
        (f"{ESPACIO}/cerrar", DUENA, None),
        (MENSAJES, INVITADA, {"texto": "En paralelo"}),
    )
    assert cierre.status_code == 200
    historial = client.get(MENSAJES, headers=INVITADA)
    assert historial.status_code == 200
    if envio.status_code == 201:
        assert envio.json()["enviado_en"] <= cierre.json()["cerrado_en"]
        assert historial.json() == [envio.json()]
    else:
        assert envio.status_code == 409
        assert historial.json() == []
    assert client.post(MENSAJES, headers=INVITADA, json={"texto": "Después"}).status_code == 409
