// Botones "útil / no útil" para valorar una respuesta del agente.
// La valoración se guarda en valoraciones_interaccion y alimenta los KPIs y la mejora del agente.
import { useState } from "react";
import { llamar } from "../api.js";

export default function Valoracion({ token, interaccionId }) {
  const [valor, setValor] = useState(null);
  const [error, setError] = useState("");

  if (!interaccionId) return null;

  async function valorar(util) {
    setError("");
    try {
      await llamar("/api/agente/valorar", token, {
        metodo: "POST",
        cuerpo: { interaccion_id: interaccionId, util },
      });
      setValor(util);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <span className="valoracion">
      <span>¿Te sirvió?</span>
      <button
        type="button"
        className={`mini ${valor === true ? "elegido" : ""}`}
        aria-pressed={valor === true}
        onClick={() => valorar(true)}
      >
        Sí
      </button>
      <button
        type="button"
        className={`mini ${valor === false ? "elegido" : ""}`}
        aria-pressed={valor === false}
        onClick={() => valorar(false)}
      >
        No
      </button>
      {valor !== null && <span className="aviso">Gracias</span>}
      {error && <span role="alert">{error}</span>}
    </span>
  );
}
