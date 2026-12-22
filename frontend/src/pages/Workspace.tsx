import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useSesion } from "../App";
import ListaEspacios from "../components/ListaEspacios";
import NuevoEspacio from "../components/NuevoEspacio";
import type { EspacioResumen, Workspace as WorkspaceInfo } from "../types";

export default function Workspace() {
  const { usuario } = useSesion();
  const usuarioId = usuario!.id;

  const [info, setInfo] = useState<WorkspaceInfo | null>(null);
  const [abiertos, setAbiertos] = useState<EspacioResumen[]>([]);
  const [cerrados, setCerrados] = useState<EspacioResumen[]>([]);
  const [cargando, setCargando] = useState(true);
  const [mostrarNuevo, setMostrarNuevo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [intento, setIntento] = useState(0);
  const [creado, setCreado] = useState(false);

  function recargar() {
    setCargando(true);
    setIntento((prev) => prev + 1);
  }

  useEffect(() => {
    let vigente = true;
    Promise.all([
      api.workspace(usuarioId),
      api.espacios(usuarioId, "abierto"),
      api.espacios(usuarioId, "cerrado"),
    ])
      .then(([ws, ab, ce]) => {
        if (!vigente) return;
        setInfo(ws);
        setAbiertos(ab);
        setCerrados(ce);
        setCreado(false);
        setError(null);
      })
      .catch((e: unknown) => {
        if (!vigente) return;
        setError(e instanceof ApiError && e.status === 403
          ? "No tienes acceso a este workspace."
          : "No se pudo cargar el workspace.");
      })
      .finally(() => {
        if (vigente) setCargando(false);
      });
    return () => {
      vigente = false;
    };
  }, [usuarioId, intento]);

  if (cargando) {
    return <p className="cargando">Cargando tu workspace...</p>;
  }

  if (error) {
    return (
      <div className="tarjeta">
        <p className="error">{creado && "El espacio se creó correctamente. "}{error}</p>
        <button className="btn secundario" onClick={recargar}>Reintentar</button>
      </div>
    );
  }

  return (
    <>
      <div className="hero compacto">
        <div>
          <div className="kicker">WORKSPACE</div>
          <h1>{info?.nombre}</h1>
          <p>{info?.dueno.nombre}</p>
        </div>
        <div className="metrica">
          <div className="valor">{info?.espacios_abiertos ?? 0}</div>
          <div className="etiqueta">Espacios abiertos</div>
        </div>
      </div>

      <div className="barra-acciones">
        {!mostrarNuevo && (
          <button className="btn" onClick={() => setMostrarNuevo(true)}>
            + Abrir nuevo espacio
          </button>
        )}
      </div>

      {mostrarNuevo && (
        <NuevoEspacio
          usuarioId={usuarioId}
          onCancelar={() => setMostrarNuevo(false)}
          onCreado={() => {
            setMostrarNuevo(false);
            setCreado(true);
            recargar();
          }}
        />
      )}

      <ListaEspacios titulo="Espacios abiertos" espacios={abiertos} vacio="No tienes espacios abiertos." />
      <ListaEspacios titulo="Espacios cerrados" espacios={cerrados} vacio="Todavía no has cerrado ningún espacio." />
    </>
  );
}
