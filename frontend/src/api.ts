import type { EspacioDetalle, EspacioResumen, EstatusEspacio, Invitado, Mensaje, Reporte, Usuario, Workspace } from "./types";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function extraerDetalle(cuerpo: unknown): string | null {
  if (!cuerpo || typeof cuerpo !== "object" || !("detail" in cuerpo)) return null;

  const { detail } = cuerpo;
  if (typeof detail === "string") return detail.trim() || null;
  if (!Array.isArray(detail)) return null;

  const errores: unknown[] = detail;
  const mensajes: string[] = [];
  for (const error of errores) {
    if (!error || typeof error !== "object" || !("msg" in error)) continue;
    const mensaje = typeof error.msg === "string" ? error.msg.trim() : "";
    if (mensaje) mensajes.push(mensaje);
  }
  return mensajes.join("; ") || null;
}

async function solicitar(path: string, usuarioId: string | null, init: RequestInit): Promise<Response> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(init.headers as Record<string, string>) };
  if (usuarioId) headers["X-User-Id"] = usuarioId;
  const resp = await fetch(path, { ...init, headers });
  if (!resp.ok) {
    const cuerpo: unknown = await resp.json().catch(() => null);
    const detalle = extraerDetalle(cuerpo) ?? (resp.statusText.trim() || `Error HTTP ${resp.status}`);
    throw new ApiError(resp.status, detalle);
  }
  return resp;
}

async function request<T>(path: string, usuarioId: string | null, init: RequestInit = {}): Promise<T> {
  const resp = await solicitar(path, usuarioId, init);
  return (await resp.json()) as T;
}

export const api = {
  usuarios: (signal?: AbortSignal) => request<Usuario[]>("/api/usuarios", null, { signal }),
  me: (usuarioId: string) => request<Usuario>("/api/me", usuarioId),
  workspace: (usuarioId: string) => request<Workspace>("/api/workspace", usuarioId),
  espacios: (usuarioId: string, estatus: EstatusEspacio) =>
    request<EspacioResumen[]>(`/api/espacios?estatus=${estatus}`, usuarioId),
  espacio: (usuarioId: string, id: string, signal?: AbortSignal) =>
    request<EspacioDetalle>(`/api/espacios/${id}`, usuarioId, { signal, cache: "no-store" }),
  invitarCliente: (usuarioId: string, id: string, clienteId: string) =>
    request<Invitado>(`/api/espacios/${id}/invitados`, usuarioId, {
      method: "POST",
      body: JSON.stringify({ usuario_id: clienteId }),
      signal: AbortSignal.timeout(15_000),
    }),
  quitarCliente: async (usuarioId: string, id: string, clienteId: string): Promise<void> => {
    // El DELETE devuelve 204 sin cuerpo JSON.
    await solicitar(`/api/espacios/${id}/invitados/${encodeURIComponent(clienteId)}`, usuarioId, {
      method: "DELETE",
      signal: AbortSignal.timeout(15_000),
    });
  },
  cerrarEspacio: (usuarioId: string, id: string) =>
    request<EspacioDetalle>(`/api/espacios/${id}/cerrar`, usuarioId, {
      method: "POST",
      signal: AbortSignal.timeout(15_000),
    }),
  mensajes: (usuarioId: string, id: string, signal?: AbortSignal) =>
    request<Mensaje[]>(`/api/espacios/${id}/mensajes`, usuarioId, { signal, cache: "no-store" }),
  enviarMensaje: (usuarioId: string, id: string, texto: string) =>
    request<Mensaje>(`/api/espacios/${id}/mensajes`, usuarioId, {
      method: "POST",
      body: JSON.stringify({ texto }),
    }),
  reportes: (usuarioId: string) => request<Reporte[]>("/api/reportes", usuarioId),
  crearEspacio: (usuarioId: string, datos: { nombre: string; reporte_id: string; invitados: string[] }) =>
    request<EspacioResumen>("/api/espacios", usuarioId, { method: "POST", body: JSON.stringify(datos) }),
  urlReporteHtml: (reporteId: string, usuarioId: string) =>
    `/api/reportes/${reporteId}/html?usuario_id=${encodeURIComponent(usuarioId)}`,
};
