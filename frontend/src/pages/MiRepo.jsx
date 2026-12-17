// Mi repo y mi avance: el semestre de un vistazo (juego), la escalera hacia la posición
// futura, las metas de hoy, los últimos commits y el histórico de calificaciones del jefe.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import {
  Alerta, Barra, Bloque, Cargando, Encabezado, Mascota, MASCOTA, fechaCorta, textoCalificacion,
} from "../components/ui.jsx";

const NIVEL_XP = 500;

function Escalera({ avance }) {
  const pct = avance?.avance?.porcentaje ?? 0;
  const escalon = pct >= 67 ? 2 : pct >= 34 ? 1 : 0;
  const alturas = [46, 74, 102];
  return (
    <div>
      <div className="escalera" aria-label={`Avance del plan: ${pct}%`}>
        <div className="e1">Hoy</div>
        <div className="e2">En camino</div>
        <div className="e3">Meta</div>
        <img
          src={MASCOTA}
          alt=""
          style={{ left: `calc(${escalon * 33.3}% + 8%)`, bottom: alturas[escalon] - 4 }}
        />
      </div>
      <div className="escalones-texto">
        <span>Posición actual<b>{avance?.posicion_actual || "—"}</b></span>
        <span style={{ textAlign: "right" }}>
          Posición futura<b>{avance?.posicion_futura || "Defínela en tu PDI"}</b>
        </span>
      </div>
    </div>
  );
}

function etiquetaSemana(semanaActual, indice, total) {
  const [a, m, d] = semanaActual.split("-").map(Number);
  const fecha = new Date(Date.UTC(a, m - 1, d - 7 * (total - 1 - indice)));
  return `Semana del ${fechaCorta(fecha.toISOString())}`;
}

export default function MiRepo({ token, perfil, irA }) {
  const [juego, setJuego] = useState(null);
  const [avance, setAvance] = useState(null);
  const [hoy, setHoy] = useState(null);
  const [commits, setCommits] = useState([]);
  const [calificaciones, setCalificaciones] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const fallo = (e) => setError(e.message);
    llamar("/api/juego", token).then(setJuego).catch(fallo);
    llamar("/api/plan/avance", token).then(setAvance).catch(fallo);
    llamar("/api/seguimiento/hoy", token).then(setHoy).catch(fallo);
    llamar("/api/commit", token).then(setCommits).catch(fallo);
    llamar("/api/feedback", token).then(setCalificaciones).catch(fallo);
  }, [token]);

  if (!juego || !avance) return error ? <Alerta mensaje={error} /> : <Cargando texto="Cargando tu repo…" />;

  const nombre = perfil.nombre.split(" ")[0];
  const total = juego.celdas.length;
  const sinCommit = juego.celdas[total - 1] === 0;
  const pendientes = hoy?.pendientes ?? 0;
  const pct = avance.avance.porcentaje;

  let mensaje;
  if (!avance.tiene_plan) {
    mensaje = (
      <>
        <span>Hola, <b>{nombre}</b>. Empecemos por tu PDI y tu FODA: con eso armo tu plan de carrera.</span>
        <div className="acciones"><button className="ambar" onClick={() => irA("plan")}>Armar mi plan</button></div>
      </>
    );
  } else if (pendientes > 0) {
    mensaje = (
      <>
        <span>Hola, <b>{nombre}</b>. Hoy tienes <b>{pendientes} meta(s)</b> de tu plan. Al final del día te pregunto cómo te fue.</span>
        <div className="acciones"><button className="ambar" onClick={() => irA("seguimiento")}>Ver mis metas</button></div>
      </>
    );
  } else if (sinCommit) {
    mensaje = (
      <>
        <span>Aún no registras tu semana, <b>{nombre}</b>. Dos minutos y tus logros quedan guardados.</span>
        <div className="acciones"><button className="ambar" onClick={() => irA("seguimiento")}>Hacer mi commit</button></div>
      </>
    );
  } else {
    mensaje = (
      <span>
        ¡Bien, <b>{nombre}</b>! Llevas <b>{pct}%</b> de tu plan hacia <b>{avance.posicion_futura || "tu meta"}</b>.
      </span>
    );
  }

  return (
    <section>
      <Encabezado
        cmd={`$ git log --author="${nombre.toLowerCase()}"`}
        eyebrow="Mi repo · mi avance"
        titulo={`Tu semestre, ${nombre}`}
        lead="Tu historial de logros, tu racha y cuánto te falta para tu próxima posición, en una sola vista."
      />

      <div className="dos">
        <div className="columna">
          <Mascota>{mensaje}</Mascota>

          <Bloque titulo="Tu escalera de carrera" detalle={avance.ruta ? `ruta ${avance.ruta}` : "sin plan aún"}>
            <Escalera avance={avance} />
            <div style={{ marginTop: 14 }}>
              <Barra porcentaje={pct} marca etiqueta="Avance del plan" />
              <p className="aviso" style={{ marginTop: 6 }}>
                {avance.tiene_plan
                  ? `${avance.avance.logradas} de ${avance.avance.total} acciones del plan logradas (${pct}%).`
                  : "Genera tu plan en «Plan de carrera» para medir tu avance."}
              </p>
            </div>
          </Bloque>

          <div className="stats">
            <span className="pill x">{juego.xp} XP</span>
            <span className="pill">{juego.commits} commits · {juego.evidencias} evidencias</span>
            <span className="pill">Racha: {juego.racha} semana(s)</span>
            {hoy?.metas?.length > 0 && (
              <span className="pill cielo">
                Hoy: {hoy.metas.filter((m) => m.estado === "logrado").length} de {hoy.metas.length} metas
              </span>
            )}
          </div>

          <Bloque titulo="Tu semestre" detalle="una celda por semana · la última es la actual">
            <div className="sem" role="img" aria-label={`${juego.commits} semanas con commit de ${total}`}>
              {juego.celdas.map((nivel, i) => {
                const vacaciones = juego.vacaciones.includes(i);
                const clases = `l${nivel}${i === total - 1 ? " ahora" : ""}${vacaciones ? " vac" : ""}`;
                const detalle = vacaciones ? "vacaciones" : nivel ? `${nivel} evidencia(s)` : "sin registro";
                return <i key={i} className={clases} title={`${etiquetaSemana(juego.semana_actual, i, total)}: ${detalle}`} />;
              })}
            </div>
            <p className="aviso" style={{ margin: "8px 0 0" }}>
              Más color, más evidencias. Rayado: vacaciones; la racha se pausa, no se rompe.
            </p>
          </Bloque>

          <Bloque titulo="Competencias" detalle="3 evidencias completan una">
            {juego.competencias.length === 0 ? (
              <p className="nota">Aparecerán cuando registres tu primera semana.</p>
            ) : (
              <div className="comp">
                {juego.competencias.map((c) => (
                  <div key={c.codigo} className={c.completa ? "on" : ""}>
                    {c.nombre}
                    <small>{c.completa ? `completa · ${c.evidencias}` : `${c.evidencias} de 3`}</small>
                  </div>
                ))}
              </div>
            )}
          </Bloque>
        </div>

        <div className="columna">
          <Bloque titulo="Nivel de hábito" detalle={`${juego.xp % NIVEL_XP} de ${NIVEL_XP} XP`}>
            <Barra porcentaje={((juego.xp % NIVEL_XP) / NIVEL_XP) * 100} etiqueta="XP para el siguiente nivel" />
            <p className="aviso" style={{ margin: "8px 0 0" }}>
              +20 XP por commit semanal y +20 por competencia completa. Los puntos son solo tuyos: no entran a la
              evaluación de desempeño.
            </p>
          </Bloque>

          <Bloque titulo="Metas de hoy" detalle={hoy ? fechaCorta(hoy.fecha) : ""}>
            {!hoy?.tiene_plan ? (
              <p className="nota">Cuando tengas plan, aquí verás tus metas diarias.</p>
            ) : (
              <>
                <ul className="log">
                  {hoy.metas.map((m) => (
                    <li key={m.id}>
                      <b>{m.estado === "logrado" ? "✓ logrado" : m.estado === "mas_tiempo" ? "⏱ más tiempo" : m.estado === "no_logrado" ? "✗ no logrado" : "○ pendiente"}</b>{" "}
                      {m.descripcion}
                    </li>
                  ))}
                </ul>
                <p style={{ margin: "10px 0 0" }}>
                  <button className="suave" onClick={() => irA("seguimiento")}>Ir a Commit y seguimiento</button>
                </p>
              </>
            )}
          </Bloque>

          <Bloque titulo="Últimos commits">
            {commits.length === 0 ? (
              <p className="nota">Todavía no hay commits.</p>
            ) : (
              <ul className="log">
                {commits.slice(0, 6).map((e) => (
                  <li key={e.id}>
                    <time>{fechaCorta(e.fecha_dia)}</time>
                    <b>{e.competencia_nombre.toLowerCase()}:</b> {e.resumen}
                  </li>
                ))}
              </ul>
            )}
          </Bloque>

          <Bloque titulo="Mi avance en calificaciones" detalle="registradas en Feedback">
            {calificaciones.length === 0 ? (
              <p className="nota">
                Registra la calificación de tu jefe en <button className="enlace" onClick={() => irA("feedback")}>Feedback</button>.
              </p>
            ) : (
              <div className="tabla">
                <table>
                  <thead><tr><th>Fecha</th><th>Calificación</th><th>Promedio</th></tr></thead>
                  <tbody>
                    {calificaciones.slice(0, 6).map((c) => (
                      <tr key={c.id}>
                        <td>{fechaCorta(c.fecha)}</td>
                        <td>{c.calificacion || "—"}</td>
                        <td>
                          {c.promedio ?? "—"} / 5
                          <Barra porcentaje={((c.promedio || 0) / 5) * 100} fina etiqueta="Promedio" />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {calificaciones[0] && (
              <p className="aviso" style={{ margin: "8px 0 0" }}>Última: {textoCalificacion(calificaciones[0])}</p>
            )}
          </Bloque>

          {juego.squad.personas > 1 && (
            <Bloque className="oscuro" titulo="Meta del equipo">
              <p style={{ margin: 0 }}>
                {juego.squad.con_commit} de {juego.squad.personas} personas hicieron commit esta semana (meta:{" "}
                {juego.squad.meta}). Se compite contra la meta, nunca entre personas.
              </p>
            </Bloque>
          )}
        </div>
      </div>
      <Alerta mensaje={error} />
    </section>
  );
}
