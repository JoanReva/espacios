import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { useSesion } from "../App";
import AccionesDueno from "../components/AccionesDueno";
import Mensajes from "../components/Mensajes";
import NuevoMensaje from "../components/NuevoMensaje";
import Participantes from "../components/Participantes";
import type { EspacioDetalle, Mensaje, Usuario } from "../types";

const INTERVALO_SYNC = 10_000;
const LIMITE_LECTURA = 15_000;

function crearCiclo(consultar: (lectura: AbortSignal) => Promise<void>, signal: AbortSignal) {
  let temporizador: number | undefined;
  let consultando = false;

  async function ejecutar() {
    if (signal.aborted || consultando) return;
    cancelarTemporizador();
    consultando = true;
    // El límite cancela solo esta lectura; salir de la pantalla cancela ambos ciclos.
    const lectura = new AbortController();
    const cancelarLectura = () => lectura.abort();
    signal.addEventListener("abort", cancelarLectura, { once: true });
    const limite = window.setTimeout(cancelarLectura, LIMITE_LECTURA);
    try {
      await consultar(lectura.signal);
    } finally {
      window.clearTimeout(limite);
      signal.removeEventListener("abort", cancelarLectura);
      consultando = false;
      if (!signal.aborted) temporizador = window.setTimeout(ejecutar, INTERVALO_SYNC);
    }
  }

  function cancelarTemporizador() {
    window.clearTimeout(temporizador);
  }

  return { ejecutar, cancelarTemporizador };
}

function porFecha(a: Mensaje, b: Mensaje) {
  return a.enviado_en.localeCompare(b.enviado_en);
}

export default function Espacio() {
  const { id } = useParams<{ id: string }>();
  const { usuario } = useSesion();
  if (!id || !usuario) return null;
  return <DetalleEspacio key={`${usuario.id}:${id}`} id={id} usuario={usuario} />;
}

function DetalleEspacio({ id, usuario }: { id: string; usuario: Usuario }) {
  const usuarioId = usuario.id;
  const [espacio, setEspacio] = useState<EspacioDetalle | null>(null);
  const [sinAcceso, setSinAcceso] = useState(false);
  const [errorDetalle, setErrorDetalle] = useState<string | null>(null);
  const [mensajes, setMensajes] = useState<Mensaje[] | null>(null);
  const [errorMensajes, setErrorMensajes] = useState<string | null>(null);
  const reintentarMensajes = useRef<(() => void) | null>(null);
  // Permite detectar consultas iniciadas antes de confirmar un alta o una baja.
  const versionInvitados = useRef(0);

  useEffect(() => {
    if (sinAcceso) return;
    const control = new AbortController();
    const { signal } = control;
    let historialIniciado = false;

    function detener() {
      control.abort();
      detalle.cancelarTemporizador();
      historial.cancelarTemporizador();
      reintentarMensajes.current = null;
    }

    function revocarAcceso() {
      detener();
      setSinAcceso(true);
      setEspacio(null);
      setMensajes(null);
    }

    const historial = crearCiclo(async (lectura) => {
      try {
        const lista = await api.mensajes(usuarioId, id, lectura);
        if (signal.aborted) return;
        setErrorMensajes(null);
        // Un envío puede confirmarse mientras el historial sigue en tránsito.
        const ids = new Set(lista.map((m) => m.id));
        setMensajes((prev) => [...lista, ...(prev ?? []).filter((m) => !ids.has(m.id))].sort(porFecha));
      } catch (e: unknown) {
        if (signal.aborted) return;
        if (e instanceof ApiError && e.status === 403) {
          revocarAcceso();
          return;
        }
        setErrorMensajes(e instanceof ApiError ? e.message : "No se pudieron cargar los mensajes");
      }
    }, signal);

    const detalle = crearCiclo(async (lectura) => {
      try {
        const version = versionInvitados.current;
        const datos = await api.espacio(usuarioId, id, lectura);
        if (signal.aborted) return;
        setErrorDetalle(null);
        // Una lectura en tránsito no debe revertir cambios confirmados.
        const conservarInvitados = version !== versionInvitados.current;
        setEspacio((prev) => {
          if (!prev) return datos;
          const conservarCierre = prev.estatus === "cerrado" && datos.estatus === "abierto";
          return {
            ...datos,
            invitados: conservarInvitados ? prev.invitados : datos.invitados,
            estatus: conservarCierre ? prev.estatus : datos.estatus,
            cerrado_en: conservarCierre ? prev.cerrado_en : datos.cerrado_en,
          };
        });
        if (!historialIniciado) {
          historialIniciado = true;
          void historial.ejecutar();
        }
      } catch (e: unknown) {
        if (signal.aborted) return;
        if (e instanceof ApiError && e.status === 403) {
          revocarAcceso();
          return;
        }
        setErrorDetalle(e instanceof ApiError ? e.message : "No se pudo cargar el espacio");
      }
    }, signal);

    reintentarMensajes.current = historial.ejecutar;
    void detalle.ejecutar();
    return detener;
  }, [id, usuarioId, sinAcceso]);

  const volver = usuario.tipo === "dueno" ? "/workspace" : "/espacios";

  if (sinAcceso || (!espacio && errorDetalle)) {
    return (
      <div className="tarjeta">
        {sinAcceso ? (
          <h3>No tienes acceso a este espacio</h3>
        ) : (
          <p className="error">{errorDetalle}</p>
        )}
        <Link to={volver} className="btn secundario">
          Volver
        </Link>
      </div>
    );
  }
  if (!espacio) return <p className="cargando">Cargando el espacio...</p>;
  const esDueno = usuario.tipo === "dueno" && espacio.dueno.id === usuarioId;

  function marcarCerrado() {
    setEspacio((prev) => prev && { ...prev, estatus: "cerrado" });
  }

  return (
    <>
      <div className="hero compacto">
        <div>
          <div className="kicker">ESPACIO · {espacio.estatus.toUpperCase()}</div>
          <h1>{espacio.nombre}</h1>
          <p>
            {espacio.dueno.empresa}{" "}
            {espacio.invitados.length > 0
              ? `con ${espacio.invitados.map((i) => i.empresa).join(", ")}`
              : "sin invitados"}
          </p>
        </div>
        <Link to={volver} className="btn secundario">
          Volver
        </Link>
      </div>

      {errorDetalle && <p className="error">{errorDetalle}</p>}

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
          <Participantes
            espacio={espacio}
            usuarioId={usuarioId}
            esDueno={esDueno}
            onQuitado={(clienteId) => {
              versionInvitados.current++;
              setEspacio((prev) => prev && {
                ...prev,
                invitados: prev.invitados.filter((i) => i.id !== clienteId),
              });
            }}
          />
          <h3>Mensajes</h3>
          <Mensajes
            usuarioId={usuarioId}
            mensajes={mensajes}
            error={errorMensajes}
            onReintentar={() => reintentarMensajes.current?.()}
          />
          <NuevoMensaje
            usuarioId={usuarioId}
            espacioId={espacio.id}
            cerrado={espacio.estatus === "cerrado"}
            onEnviado={(mensaje) => setMensajes((prev) =>
              prev?.some((m) => m.id === mensaje.id) ? prev : [...(prev ?? []), mensaje].sort(porFecha)
            )}
            onCerrado={marcarCerrado}
            onSinAcceso={() => {
              setSinAcceso(true);
              setEspacio(null);
              setMensajes(null);
            }}
          />
          {esDueno && (
            <AccionesDueno
              usuarioId={usuarioId}
              espacioId={espacio.id}
              cerrado={espacio.estatus === "cerrado"}
              invitados={espacio.invitados}
              onInvitado={(invitado) => {
                versionInvitados.current++;
                setEspacio((prev) => !prev || prev.invitados.some((i) => i.id === invitado.id)
                  ? prev : { ...prev, invitados: [...prev.invitados, invitado] });
              }}
              onCerrado={({ estatus, cerrado_en }) => setEspacio((prev) => prev && { ...prev, estatus, cerrado_en })}
              onYaCerrado={marcarCerrado}
            />
          )}
        </aside>
      </div>
    </>
  );
}
