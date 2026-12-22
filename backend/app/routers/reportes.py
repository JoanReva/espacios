import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse

from ..auth import usuario_actual, workspace_de
from ..db import db

router = APIRouter(tags=["reportes"])

CARPETA_REPORTES = Path(__file__).resolve().parent.parent.parent / "reportes"


@router.get("/reportes")
def listar_reportes(
    usuario: sqlite3.Row = Depends(usuario_actual),
    conn: sqlite3.Connection = Depends(db),
):
    """Reportes disponibles en el workspace del dueño (para abrir un espacio)."""
    ws = workspace_de(conn, usuario)
    filas = conn.execute(
        "SELECT id, titulo FROM reportes WHERE workspace_id = ? ORDER BY titulo", (ws["id"],)
    ).fetchall()
    return [dict(f) for f in filas]


@router.get("/reportes/{reporte_id}/html")
def ver_reporte_html(
    reporte_id: str,
    usuario_id: str | None = None,
    x_user_id: str | None = Header(default=None),
    conn: sqlite3.Connection = Depends(db),
):
    """Entrega el HTML del reporte para embeberlo en la pantalla del espacio.

    Solo el iframe necesita la identidad por query cuando no hay header.
    """
    usuario = usuario_actual(x_user_id if x_user_id is not None else usuario_id, conn)
    reporte = conn.execute("SELECT * FROM reportes WHERE id = ?", (reporte_id,)).fetchone()
    if reporte is None:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    if usuario["tipo"] == "dueno":
        autorizado = workspace_de(conn, usuario)["id"] == reporte["workspace_id"]
    else:
        autorizado = conn.execute(
            """
            SELECT 1 FROM espacios e
            JOIN espacio_invitados ei ON ei.espacio_id = e.id
            WHERE e.reporte_id = ? AND e.workspace_id = ? AND ei.usuario_id = ?
            """,
            (reporte_id, reporte["workspace_id"], usuario["id"]),
        ).fetchone() is not None
    if not autorizado:
        raise HTTPException(status_code=403, detail="No tienes acceso a este reporte")
    archivo = CARPETA_REPORTES / reporte["archivo"]
    if not archivo.exists():
        raise HTTPException(status_code=404, detail="Archivo del reporte no disponible")
    return FileResponse(archivo, media_type="text/html", headers={"Cache-Control": "no-store"})
