import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import type { Mensaje } from "../types";

interface Props {
  usuarioId: string;
  espacioId: string;
  cerrado: boolean;
  onEnviado: (mensaje: Mensaje) => void;
  onCerrado: () => void;
  onSinAcceso: (error: ApiError) => void;
}

export default function NuevoMensaje({ usuarioId, espacioId, cerrado, onEnviado, onCerrado, onSinAcceso }: Props) {
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const excedido = Array.from(texto).length > 1000;
  // Incluir también los separadores que Python reconoce como blancos y JS no.
  const valido = !excedido && /[^\s\u0085\u001c-\u001f]/u.test(texto);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (!valido || enviando || cerrado) return;
    setEnviando(true);
    setError(null);
    try {
      const mensaje = await api.enviarMensaje(usuarioId, espacioId, texto);
      onEnviado(mensaje);
      setTexto("");
    } catch (e: unknown) {
      if (e instanceof ApiError && e.status === 403) {
        onSinAcceso(e);
        return;
      }
      setError(e instanceof ApiError ? e.message : "No se pudo enviar el mensaje");
      if (e instanceof ApiError && e.status === 409) onCerrado();
    } finally {
      setEnviando(false);
    }
  }

  return (
    <>
      {error && <p className="error">{error}</p>}
      {cerrado ? (
        <>
          <p className="vacio">Este espacio está cerrado. Ya no se pueden enviar mensajes.</p>
          {texto && <p className="borrador">Borrador sin enviar: {texto}</p>}
        </>
      ) : (
        <form className="formulario" onSubmit={enviar}>
          <div className="nuevo-mensaje">
            <input
              type="text"
              aria-label="Mensaje"
              value={texto}
              readOnly={enviando}
              onChange={(e) => {
                setTexto(e.target.value);
                setError(null);
              }}
            />
            <button className="btn" type="submit" disabled={!valido || enviando}>Enviar</button>
          </div>
          {excedido && <p className="error">El mensaje no puede superar los 1,000 caracteres.</p>}
        </form>
      )}
    </>
  );
}
