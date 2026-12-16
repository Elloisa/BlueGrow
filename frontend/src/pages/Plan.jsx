// Pantalla del plan: muestra el plan activo o lo genera con el agente de planes.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";

// Muestra una lista simple; el contenido del agente se pinta como texto (nunca como HTML)
function Lista({ titulo, items }) {
  if (!Array.isArray(items) || items.length === 0) return null;
  return (
    <>
      <h3>{titulo}</h3>
      <ul>
        {items.map((item, i) => (
          <li key={i}>{typeof item === "string" ? item : JSON.stringify(item)}</li>
        ))}
      </ul>
    </>
  );
}

export default function Plan({ token, irA }) {
  const [plan, setPlan] = useState(undefined); // undefined = cargando, null = sin plan
  const [ruta, setRuta] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [generando, setGenerando] = useState(false);

  useEffect(() => {
    llamar("/api/plan/actual", token)
      .then(setPlan)
      .catch(() => setPlan(null));
  }, [token]);

  async function generar() {
    setGenerando(true);
    setMensaje("");
    try {
      // Si no se elige ruta, el agente la propone
      const nuevo = await llamar("/api/plan/generar", token, {
        metodo: "POST",
        cuerpo: { ruta: ruta || null, respuestas_diagnostico: [] },
      });
      setPlan(nuevo);
      setMensaje("Plan generado. Tus acciones diarias aparecerán en Seguimiento.");
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setGenerando(false);
    }
  }

  if (plan === undefined) return <p>Cargando plan…</p>;

  const c = plan?.contenido || {};
  const conocidas = ["ruta", "resumen", "pdi", "foda", "competencias_requeridas", "acciones", "fuentes"];
  const otras = Object.fromEntries(Object.entries(c).filter(([k]) => !conocidas.includes(k)));

  return (
    <section>
      <h2>Mi plan de carrera</h2>

      <div className="nota">
        <p>
          {plan
            ? "Puedes generar un plan nuevo; el actual quedará archivado."
            : "Aún no tienes un plan. Elige la ruta que te interesa o deja que el agente la proponga."}
        </p>
        <select value={ruta} onChange={(e) => setRuta(e.target.value)}>
          <option value="">Que el agente proponga</option>
          <option value="lateral">Crecimiento lateral</option>
          <option value="ascendente">Crecimiento ascendente</option>
        </select>{" "}
        <button onClick={generar} disabled={generando}>
          {generando ? "Generando…" : plan ? "Generar plan nuevo" : "Generar plan"}
        </button>
      </div>

      {mensaje && (
        <p role="status">
          {mensaje} {plan && <button onClick={() => irA("seguimiento")}>Ir a Seguimiento</button>}
        </p>
      )}

      {plan && (
        <article>
          <p>
            Ruta: <strong>{plan.ruta}</strong>
          </p>
          {c.resumen && <p>{c.resumen}</p>}
          <Lista titulo="Plan de desarrollo individual (PDI)" items={c.pdi} />
          {c.foda && typeof c.foda === "object" && (
            <>
              <h3>FODA</h3>
              <ul>
                {Object.entries(c.foda).map(([clave, valores]) => (
                  <li key={clave}>
                    <strong>{clave}:</strong>{" "}
                    {Array.isArray(valores) ? valores.join("; ") : String(valores)}
                  </li>
                ))}
              </ul>
            </>
          )}
          <Lista titulo="Competencias requeridas" items={c.competencias_requeridas} />
          <Lista titulo="Acciones" items={c.acciones} />
          {Object.keys(otras).length > 0 && <pre>{JSON.stringify(otras, null, 2)}</pre>}
          {Array.isArray(c.fuentes) && c.fuentes.length > 0 && (
            <>
              <h3>Fuentes consultadas</h3>
              <ul className="fuentes">
                {c.fuentes.map((f) => (
                  <li key={f.documento}>
                    {f.url ? (
                      <a href={f.url} target="_blank" rel="noreferrer">
                        {f.documento}
                      </a>
                    ) : (
                      f.documento
                    )}
                    {f.ubicaciones?.length > 0 && <span className="aviso"> · {f.ubicaciones.join(", ")}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
          <Valoracion token={token} interaccionId={plan.interaccion_id} />
        </article>
      )}
    </section>
  );
}
