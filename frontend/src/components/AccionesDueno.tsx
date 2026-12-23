import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import type { EspacioDetalle, Invitado, Usuario } from "../types";

interface PropsInvitacion {
  usuarioId: string;
  espacioId: string;
  invitados: Invitado[];
  onInvitado: (invitado: Invitado) => void;
}

interface Props extends PropsInvitacion {
  cerrado: boolean;
  onCerrado: (detalle: EspacioDetalle) => void;
  onYaCerrado: () => void;
}

function InvitarCliente({ usuarioId, espacioId, invitados, onInvitado }: PropsInvitacion) {
  const [clientes, setClientes] = useState<Usuario[] | null>(null);
  const [intento, setIntento] = useState(0);
  const [clienteId, setClienteId] = useState("");
  const [invitando, setInvitando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const control = new AbortController();
    const signal = AbortSignal.any([control.signal, AbortSignal.timeout(15_000)]);
    api.usuarios(signal)
      .then((usuarios) => {
        if (!control.signal.aborted) setClientes(usuarios.filter((u) => u.tipo === "cliente"));
      })
      .catch((e: unknown) => {
        if (!control.signal.aborted) setError(e instanceof ApiError ? e.message : "No se pudieron cargar los clientes");
      });
    return () => control.abort();
  }, [intento]);

  // Si otra sesión lo invitó, una baja posterior no debe volver a seleccionarlo.
  useEffect(() => {
    if (invitados.some((i) => i.id === clienteId)) setClienteId("");
  }, [invitados, clienteId]);

  if (!clientes) {
    if (!error) return <p className="cargando">Cargando clientes...</p>;
    return (
      <div className="invitacion">
        <p className="error">{error}</p>
        <button type="button" className="btn secundario" onClick={() => {
          setError(null);
          setIntento((n) => n + 1);
        }}>Reintentar</button>
      </div>
    );
  }

  const ids = new Set(invitados.map((i) => i.id));
  const disponibles = clientes.filter((c) => !ids.has(c.id));
  const seleccion = ids.has(clienteId) ? "" : clienteId;

  async function invitar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (!seleccion || invitando) return;
    setInvitando(true);
    setError(null);
    try {
      onInvitado(await api.invitarCliente(usuarioId, espacioId, seleccion));
      setClienteId("");
    } catch (e: unknown) {
      setError(e instanceof ApiError ? e.message : "No se pudo invitar al cliente");
    } finally {
      setInvitando(false);
    }
  }

  return (
    <form className="formulario invitacion" onSubmit={invitar}>
      {error && <p className="error">{error}</p>}
      {disponibles.length === 0 ? (
        <p className="vacio">No hay clientes disponibles para invitar.</p>
      ) : (
        <>
          <select aria-label="Invitar cliente" value={seleccion} disabled={invitando} onChange={(e) => {
            setClienteId(e.target.value);
            setError(null);
          }}>
            <option value="">Selecciona un cliente</option>
            {disponibles.map((c) => <option key={c.id} value={c.id}>{c.nombre} · {c.empresa}</option>)}
          </select>
          <button className="btn" type="submit" disabled={!seleccion || invitando}>Invitar</button>
        </>
      )}
    </form>
  );
}

export default function AccionesDueno({ cerrado, onCerrado, onYaCerrado, ...invitacion }: Props) {
  const [cerrando, setCerrando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function cerrar() {
    if (cerrado || cerrando || !window.confirm("¿Cerrar este espacio? Ya no se podrán enviar mensajes.")) return;
    setCerrando(true);
    setError(null);
    try {
      onCerrado(await api.cerrarEspacio(invitacion.usuarioId, invitacion.espacioId));
    } catch (e: unknown) {
      setError(e instanceof ApiError ? e.message : "No se pudo cerrar el espacio");
      if (e instanceof ApiError && e.status === 409) onYaCerrado();
    } finally {
      setCerrando(false);
    }
  }

  return (
    <section>
      <h3>Acciones del dueño</h3>
      <InvitarCliente {...invitacion} />
      {!cerrado && (
        <button type="button" className="btn secundario" disabled={cerrando} onClick={cerrar}>
          Cerrar espacio
        </button>
      )}
      {error && <p className="error">{error}</p>}
    </section>
  );
}
