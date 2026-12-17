// Commit semanal: el colaborador cuenta su semana y el agente (ICA) la ordena por competencia.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";

export default function Commit({ token, irA }) {
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [historial, setHistorial] = useState([]);
  const [error, setError] = useState("");

  function cargarHistorial() {
    llamar("/api/commit", token).then(setHistorial).catch((e) => setError(e.message));
  }
  useEffect(cargarHistorial, [token]);

  async function enviar(evento) {
    evento.preventDefault();
    if (texto.trim().length < 3) return;
    setEnviando(true);
    setError("");
    setResultado(null);
    try {
      setResultado(await llamar("/api/commit", token, { metodo: "POST", cuerpo: { texto } }));
      setTexto("");
      cargarHistorial();
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section>
      <p className="cmd">$ git commit -m "mi semana"</p>
      <h2>Commit semanal</h2>
      <p>Cuenta en dos o tres líneas qué lograste esta semana. No incluyas nombres de clientes ni datos confidenciales.</p>

      <form onSubmit={enviar}>
        <textarea
          rows={4}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={2000}
          placeholder="Ej.: Guié a un compañero nuevo durante el sprint y presenté el avance en el comité."
          aria-label="Tu semana"
        />
        <div>
          <button type="submit" disabled={enviando || texto.trim().length < 3}>
            {enviando ? "El agente está ordenando tu semana…" : "Hacer commit"}
          </button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}

      {resultado && (
        <div className="burbuja bot" aria-live="polite">
          <span className="etiqueta">Commit registrado</span>
          <p>{resultado.respuesta}</p>
          {resultado.evidencias.length === 0 ? (
            <p className="aviso">No se identificó ningún logro para guardar. Prueba con más detalle.</p>
          ) : (
            <ul>
              {resultado.evidencias.map((e) => (
                <li key={e.id}><strong>{e.competencia_nombre}:</strong> {e.resumen}</li>
              ))}
            </ul>
          )}
          <Valoracion token={token} interaccionId={resultado.interaccion_id} />
          <p><button className="secundario" onClick={() => irA("repo")}>Ver mi repo</button></p>
        </div>
      )}

      <h3>Tu historial</h3>
      {historial.length === 0 ? (
        <p className="aviso">Todavía no hay commits.</p>
      ) : (
        <ul className="log">
          {historial.slice(0, 12).map((e) => (
            <li key={e.id}>
              <time>{e.fecha_dia}</time> <strong>{e.competencia_nombre}</strong> {e.resumen}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
