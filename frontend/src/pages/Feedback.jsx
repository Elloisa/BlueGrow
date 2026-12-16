// Pantalla de feedback: el colaborador registra sus puntajes y recibe el estimado.
import { useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";

// TODO: reemplazar por las competencias core y específicas reales del diccionario de competencias
const COMPETENCIAS = ["comunicacion", "trabajo_en_equipo", "orientacion_cliente", "liderazgo"];

export default function Feedback({ token }) {
  const [puntajes, setPuntajes] = useState(
    Object.fromEntries(COMPETENCIAS.map((c) => [c, 3]))
  );
  const [texto, setTexto] = useState("");
  const [resultado, setResultado] = useState(null);
  const [mensaje, setMensaje] = useState("");

  async function enviar(evento) {
    evento.preventDefault();
    try {
      const respuesta = await llamar("/api/feedback", token, {
        metodo: "POST",
        cuerpo: { texto: texto || null, puntajes },
      });
      setResultado(respuesta);
      setMensaje("Feedback registrado.");
    } catch (error) {
      setMensaje(error.message);
    }
  }

  return (
    <section>
      <h2>Registrar feedback</h2>
      <form onSubmit={enviar}>
        {COMPETENCIAS.map((competencia) => (
          <label key={competencia}>
            {competencia.replace(/_/g, " ")} (1 a 5)
            <input
              type="number"
              min="1"
              max="5"
              value={puntajes[competencia]}
              onChange={(e) =>
                setPuntajes({ ...puntajes, [competencia]: Number(e.target.value) })
              }
            />
          </label>
        ))}
        <label>
          Comentarios del feedback recibido
          <textarea value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={4000} />
        </label>
        <button type="submit">Enviar</button>
      </form>

      {resultado && (
        <div>
          <p>
            Estimado: {resultado.porcentaje_estimado}% (rango {resultado.rango_estimado}).
          </p>
          {resultado.sugerencia && (
            <>
              <p>{resultado.sugerencia}</p>
              <Valoracion token={token} interaccionId={resultado.interaccion_id} />
            </>
          )}
          <p className="aviso">{resultado.aviso}</p>
        </div>
      )}
      {mensaje && <p role="status">{mensaje}</p>}
    </section>
  );
}
