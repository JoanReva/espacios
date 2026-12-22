import type { Mensaje } from "../types";

const horaLocal = new Intl.DateTimeFormat("es-MX", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

interface Props {
  usuarioId: string;
  mensajes: Mensaje[] | null;
  error: string | null;
  onReintentar: () => void;
}

export default function Mensajes({ usuarioId, mensajes, error, onReintentar }: Props) {
  const fallo = error && (
    <>
      <p className="error">{error}</p>
      <button className="btn secundario" onClick={onReintentar}>Reintentar</button>
    </>
  );
  if (!mensajes?.length && fallo) return fallo;
  if (!mensajes) return <p className="cargando">Cargando mensajes...</p>;
  if (mensajes.length === 0) return <p className="vacio">Todavía no hay mensajes en este espacio.</p>;

  return (
    <>
      {fallo}
      <ol className="mensajes">
        {mensajes.map(({ id, autor, enviado_en, texto }) => (
          <li key={id} className={autor.id === usuarioId ? "propio" : undefined}>
            <strong>{autor.nombre}</strong> · {autor.empresa} ·{" "}
            <time dateTime={enviado_en}>{horaLocal.format(new Date(enviado_en))}</time>
            <p>{texto}</p>
          </li>
        ))}
      </ol>
    </>
  );
}
