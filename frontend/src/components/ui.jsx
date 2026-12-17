// Piezas visuales compartidas del sistema de diseño de BlueGrow.

export const MASCOTA = "/marca/mascota.png";
export const MASCOTA_ESCALERA = "/marca/mascota-escalera.png";

/** Encabezado de pestaña: comando git, eyebrow, título y bajada. */
export function Encabezado({ cmd, eyebrow, titulo, lead, children }) {
  return (
    <div className="encabezado">
      <div>
        {cmd && <p className="cmd">{cmd}</p>}
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2>{titulo}</h2>
        {lead && <p className="lead">{lead}</p>}
      </div>
      {children}
    </div>
  );
}

/** Tarjeta blanca con título y detalle a la derecha. */
export function Bloque({ titulo, detalle, className = "", children }) {
  return (
    <section className={`blk ${className}`}>
      {titulo && (
        <h4>
          {titulo} {detalle && <small>{detalle}</small>}
        </h4>
      )}
      {children}
    </section>
  );
}

/** La mascota de BlueGrow hablando. tono: normal | alerta | exito. */
export function Mascota({ children, tono = "", grande = false, imagen = MASCOTA }) {
  return (
    <div className={`mascota ${tono} ${grande ? "grande" : ""}`} aria-live="polite">
      <img src={imagen} alt="" aria-hidden="true" />
      <div className="say">{children}</div>
    </div>
  );
}

export function Barra({ porcentaje, marca = false, fina = false, etiqueta }) {
  const valor = Math.max(0, Math.min(100, porcentaje || 0));
  return (
    <div
      className={`bar ${marca ? "marca" : ""} ${fina ? "fina" : ""}`}
      role="progressbar"
      aria-valuenow={valor}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={etiqueta}
    >
      <i style={{ width: `${valor}%` }} />
    </div>
  );
}

export function Cargando({ texto = "Cargando…" }) {
  return <p className="nota">{texto}</p>;
}

export function Alerta({ mensaje }) {
  if (!mensaje) return null;
  return (
    <p className="error" role="alert">
      {mensaje}
    </p>
  );
}

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

/** "2026-12-14" → "14 dic" (sin desfase de zona horaria). */
export function fechaCorta(iso) {
  if (!iso) return "—";
  const [a, m, d] = String(iso).slice(0, 10).split("-").map(Number);
  return `${d} ${MESES[m - 1]}${a !== new Date().getFullYear() ? ` ${a}` : ""}`;
}

export function fechaHora(valor) {
  return valor ? new Date(valor).toLocaleString("es-PE", { dateStyle: "medium", timeStyle: "short" }) : "—";
}

/** Calificación del jefe: letra si la hay, y promedio sobre 5. */
export function textoCalificacion(c) {
  if (!c) return "Sin registrar";
  const partes = [];
  if (c.calificacion) partes.push(c.calificacion);
  if (c.promedio !== null && c.promedio !== undefined) partes.push(`${c.promedio} / 5`);
  return partes.join(" · ") || "Registrada";
}
