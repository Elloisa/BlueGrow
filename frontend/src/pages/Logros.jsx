// Mis logros: resumen semanal, línea de tiempo de hitos y evaluación del agente frente a la
// última calificación del jefe (comparación por competencia y veredicto: avanzaste o no).
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";
import {
  Alerta, Bloque, Cargando, Encabezado, Mascota, MASCOTA, MASCOTA_ESCALERA, fechaCorta, textoCalificacion,
} from "../components/ui.jsx";

const ICONOS = { inicio: "★", competencia: "◆", certificacion: "🏅", iniciativa: "✦", feedback: "✉", plan: "⇡", metas: "✓" };

const VEREDICTO = {
  avanzaste: { titulo: "¡Avanzaste!", imagen: MASCOTA_ESCALERA },
  no_avanzaste: { titulo: "Aún no avanzas", imagen: MASCOTA },
  sin_referencia: { titulo: "Falta tu última calificación", imagen: MASCOTA },
};

function Diferencia({ valor }) {
  if (valor === null || valor === undefined) return <span className="dif igual">sin dato</span>;
  if (valor > 0) return <span className="dif mas">▲ +{valor}</span>;
  if (valor < 0) return <span className="dif menos">▼ {valor}</span>;
  return <span className="dif igual">= 0</span>;
}

function Evaluacion({ evaluacion, niveles, token, irA }) {
  const v = VEREDICTO[evaluacion.veredicto];
  return (
    <div className="columna">
      <div className={`veredicto ${evaluacion.veredicto}`} role="status">
        <img src={v.imagen} alt="" />
        <div>
          <strong>{v.titulo}</strong>
          <span>{evaluacion.mensaje}</span>
          {evaluacion.diferencia_media !== null && evaluacion.diferencia_media !== undefined && (
            <div className="chips">
              <span className="chip">Tu jefe: {evaluacion.promedio_jefe ?? "—"} / 5</span>
              <span className="chip">Agente: {evaluacion.promedio_agente ?? "—"} / 5</span>
              <span className="chip">Diferencia media: {evaluacion.diferencia_media > 0 ? "+" : ""}{evaluacion.diferencia_media}</span>
            </div>
          )}
          {evaluacion.veredicto === "sin_referencia" && (
            <div style={{ marginTop: 8 }}><button className="suave" onClick={() => irA("feedback")}>Registrar mi calificación</button></div>
          )}
        </div>
      </div>

      <div className="tabla blk" style={{ padding: 0 }}>
        <table>
          <thead>
            <tr><th>Competencia</th><th className="num">Última calificación</th><th className="num">Evaluación del agente</th><th>Comparativa</th></tr>
          </thead>
          <tbody>
            {evaluacion.filas.map((f) => (
              <tr key={f.codigo}>
                <td>
                  {f.competencia}
                  {f.justificacion && <small>{f.justificacion}</small>}
                </td>
                <td className="num">{f.jefe ?? "—"}{f.jefe ? <small>{niveles?.[f.jefe]}</small> : null}</td>
                <td className="num">{f.agente ?? "—"}{f.agente ? <small>{niveles?.[f.agente]}</small> : null}</td>
                <td><Diferencia valor={f.diferencia} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {evaluacion.resumen && <p className="nota" style={{ margin: 0 }}>{evaluacion.resumen}</p>}
      <p className="aviso" style={{ margin: 0 }}>
        Evaluación del {fechaCorta(evaluacion.fecha)}, hecha por el agente solo con tu evidencia registrada. Es una
        referencia para ti: no reemplaza la evaluación de desempeño.
      </p>
      <Valoracion token={token} interaccionId={evaluacion.interaccion_id} />
    </div>
  );
}

export default function Logros({ token, perfil, irA }) {
  const [datos, setDatos] = useState(null);
  const [evaluando, setEvaluando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("/api/logros", token).then(setDatos).catch((e) => setError(e.message));
  }, [token]);

  async function evaluar() {
    setEvaluando(true);
    setError("");
    try {
      const r = await llamar("/api/logros/evaluar", token, { metodo: "POST" });
      setDatos((d) => ({ ...d, ultima_evaluacion: r, ultima_calificacion: r.ultima_calificacion }));
    } catch (e) {
      setError(e.message);
    } finally {
      setEvaluando(false);
    }
  }

  if (!datos) return error ? <Alerta mensaje={error} /> : <Cargando texto="Cargando tus logros…" />;

  const nombre = perfil.nombre.split(" ")[0];
  const hitosClave = datos.hitos.filter((h) => ["competencia", "certificacion", "iniciativa"].includes(h.tipo)).length;

  return (
    <section>
      <Encabezado
        cmd="$ git tag --list"
        eyebrow="Mis logros"
        titulo="Tu línea de tiempo"
        lead="Tus logros de cada semana, los hitos que marcaste y, cuando quieras, una evaluación del agente frente a tu última calificación."
      />

      <div className="principal">
        <div className="columna">
          <Mascota tono={datos.semanas.length ? "exito" : ""}>
            {datos.semanas.length ? (
              <span>
                <b>{nombre}</b>, llevas {datos.semanas.length} semana(s) con registro y {hitosClave} hito(s) importantes. ¡Sigue así!
              </span>
            ) : (
              <span>Aún no hay logros. Haz tu primer <b>commit semanal</b> o marca tus metas del día.</span>
            )}
          </Mascota>

          <Bloque titulo="Evaluación por el agente" detalle={`última calificación: ${textoCalificacion(datos.ultima_calificacion)}`}>
            <p className="nota">
              El agente revisa tus logros, metas cumplidas e iniciativas y estima tu nivel en cada competencia (1 a 5). Luego lo compara con
              la última calificación de tu jefe y te dice si avanzaste.
            </p>
            <button onClick={evaluar} disabled={evaluando}>
              {evaluando ? "El agente está evaluando tus logros…" : datos.ultima_evaluacion ? "Generar una evaluación nueva" : "Generar evaluación con el agente"}
            </button>
            <Alerta mensaje={error} />
          </Bloque>

          {datos.ultima_evaluacion && (
            <Evaluacion evaluacion={datos.ultima_evaluacion} niveles={datos.niveles} token={token} irA={irA} />
          )}

          <Bloque titulo="Resumen semanal" detalle={`${datos.semanas.length} semana(s)`}>
            {datos.semanas.length === 0 && <p className="nota">Tus semanas aparecerán aquí.</p>}
            {datos.semanas.slice(0, 12).map((s) => (
              <article className="semana" key={s.semana}>
                <h5>
                  Semana del {fechaCorta(s.semana)}
                  <span className="chips" style={{ margin: 0 }}>
                    {s.logros.length > 0 && <span className="chip xp">{s.logros.length} logro(s)</span>}
                    {s.metas_logradas > 0 && <span className="chip cielo">{s.metas_logradas} meta(s)</span>}
                    {s.iniciativas.length > 0 && <span className="chip morado">{s.iniciativas.length} iniciativa(s)</span>}
                  </span>
                </h5>
                <p className="nota" style={{ margin: 0 }}>{s.resumen}</p>
                {(s.logros.length > 0 || s.iniciativas.length > 0) && (
                  <ul>
                    {s.logros.map((l, i) => <li key={i}><b>{l.competencia}:</b> {l.resumen}</li>)}
                    {s.iniciativas.map((t, i) => <li key={`i${i}`}><b>Iniciativa:</b> {t}</li>)}
                  </ul>
                )}
              </article>
            ))}
          </Bloque>
        </div>

        <div className="columna">
          <Bloque titulo="Hitos importantes" detalle="lo más reciente primero">
            {datos.hitos.length === 0 ? (
              <p className="nota">Aquí aparecerán tus hitos: competencias completas, certificaciones, iniciativas y feedback.</p>
            ) : (
              <ul className="timeline">
                {datos.hitos.slice(0, 30).map((h, i) => (
                  <li key={i} className={h.tipo}>
                    <time>{fechaCorta(h.fecha)}</time>
                    <span aria-hidden="true">{ICONOS[h.tipo] || "•"} </span>
                    {h.titulo}
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
          <Bloque className="oscuro" titulo="¿Cómo se forma tu línea de tiempo?">
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 14.5 }}>
              <li>Cada <b>commit semanal</b> suma logros por competencia.</li>
              <li>Tres logros de una competencia la <b>completan</b> y marcan un hito.</li>
              <li>Las <b>metas diarias</b> logradas e <b>iniciativas</b> propias también cuentan.</li>
              <li>El <b>feedback</b> de tu jefe y cada <b>plan</b> nuevo quedan registrados.</li>
            </ul>
          </Bloque>
        </div>
      </div>
    </section>
  );
}
