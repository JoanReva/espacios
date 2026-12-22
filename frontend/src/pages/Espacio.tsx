import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { useSesion } from "../App";
import Mensajes from "../components/Mensajes";
import NuevoMensaje from "../components/NuevoMensaje";
import type { EspacioDetalle, Mensaje, Usuario } from "../types";

export default function Espacio() {
  const { id } = useParams<{ id: string }>();
  const { usuario } = useSesion();
  if (!id || !usuario) return null;
  return <DetalleEspacio key={`${usuario.id}:${id}`} id={id} usuario={usuario} />;
}

function DetalleEspacio({ id, usuario }: { id: string; usuario: Usuario }) {
  const usuarioId = usuario.id;
  const [espacio, setEspacio] = useState<EspacioDetalle | null>(null);
  const [error, setError] = useState<{ status: number; mensaje: string } | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[] | null>(null);
  const [errorMensajes, setErrorMensajes] = useState<string | null>(null);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    const control = new AbortController();
    api
      .espacio(usuarioId, id, control.signal)
      .then((detalle) => {
        if (!control.signal.aborted) setEspacio(detalle);
      })
      .catch((e: unknown) => {
        if (control.signal.aborted) return;
        if (e instanceof ApiError) setError({ status: e.status, mensaje: e.message });
        else setError({ status: 0, mensaje: "No se pudo cargar el espacio" });
      });
    return () => control.abort();
  }, [id, usuarioId]);

  useEffect(() => {
    if (!espacio) return;
    const control = new AbortController();
    api
      .mensajes(usuarioId, espacio.id, control.signal)
      .then((lista) => {
        if (control.signal.aborted) return;
        setErrorMensajes(null);
        // Un envío puede confirmarse mientras el historial sigue en tránsito.
        const ids = new Set(lista.map((m) => m.id));
        setMensajes((prev) => [...lista, ...(prev ?? []).filter((m) => !ids.has(m.id))]);
      })
      .catch((e: unknown) => {
        if (control.signal.aborted) return;
        if (e instanceof ApiError && e.status === 403) {
          setError({ status: e.status, mensaje: e.message });
          return;
        }
        setErrorMensajes(e instanceof ApiError ? e.message : "No se pudieron cargar los mensajes");
      });
    return () => control.abort();
  }, [espacio, usuarioId, intento]);

  const volver = usuario.tipo === "dueno" ? "/workspace" : "/espacios";

  if (error) {
    return (
      <div className="tarjeta">
        {error.status === 403 ? (
          <h3>No tienes acceso a este espacio</h3>
        ) : (
          <p className="error">{error.mensaje}</p>
        )}
        <Link to={volver} className="btn secundario">
          Volver
        </Link>
      </div>
    );
  }
  if (!espacio) return <p className="cargando">Cargando el espacio...</p>;

  return (
    <>
      <div className="hero compacto">
        <div>
          <div className="kicker">ESPACIO · {espacio.estatus.toUpperCase()}</div>
          <h1>{espacio.nombre}</h1>
          <p>
            {espacio.dueno.empresa} con{" "}
            {espacio.invitados.length > 0 ? espacio.invitados.map((i) => i.empresa).join(", ") : "sin invitados"}
          </p>
        </div>
        <Link to={volver} className="btn secundario">
          Volver
        </Link>
      </div>

      <div className="espacio">
        <section className="tarjeta reporte">
          <div className="seccion">REPORTE</div>
          <h3>{espacio.reporte?.titulo ?? "Sin reporte"}</h3>
          {espacio.reporte && (
            <iframe
              title={espacio.reporte.titulo}
              src={api.urlReporteHtml(espacio.reporte.id, usuarioId)}
            />
          )}
        </section>

        <aside className="tarjeta conversacion">
          <div className="seccion">CONVERSACIÓN</div>
          <h3>Participantes</h3>
          <ul className="participantes">
            <li>
              <b>{espacio.dueno.nombre}</b> · {espacio.dueno.empresa} · dueño
            </li>
            {espacio.invitados.map((i) => (
              <li key={i.id}>
                <b>{i.nombre}</b> · {i.empresa}
              </li>
            ))}
          </ul>
          <h3>Mensajes</h3>
          <Mensajes
            usuarioId={usuarioId}
            mensajes={mensajes}
            error={errorMensajes}
            onReintentar={() => {
              setErrorMensajes(null);
              setIntento((prev) => prev + 1);
            }}
          />
          <NuevoMensaje
            usuarioId={usuarioId}
            espacioId={espacio.id}
            cerrado={espacio.estatus === "cerrado"}
            onEnviado={(mensaje) => setMensajes((prev) =>
              prev?.some((m) => m.id === mensaje.id) ? prev : [...(prev ?? []), mensaje]
            )}
            onCerrado={() => setEspacio({ ...espacio, estatus: "cerrado" })}
            onSinAcceso={(e) => setError({ status: e.status, mensaje: e.message })}
          />
        </aside>
      </div>
    </>
  );
}
