// Bot de seguimiento: muestra las acciones del día y permite conversar con el agente.
import { useEffect, useRef, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";

export default function Seguimiento({ token, irA }) {
  const [datos, setDatos] = useState(null);
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const finRef = useRef(null);

  // Al abrir la pantalla el backend genera el mensaje del día si aún no existe
  useEffect(() => {
    llamar("/api/seguimiento", token)
      .then(setDatos)
      .catch((e) => setError(e.message));
  }, [token]);

  // Mantiene visible el último mensaje
  useEffect(() => {
    finRef.current?.scrollIntoView({ block: "end" });
  }, [datos]);

  async function enviar(evento) {
    evento.preventDefault();
    if (!texto.trim()) return;
    setEnviando(true);
    setError("");
    try {
      const nuevos = await llamar("/api/seguimiento/mensaje", token, {
        metodo: "POST",
        cuerpo: { texto },
      });
      setDatos((previo) => ({ ...previo, mensajes: [...previo.mensajes, ...nuevos] }));
      setTexto("");
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  if (!datos) return error ? <p role="alert">{error}</p> : <p>Cargando seguimiento…</p>;

  return (
    <section>
      <h2>Seguimiento diario</h2>

      {datos.aviso && (
        <p className="nota" role="status">
          {datos.aviso}{" "}
          {!datos.tiene_plan && <button onClick={() => irA("plan")}>Ir a Mi plan</button>}
        </p>
      )}

      <div className="chat" aria-live="polite">
        {datos.mensajes.length === 0 && datos.tiene_plan && (
          <p className="aviso">Aún no hay mensajes.</p>
        )}
        {datos.mensajes.map((m) => (
          <div key={m.id} className={`burbuja ${m.rol}`}>
            {m.tipo === "diario" && <span className="etiqueta">Acciones del día</span>}
            {/* El texto del agente se muestra como texto plano para no ejecutar HTML */}
            <p>{m.contenido}</p>
            <time>{new Date(m.creado_en).toLocaleString("es-PE")}</time>
            {m.rol === "bot" && <Valoracion token={token} interaccionId={m.interaccion_id} />}
          </div>
        ))}
        <div ref={finRef} />
      </div>

      {datos.tiene_plan && (
        <form className="enviar" onSubmit={enviar}>
          <input
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            maxLength={2000}
            placeholder="Pregunta al bot sobre tu plan o cuéntale tu avance…"
            aria-label="Mensaje para el bot de seguimiento"
          />
          <button type="submit" disabled={enviando || !texto.trim()}>
            {enviando ? "Enviando…" : "Enviar"}
          </button>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
