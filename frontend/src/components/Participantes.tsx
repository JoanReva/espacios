import { useState } from "react";
import { api, ApiError } from "../api";
import type { EspacioDetalle, Invitado } from "../types";

interface Props {
  espacio: EspacioDetalle;
  usuarioId: string;
  esDueno: boolean;
  onQuitado: (clienteId: string) => void;
}

export default function Participantes({ espacio, usuarioId, esDueno, onQuitado }: Props) {
  const [quitando, setQuitando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function quitar(invitado: Invitado) {
    if (quitando || !window.confirm(`¿Quitar a ${invitado.nombre} del espacio?`)) return;
    setQuitando(true);
    setError(null);
    try {
      await api.quitarCliente(usuarioId, espacio.id, invitado.id);
      onQuitado(invitado.id);
    } catch (e: unknown) {
      setError(e instanceof ApiError ? e.message : "No se pudo quitar al cliente");
    } finally {
      setQuitando(false);
    }
  }

  return (
    <>
      <h3>Participantes</h3>
      <ul className="participantes">
        <li>
          <b>{espacio.dueno.nombre}</b> · {espacio.dueno.empresa} · dueño
        </li>
        {espacio.invitados.map((i) => (
          <li key={i.id} className="invitado">
            <span><b>{i.nombre}</b> · {i.empresa}</span>
            {esDueno && (
              <button type="button" className="btn secundario" disabled={quitando} onClick={() => quitar(i)}>
                Quitar
              </button>
            )}
          </li>
        ))}
      </ul>
      {error && <p className="error">{error}</p>}
    </>
  );
}
