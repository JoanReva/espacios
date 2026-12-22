import sqlite3

import pytest

from app.db import init_db

MENSAJE = {
    "id": "msg-001",
    "espacio_id": "esp-001",
    "autor_id": "u-marta",
    "texto": "¿Revisamos el reporte?",
    "enviado_en": "2026-12-22T15:00:00Z",
}
INSERTAR = """
    INSERT INTO mensajes (id, espacio_id, autor_id, texto, enviado_en)
    VALUES (:id, :espacio_id, :autor_id, :texto, :enviado_en)
"""


def test_base_nueva_sin_mensajes(conn):
    assert conn.execute("SELECT COUNT(*) FROM mensajes").fetchone()[0] == 0


def test_inicializar_base_anterior_y_reiniciar_sin_perder_datos(conn):
    # Reproducir el esquema anterior en la base temporal ya poblada.
    with conn:
        conn.execute("DROP TABLE IF EXISTS mensajes")
        conn.execute("UPDATE espacios SET nombre = 'Revisión local' WHERE id = 'esp-001'")
    espacios = conn.execute("SELECT * FROM espacios ORDER BY id").fetchall()

    init_db()
    with conn:
        conn.execute(INSERTAR, MENSAJE)

    init_db()
    assert conn.execute("SELECT * FROM espacios ORDER BY id").fetchall() == espacios
    mensajes = conn.execute("SELECT * FROM mensajes").fetchall()
    assert [dict(fila) for fila in mensajes] == [MENSAJE]
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("campo", MENSAJE.keys())
def test_campos_obligatorios(conn, campo):
    with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
        conn.execute(INSERTAR, {**MENSAJE, campo: None})


def test_id_de_mensaje_unico(conn):
    conn.execute(INSERTAR, MENSAJE)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        conn.execute(INSERTAR, {**MENSAJE, "texto": "Otro mensaje"})


@pytest.mark.parametrize("campo", ["espacio_id", "autor_id"])
def test_rechaza_referencias_inexistentes(conn, campo):
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(INSERTAR, {**MENSAJE, campo: "inexistente"})


def test_retirar_invitacion_conserva_mensaje_y_autor(conn):
    with conn:
        conn.execute(INSERTAR, MENSAJE)
        baja = conn.execute(
            "DELETE FROM espacio_invitados WHERE espacio_id = :espacio_id AND usuario_id = :autor_id",
            MENSAJE,
        )
        assert baja.rowcount == 1
    fila = conn.execute("SELECT * FROM mensajes WHERE id = :id", MENSAJE).fetchone()
    assert dict(fila) == MENSAJE
