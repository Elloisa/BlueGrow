// Feedback: el colaborador registra la calificación que le dio su jefe (puntaje 1-5 por
// competencia del diccionario y calificación general) y los comentarios recibidos.
// Los comentarios replantean las acciones y el cronograma del plan; el seguimiento diario
// toma las actividades actualizadas.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";
import { Alerta, Bloque, Cargando, Encabezado, Mascota, fechaCorta } from "../components/ui.jsx";

const LETRAS = ["A", "B", "C", "D", "E"];

export default function Feedback({ token, irA }) {
  const [competencias, setCompetencias] = useState(null);
  const [niveles, setNiveles] = useState({});
  const [puntajes, setPuntajes] = useState({});
  const [calificacion, setCalificacion] = useState("");
  const [texto, setTexto] = useState("");
  const [historial, setHistorial] = useState([]);
  const [resultado, setResultado] = useState(null);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");

  function cargarHistorial() {
    llamar("/api/feedback", token).then(setHistorial).catch((e) => setError(e.message));
  }

  useEffect(() => {
    llamar("/api/plan/formulario", token)
      .then((f) => { setCompetencias(f.competencias); setNiveles(f.niveles); })
      .catch((e) => setError(e.message));
    cargarHistorial();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  async function enviar(evento) {
    evento.preventDefault();
    setEnviando(true);
    setError("");
    setResultado(null);
    try {
      const r = await llamar("/api/feedback", token, {
        metodo: "POST",
        cuerpo: { puntajes, calificacion: calificacion || null, texto: texto || null },
      });
      setResultado(r);
      setPuntajes({});
      setCalificacion("");
      setTexto("");
      cargarHistorial();
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  if (!competencias) return error ? <Alerta mensaje={error} /> : <Cargando />;

  const grupos = [
    { titulo: "Competencias core", items: competencias.slice(0, 5) },
    { titulo: "Competencias específicas", items: competencias.slice(5) },
  ];
  const marcadas = Object.keys(puntajes).length;

  return (
    <section>
      <Encabezado
        cmd="$ git pull origin jefe"
        eyebrow="Feedback"
        titulo="Lo que te dijo tu jefe"
        lead="Registra la calificación y los comentarios de tu evaluación. Con ellos el agente replantea tus acciones y tu cronograma, y tus metas diarias se actualizan."
      />

      <div className="principal">
        <form onSubmit={enviar} className="columna" style={{ gap: 16 }}>
          <Bloque titulo="Calificación general" detalle="la que te dio tu jefe (opcional)">
            <div className="escala letras" role="group" aria-label="Calificación general">
              {LETRAS.map((l) => (
                <button key={l} type="button" aria-pressed={calificacion === l} onClick={() => setCalificacion(calificacion === l ? "" : l)}>
                  {l}
                </button>
              ))}
            </div>
          </Bloque>

          {grupos.map((g) => (
            <Bloque key={g.titulo} titulo={g.titulo} detalle="1 No lo describe · 5 Referente">
              <div className="puntajes">
                {g.items.map((c) => (
                  <div className="puntaje" key={c.codigo}>
                    <span>
                      {c.nombre}
                      <small>{puntajes[c.codigo] ? niveles[puntajes[c.codigo]] : "Sin calificar"}</small>
                    </span>
                    <div className="escala" role="group" aria-label={`Puntaje de ${c.nombre}`}>
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button
                          key={n}
                          type="button"
                          title={niveles[n]}
                          aria-pressed={puntajes[c.codigo] === n}
                          onClick={() => {
                            const nuevo = { ...puntajes };
                            if (nuevo[c.codigo] === n) delete nuevo[c.codigo];
                            else nuevo[c.codigo] = n;
                            setPuntajes(nuevo);
                          }}
                        >
                          {n}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </Bloque>
          ))}

          <Bloque titulo="Comentarios del feedback recibido" detalle="replantean tu plan">
            <textarea
              rows={4}
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              maxLength={4000}
              placeholder="Ej.: Debe ganar más exposición frente al cliente y documentar mejor sus soluciones."
              aria-label="Comentarios del feedback recibido"
            />
          </Bloque>

          <div className="fila">
            <button type="submit" disabled={enviando || marcadas === 0}>
              {enviando ? "Registrando y replanteando tu plan…" : "Registrar feedback"}
            </button>
            <span className="aviso">{marcadas} de {competencias.length} competencias calificadas</span>
          </div>
          <Alerta mensaje={error} />
        </form>

        <div className="columna">
          {resultado ? (
            <>
              <Mascota tono={resultado.plan_actualizado ? "exito" : ""}>
                <span>
                  Feedback registrado{resultado.calificacion ? <> con calificación <b>{resultado.calificacion}</b></> : null}
                  {resultado.promedio !== null && <> · promedio <b>{resultado.promedio} / 5</b></>}.
                </span>
                {resultado.plan_actualizado ? (
                  <span>Con tus comentarios <b>replanteé tu plan</b>. Tus metas de hoy ya toman las acciones nuevas.</span>
                ) : (
                  <span>No pude replantear tu plan esta vez{resultado.sugerencia === null ? " (¿ya generaste tu plan?)" : ""}.</span>
                )}
                <div className="acciones">
                  <button className="ambar" onClick={() => irA("plan")}>Ver mi plan</button>
                  <button className="secundario" onClick={() => irA("seguimiento")}>Ver mis metas</button>
                </div>
              </Mascota>
              {(resultado.sugerencia || resultado.cambios.length > 0) && (
                <Bloque titulo="Qué cambió en tu plan">
                  {resultado.sugerencia && <p>{resultado.sugerencia}</p>}
                  <ul style={{ margin: 0, paddingLeft: 18 }}>
                    {resultado.cambios.map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                  <Valoracion token={token} interaccionId={resultado.interaccion_id} />
                </Bloque>
              )}
            </>
          ) : (
            <Mascota>
              <span>Califica las competencias que evaluó tu jefe. Si alguna no se evaluó, déjala en blanco.</span>
            </Mascota>
          )}

          <Bloque titulo="Tus feedbacks" detalle={`${historial.length} registrado(s)`}>
            {historial.length === 0 ? (
              <p className="nota">Aún no registras feedback.</p>
            ) : (
              <div className="tabla">
                <table>
                  <thead><tr><th>Fecha</th><th>Calif.</th><th className="num">Prom.</th><th>Comentarios</th></tr></thead>
                  <tbody>
                    {historial.map((f) => (
                      <tr key={f.id}>
                        <td>{fechaCorta(f.fecha)}</td>
                        <td>{f.calificacion || "—"}</td>
                        <td className="num">{f.promedio ?? "—"}</td>
                        <td>{f.texto || <span className="aviso">Sin comentarios</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Bloque>
        </div>
      </div>
    </section>
  );
}
