import { useState } from "react";
import { api, ApiError } from "../api";
import type { EspacioDetalle } from "../types";

interface Props {
  usuarioId: string;
  espacioId: string;
  cerrado: boolean;
  onCerrado: (detalle: EspacioDetalle) => void;
  onYaCerrado: () => void;
}

export default function AccionesDueno({ usuarioId, espacioId, cerrado, onCerrado, onYaCerrado }: Props) {
  const [cerrando, setCerrando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function cerrar() {
    if (cerrado || cerrando || !window.confirm("¿Cerrar este espacio? Ya no se podrán enviar mensajes.")) return;
    setCerrando(true);
    setError(null);
    try {
      onCerrado(await api.cerrarEspacio(usuarioId, espacioId));
    } catch (e: unknown) {
      setError(e instanceof ApiError ? e.message : "No se pudo cerrar el espacio");
      if (e instanceof ApiError && e.status === 409) onYaCerrado();
    } finally {
      setCerrando(false);
    }
  }

  return (
    <>
      {!cerrado && (
        <section>
          <h3>Acciones del dueño</h3>
          <button type="button" className="btn secundario" disabled={cerrando} onClick={cerrar}>
            Cerrar espacio
          </button>
        </section>
      )}
      {error && <p className="error">{error}</p>}
    </>
  );
}
