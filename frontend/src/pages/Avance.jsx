// Pantalla de avance: indicadores principales, distancia a la meta e histórico de estimados.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";

export default function Avance({ token }) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("/api/avance", token)
      .then(setDatos)
      .catch((e) => setError(e.message));
  }, [token]);

  if (error) return <p role="alert">{error}</p>;
  if (!datos) return <p>Cargando avance…</p>;

  return (
    <section>
      <h2>Mi avance</h2>
      <div className="indicadores">
        <div>
          <span>Rango estimado actual</span>
          <strong>{datos.rango_actual ?? "Sin datos"}</strong>
        </div>
        <div>
          <span>Porcentaje estimado</span>
          <strong>{datos.porcentaje_actual ?? "-"}%</strong>
        </div>
        <div>
          <span>Meta</span>
          <strong>Rango {datos.meta_rango}</strong>
        </div>
      </div>

      <h3>Histórico</h3>
      <table>
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Porcentaje</th>
            <th>Rango</th>
          </tr>
        </thead>
        <tbody>
          {datos.historico.map((h) => (
            <tr key={h.fecha}>
              <td>{new Date(h.fecha).toLocaleDateString("es-PE")}</td>
              <td>{h.porcentaje}%</td>
              <td>{h.rango}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
