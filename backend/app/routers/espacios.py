import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator

from ..auth import usuario_actual, workspace_de
from ..db import db

router = APIRouter(tags=["espacios"])

Estatus = Literal["abierto", "cerrado"]


def ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resumen(fila: sqlite3.Row) -> dict:
    return {
        "id": fila["id"],
        "nombre": fila["nombre"],
        "estatus": fila["estatus"],
        "reporte_id": fila["reporte_id"],
        "creado_en": fila["creado_en"],
        "cerrado_en": fila["cerrado_en"],
    }


def _espacios_visibles(conn: sqlite3.Connection, usuario: sqlite3.Row, estatus: Estatus) -> list[sqlite3.Row]:
    """El dueño ve los espacios de su workspace; el cliente, los espacios donde fue invitado."""
    columna_orden = "e.cerrado_en" if estatus == "cerrado" else "e.creado_en"
    if usuario["tipo"] == "dueno":
        ws = workspace_de(conn, usuario)
        return conn.execute(
            f"""
            SELECT e.* FROM espacios e
            WHERE e.workspace_id = ? AND e.estatus = ?
            ORDER BY {columna_orden} DESC
            """,
            (ws["id"], estatus),
        ).fetchall()
    return conn.execute(
        f"""
        SELECT e.* FROM espacios e
        JOIN espacio_invitados ei ON ei.espacio_id = e.id
        WHERE ei.usuario_id = ? AND e.estatus = ?
        ORDER BY {columna_orden} DESC
        """,
        (usuario["id"], estatus),
    ).fetchall()


def _puede_ver(conn: sqlite3.Connection, usuario: sqlite3.Row, espacio: sqlite3.Row) -> bool:
    if usuario["tipo"] == "dueno":
        ws = conn.execute("SELECT id FROM workspaces WHERE dueno_id = ?", (usuario["id"],)).fetchone()
        return ws is not None and ws["id"] == espacio["workspace_id"]
    invitado = conn.execute(
        "SELECT 1 FROM espacio_invitados WHERE espacio_id = ? AND usuario_id = ?",
        (espacio["id"], usuario["id"]),
    ).fetchone()
    return invitado is not None


@router.get("/espacios")
def listar_espacios(
    estatus: Estatus = Query(default="abierto"),
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    filas = _espacios_visibles(conn, usuario, estatus)
    return [_resumen(f) for f in filas]


def _reporte_del_workspace(conn: sqlite3.Connection, reporte_id: str, workspace_id: str):
    return conn.execute(
        "SELECT id, titulo FROM reportes WHERE id = ? AND workspace_id = ?",
        (reporte_id, workspace_id),
    ).fetchone()


def _cliente_para_invitar(conn: sqlite3.Connection, usuario_id: str) -> sqlite3.Row:
    invitado = conn.execute(
        "SELECT id, nombre, empresa, tipo FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    if invitado is None:
        raise HTTPException(status_code=404, detail="Usuario invitado no encontrado")
    if invitado["tipo"] != "cliente":
        raise HTTPException(status_code=422, detail="Solo se puede invitar a clientes")
    return invitado


class NuevoEspacio(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    reporte_id: str
    invitados: list[str] = Field(default_factory=list)

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, nombre: str) -> str:
        nombre = nombre.strip()
        if not nombre:
            raise ValueError("Escribe un nombre para el espacio")
        return nombre


@router.post("/espacios", status_code=201)
def crear_espacio(
    datos: NuevoEspacio,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    """Abre un espacio nuevo en el workspace del dueño y deja invitados a los clientes indicados."""
    ws = workspace_de(conn, usuario)
    if _reporte_del_workspace(conn, datos.reporte_id, ws["id"]) is None:
        raise HTTPException(status_code=422, detail="El reporte no pertenece a tu workspace")
    invitados = dict.fromkeys(datos.invitados)
    for usuario_id in invitados:
        _cliente_para_invitar(conn, usuario_id)

    espacio_id = f"esp-{uuid.uuid4().hex[:8]}"
    creado = ahora()
    with conn:
        conn.execute(
            "INSERT INTO espacios (id, workspace_id, reporte_id, nombre, estatus, creado_en, cerrado_en) "
            "VALUES (?, ?, ?, ?, 'abierto', ?, NULL)",
            (espacio_id, ws["id"], datos.reporte_id, datos.nombre, creado),
        )
        conn.executemany(
            "INSERT INTO espacio_invitados (espacio_id, usuario_id, invitado_en) VALUES (?, ?, ?)",
            [(espacio_id, usuario_id, creado) for usuario_id in invitados],
        )
    fila = conn.execute("SELECT * FROM espacios WHERE id = ?", (espacio_id,)).fetchone()
    return _resumen(fila)


def _espacio_accesible(conn: sqlite3.Connection, usuario: sqlite3.Row, espacio_id: str) -> sqlite3.Row:
    espacio = conn.execute("SELECT * FROM espacios WHERE id = ?", (espacio_id,)).fetchone()
    if espacio is None:
        raise HTTPException(status_code=404, detail="Espacio no encontrado")
    if not _puede_ver(conn, usuario, espacio):
        raise HTTPException(status_code=403, detail="No tienes acceso a este espacio")
    return espacio


def _espacio_del_dueno(conn: sqlite3.Connection, usuario: sqlite3.Row, espacio_id: str) -> sqlite3.Row:
    espacio = _espacio_accesible(conn, usuario, espacio_id)
    if usuario["tipo"] != "dueno":
        raise HTTPException(status_code=403, detail="Solo el dueño puede administrar el espacio")
    return espacio


def _detalle_espacio(conn: sqlite3.Connection, espacio: sqlite3.Row) -> dict:
    reporte = _reporte_del_workspace(conn, espacio["reporte_id"], espacio["workspace_id"])
    invitados = conn.execute(
        """
        SELECT u.id, u.nombre, u.empresa, ei.invitado_en
        FROM espacio_invitados ei JOIN usuarios u ON u.id = ei.usuario_id
        WHERE ei.espacio_id = ?
        ORDER BY ei.invitado_en
        """,
        (espacio["id"],),
    ).fetchall()
    dueno = conn.execute(
        "SELECT u.id, u.nombre, u.empresa FROM workspaces w JOIN usuarios u ON u.id = w.dueno_id "
        "WHERE w.id = ?",
        (espacio["workspace_id"],),
    ).fetchone()
    return {
        **_resumen(espacio),
        "workspace_id": espacio["workspace_id"],
        "dueno": dict(dueno),
        "reporte": dict(reporte) if reporte else None,
        "invitados": [dict(i) for i in invitados],
    }


@router.get("/espacios/{espacio_id}")
def ver_espacio(
    espacio_id: str,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    # Consultar el permiso y los participantes en la misma instantánea ante una baja.
    with conn:
        conn.execute("BEGIN")
        espacio = _espacio_accesible(conn, usuario, espacio_id)
        return _detalle_espacio(conn, espacio)


@router.post("/espacios/{espacio_id}/cerrar")
def cerrar_espacio(
    espacio_id: str,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        _espacio_del_dueno(conn, usuario, espacio_id)
        resultado = conn.execute(
            """
            UPDATE espacios
            SET estatus = 'cerrado', cerrado_en = ?
            WHERE id = ? AND estatus = 'abierto'
            """,
            (ahora(), espacio_id),
        )
        if resultado.rowcount == 0:
            raise HTTPException(status_code=409, detail="El espacio ya está cerrado")
        espacio = conn.execute("SELECT * FROM espacios WHERE id = ?", (espacio_id,)).fetchone()
        return _detalle_espacio(conn, espacio)


class NuevaInvitacion(BaseModel):
    usuario_id: str


@router.post("/espacios/{espacio_id}/invitados", status_code=201)
def invitar_cliente(
    espacio_id: str,
    datos: NuevaInvitacion,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        _espacio_del_dueno(conn, usuario, espacio_id)
        cliente = _cliente_para_invitar(conn, datos.usuario_id)
        invitado_en = ahora()
        resultado = conn.execute(
            """
            INSERT INTO espacio_invitados (espacio_id, usuario_id, invitado_en)
            VALUES (?, ?, ?)
            ON CONFLICT (espacio_id, usuario_id) DO NOTHING
            """,
            (espacio_id, cliente["id"], invitado_en),
        )
        if resultado.rowcount == 0:
            raise HTTPException(status_code=409, detail="El cliente ya está invitado a este espacio")
    return {
        "id": cliente["id"],
        "nombre": cliente["nombre"],
        "empresa": cliente["empresa"],
        "invitado_en": invitado_en,
    }


@router.delete("/espacios/{espacio_id}/invitados/{usuario_id}", status_code=204)
def quitar_cliente(
    espacio_id: str,
    usuario_id: str,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
) -> Response:
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        _espacio_del_dueno(conn, usuario, espacio_id)
        resultado = conn.execute(
            "DELETE FROM espacio_invitados WHERE espacio_id = ? AND usuario_id = ?",
            (espacio_id, usuario_id),
        )
        if resultado.rowcount == 0:
            raise HTTPException(status_code=404, detail="El cliente no está invitado a este espacio")
    return Response(status_code=204)


class NuevoMensaje(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)

    @field_validator("texto")
    @classmethod
    def validar_texto(cls, texto: str) -> str:
        # Incluir el espacio de ancho cero BOM que JavaScript también trata como blanco.
        if not texto.replace("\ufeff", "").strip():
            raise ValueError("Escribe un mensaje")
        return texto


def _mensaje(mensaje_id: str, texto: str, enviado_en: str, autor: sqlite3.Row) -> dict:
    return {
        "id": mensaje_id,
        "texto": texto,
        "enviado_en": enviado_en,
        "autor": {campo: autor[campo] for campo in ("id", "nombre", "empresa")},
    }


@router.get("/espacios/{espacio_id}/mensajes")
def listar_mensajes(
    espacio_id: str,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    # Leer permiso e historial en la misma instantánea, incluso si se retira una invitación.
    with conn:
        conn.execute("BEGIN")
        _espacio_accesible(conn, usuario, espacio_id)
        filas = conn.execute(
            """
            SELECT m.id AS mensaje_id, m.texto, m.enviado_en, u.id, u.nombre, u.empresa
            FROM mensajes m JOIN usuarios u ON u.id = m.autor_id
            WHERE m.espacio_id = ?
            ORDER BY m.enviado_en ASC, m.rowid ASC
            """,
            (espacio_id,),
        ).fetchall()
    return [_mensaje(f["mensaje_id"], f["texto"], f["enviado_en"], f) for f in filas]


@router.post("/espacios/{espacio_id}/mensajes", status_code=201)
def enviar_mensaje(
    espacio_id: str,
    datos: NuevoMensaje,
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    with conn:
        # Evitar que un cierre o una baja se intercale entre la comprobación y la escritura.
        conn.execute("BEGIN IMMEDIATE")
        espacio = _espacio_accesible(conn, usuario, espacio_id)
        if espacio["estatus"] == "cerrado":
            raise HTTPException(status_code=409, detail="El espacio está cerrado")
        mensaje_id = f"msg-{uuid.uuid4().hex}"
        enviado_en = ahora()
        conn.execute(
            "INSERT INTO mensajes (id, espacio_id, autor_id, texto, enviado_en) VALUES (?, ?, ?, ?, ?)",
            (mensaje_id, espacio_id, usuario["id"], datos.texto, enviado_en),
        )
    return _mensaje(mensaje_id, datos.texto, enviado_en, usuario)
