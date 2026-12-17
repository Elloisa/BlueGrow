// Plan de carrera en tres pasos:
// 1. PDI: formulario basado en «Mi PDI 2025.xlsx» (plan de carrera, autodiagnóstico y PDI).
// 2. FODA: preguntas base por cuadrante; el agente redacta el FODA con las respuestas.
// 3. Mi plan: FODA, competencias requeridas para la posición futura, acciones, cronograma
//    y fuentes de información, generados por el agente con la base de conocimiento.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";
import { Alerta, Bloque, Cargando, Encabezado, Mascota, fechaCorta } from "../components/ui.jsx";

const NIVELES = ["", "1", "2", "3", "4", "5"];

const FODA = {
  fortalezas: {
    titulo: "Fortalezas", letra: "F", clase: "f",
    preguntas: [
      "¿En qué destaco?",
      "¿Cuáles son mis puntos fuertes?",
      "¿Qué hago mejor que los demás?",
      "¿Qué actividades me resultan más gratificantes?",
      "¿En qué tipo de ambiente rindo mejor?",
    ],
  },
  debilidades: {
    titulo: "Debilidades", letra: "D", clase: "d",
    preguntas: [
      "¿Qué áreas debo mejorar según mi última evaluación?",
      "¿Qué tareas evito o me cuestan más?",
      "¿Qué conocimientos o certificaciones me faltan?",
      "¿Qué hábitos me restan productividad?",
    ],
  },
  oportunidades: {
    titulo: "Oportunidades", letra: "O", clase: "o",
    preguntas: [
      "¿Qué proyectos, tecnologías o tendencias puedo aprovechar?",
      "¿Qué formación o mentoría tengo a mi alcance en Bluetab?",
      "¿Qué necesidades del cliente o del equipo puedo cubrir?",
      "¿Con quién puedo hacer networking para crecer?",
    ],
  },
  amenazas: {
    titulo: "Amenazas", letra: "A", clase: "a",
    preguntas: [
      "¿Qué obstáculos enfrento en mi trabajo?",
      "¿Qué cambios del mercado o de la tecnología me afectan?",
      "¿Qué podría frenar mi plan (carga, tiempo, recursos)?",
    ],
  },
};

const objetivoVacio = () => ({
  competencia: "", accion: "", como_70: "", como_20: "", como_10: "", recursos: "", entregable: "", indicador: "", fecha: "",
});

function pdiInicial(guardado, competencias) {
  const g = guardado || {};
  const porCodigo = Object.fromEntries((g.autodiagnostico || []).map((a) => [a.codigo, a]));
  return {
    proposito: "", sueno: "", categoria_deseada: "", area: "", cuando: "",
    referente: "", referente_formacion: "", referente_experiencia: "", referente_cualidades: "",
    resultado_evaluacion: "", recomendaciones_evaluacion: "",
    ...g,
    hitos: [0, 1, 2, 3, 4].map((i) => (g.hitos || [])[i] || ""),
    autodiagnostico: competencias.map((c) => ({
      codigo: c.codigo, competencia: c.nombre, nivel_actual_requerido: "", resultado_ultima: "",
      nivel_deseado_requerido: "", prioridad: "", ...porCodigo[c.codigo],
    })),
    objetivos: g.objetivos?.length ? g.objetivos : [objetivoVacio()],
    dimension_personal: { dimension: "", accion: "", como_sabre: "", fecha: "", ...g.dimension_personal },
  };
}

function fodaInicial(guardado) {
  const g = guardado || {};
  return {
    comentarios_evaluacion: g.comentarios_evaluacion || "",
    ...Object.fromEntries(Object.keys(FODA).map((k) => [k, { ...(g[k] || {}) }])),
  };
}

const pdiCompleto = (p) => Boolean(p.proposito && p.sueno && p.categoria_deseada && p.objetivos.some((o) => o.accion));
const fodaCompleto = (f) => Object.keys(FODA).every((k) => Object.values(f[k] || {}).some((v) => v.trim()));

// ---------------------------------------------------------------- Paso 1: PDI

function FormPDI({ pdi, setPdi, competencias, nivel }) {
  const campo = (clave) => ({ value: pdi[clave] || "", onChange: (e) => setPdi({ ...pdi, [clave]: e.target.value }) });
  const fila = (i, clave, valor) => {
    const autodiagnostico = pdi.autodiagnostico.map((a, j) => (j === i ? { ...a, [clave]: valor } : a));
    setPdi({ ...pdi, autodiagnostico });
  };
  const objetivo = (i, clave, valor) =>
    setPdi({ ...pdi, objetivos: pdi.objetivos.map((o, j) => (j === i ? { ...o, [clave]: valor } : o)) });
  const dim = (clave) => ({
    value: pdi.dimension_personal[clave] || "",
    onChange: (e) => setPdi({ ...pdi, dimension_personal: { ...pdi.dimension_personal, [clave]: e.target.value } }),
  });

  return (
    <Bloque titulo="Mi Plan de Desarrollo Individual" detalle="basado en la plantilla «Mi PDI» de Bluetab">
      <div className="seccion-form">
        <h3>Mi plan de carrera</h3>
        <label>Mi propósito en la vida es…<textarea rows={2} {...campo("proposito")} /></label>
        <div className="rejilla-2">
          <label>Mi sueño profesional en Bluetab es…<input {...campo("sueno")} placeholder="Ej.: ser Data Engineer Senior y mentor" /></label>
          <label>
            Posición futura (categoría a la que apunto)
            <input {...campo("categoria_deseada")} placeholder="Ej.: Consultor Senior" />
            <small>Tu posición actual es {nivel}.</small>
          </label>
          <label>Área o asignación<input {...campo("area")} placeholder="Ej.: Ingeniería de datos" /></label>
          <label>¿Cuándo lo quieres lograr?<input {...campo("cuando")} placeholder="Ej.: diciembre 2027" /></label>
        </div>
        <div>
          <p style={{ fontWeight: 700, marginBottom: 6 }}>¿Qué pasos tendría que dar para lograr mi sueño?</p>
          <p className="ayuda">Qué aprender, qué experiencias vivir, en qué certificarte y qué competencias dominar. El hito 1 es el primer paso; el 5, tu sueño.</p>
          <div className="hitos">
            {pdi.hitos.map((h, i) => (
              <label key={i}>
                <span>Hito {i + 1}</span>
                <input
                  value={h}
                  onChange={(e) => setPdi({ ...pdi, hitos: pdi.hitos.map((x, j) => (j === i ? e.target.value : x)) })}
                />
              </label>
            ))}
          </div>
        </div>
        <div className="rejilla-2">
          <label>¿Tienes algún referente?<small>Alguien con el perfil que quieres alcanzar (no hace falta su nombre)</small><input {...campo("referente")} /></label>
          <label>¿Qué formación tiene?<input {...campo("referente_formacion")} /></label>
          <label>¿Qué experiencia tiene?<input {...campo("referente_experiencia")} /></label>
          <label>¿Qué cualidades te gustaría aprenderle?<input {...campo("referente_cualidades")} /></label>
        </div>
      </div>

      <div className="seccion-form">
        <h3>Autodiagnóstico de competencias</h3>
        <p className="ayuda">
          Ten a mano el diccionario de competencias y el resultado de tu evaluación de desempeño (o tu autoevaluación).
          Escala: 1 No lo describe · 2 Requiere desarrollo · 3 Lo describe · 4 Sobresaliente · 5 Referente.
        </p>
        <div className="tabla">
          <table className="autodiag">
            <thead>
              <tr>
                <th>Competencia</th><th>Requerido en mi categoría actual</th><th>Resultado de mi última evaluación</th>
                <th>Requerido en la categoría deseada</th><th>Prioridad para trabajar</th>
              </tr>
            </thead>
            <tbody>
              {pdi.autodiagnostico.map((a, i) => (
                <tr key={a.codigo}>
                  <td>
                    {a.competencia}
                    <small>{i < 5 ? "Core" : "Específica"}</small>
                  </td>
                  {["nivel_actual_requerido", "resultado_ultima", "nivel_deseado_requerido"].map((clave) => (
                    <td key={clave}>
                      <select value={a[clave] ?? ""} onChange={(e) => fila(i, clave, e.target.value)} aria-label={`${a.competencia}: ${clave}`}>
                        {NIVELES.map((n) => <option key={n} value={n}>{n || "—"}</option>)}
                      </select>
                    </td>
                  ))}
                  <td>
                    <select value={a.prioridad ?? ""} onChange={(e) => fila(i, "prioridad", e.target.value)} aria-label={`${a.competencia}: prioridad`}>
                      {["", ...competencias.map((_, j) => String(j + 1))].map((n) => <option key={n} value={n}>{n || "—"}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="seccion-form">
        <h3>Mi PDI del semestre</h3>
        <div className="rejilla-2">
          <label>Resultado de mi evaluación de desempeño<input {...campo("resultado_evaluacion")} placeholder="Ej.: B" /></label>
          <label>Recomendaciones de la evaluación<input {...campo("recomendaciones_evaluacion")} /></label>
        </div>
        {pdi.objetivos.map((o, i) => (
          <div className="objetivo" key={i}>
            <header>
              Objetivo {i + 1}
              {pdi.objetivos.length > 1 && (
                <button type="button" className="mini" onClick={() => setPdi({ ...pdi, objetivos: pdi.objetivos.filter((_, j) => j !== i) })}>
                  Quitar
                </button>
              )}
            </header>
            <div className="rejilla-2">
              <label>
                Competencia a fortalecer o acelerar
                <select value={o.competencia} onChange={(e) => objetivo(i, "competencia", e.target.value)}>
                  <option value="">Elige una</option>
                  {competencias.map((c) => <option key={c.codigo}>{c.nombre}</option>)}
                  <option>Otra (objetivo del proyecto)</option>
                </select>
              </label>
              <label>¿Qué voy a desarrollar? (acción)<input value={o.accion} onChange={(e) => objetivo(i, "accion", e.target.value)} placeholder="Ej.: Obtener la certificación AZ-900" /></label>
            </div>
            <div className="rejilla-3">
              <label>70 % · en la práctica<input value={o.como_70} onChange={(e) => objetivo(i, "como_70", e.target.value)} placeholder="Aplicándolo en el proyecto" /></label>
              <label>20 % · con otros<input value={o.como_20} onChange={(e) => objetivo(i, "como_20", e.target.value)} placeholder="Feedback, mentoría" /></label>
              <label>10 % · formación<input value={o.como_10} onChange={(e) => objetivo(i, "como_10", e.target.value)} placeholder="Cursos, lecturas" /></label>
            </div>
            <div className="rejilla-2">
              <label>Recursos (dinero, tiempo…)<input value={o.recursos} onChange={(e) => objetivo(i, "recursos", e.target.value)} /></label>
              <label>Entregable<input value={o.entregable} onChange={(e) => objetivo(i, "entregable", e.target.value)} /></label>
              <label>Indicador<input value={o.indicador} onChange={(e) => objetivo(i, "indicador", e.target.value)} placeholder="¿Cómo sabré que lo logré?" /></label>
              <label>Fecha de cumplimiento<input type="date" value={o.fecha} onChange={(e) => objetivo(i, "fecha", e.target.value)} /></label>
            </div>
          </div>
        ))}
        {pdi.objetivos.length < 6 && (
          <div>
            <button type="button" className="suave" onClick={() => setPdi({ ...pdi, objetivos: [...pdi.objetivos, objetivoVacio()] })}>
              + Agregar objetivo
            </button>
          </div>
        )}
      </div>

      <div className="seccion-form">
        <h3>Dimensión personal <small className="ayuda">opcional</small></h3>
        <div className="rejilla-2">
          <label>Dimensión a fortalecer<input {...dim("dimension")} placeholder="Ej.: salud, finanzas, vida social" /></label>
          <label>¿Qué voy a desarrollar?<input {...dim("accion")} /></label>
          <label>¿Cómo sabré que he cumplido?<input {...dim("como_sabre")} /></label>
          <label>Fecha<input type="date" {...dim("fecha")} /></label>
        </div>
      </div>
    </Bloque>
  );
}

// ---------------------------------------------------------------- Paso 2: FODA

function FormFODA({ foda, setFoda }) {
  const responder = (cuadrante, pregunta, valor) =>
    setFoda({ ...foda, [cuadrante]: { ...foda[cuadrante], [pregunta]: valor } });
  return (
    <>
      <div className="cuadrantes">
        {Object.entries(FODA).map(([clave, c]) => (
          <div className={`cuadrante ${c.clase}`} key={clave}>
            <h4><i>{c.letra}</i>{c.titulo}</h4>
            {c.preguntas.map((p) => (
              <label key={p}>
                {p}
                <textarea rows={2} value={foda[clave]?.[p] || ""} onChange={(e) => responder(clave, p, e.target.value)} />
              </label>
            ))}
          </div>
        ))}
      </div>
      <Bloque titulo="Comentarios de tu última evaluación de desempeño" className="lav" detalle="complementan tu análisis">
        <textarea
          rows={3}
          value={foda.comentarios_evaluacion}
          onChange={(e) => setFoda({ ...foda, comentarios_evaluacion: e.target.value })}
          aria-label="Comentarios de tu última evaluación de desempeño"
        />
      </Bloque>
    </>
  );
}

// ---------------------------------------------------------------- Paso 3: plan generado

function texto(item) {
  if (item === null || item === undefined) return "";
  if (typeof item === "string" || typeof item === "number") return String(item);
  return item.accion || item.descripcion || item.texto || item.competencia || JSON.stringify(item);
}

function Cronograma({ filas }) {
  if (!filas?.length) return <p className="nota">El plan no tiene cronograma.</p>;
  const ms = (iso) => new Date(`${iso}T00:00`).getTime();
  const inicio = Math.min(...filas.map((f) => ms(f.inicio)));
  const fin = Math.max(...filas.map((f) => ms(f.fin))) + 86400000;
  const total = fin - inicio;
  const hoy = Date.now();
  return (
    <div className="gantt">
      <div className="fila-g">
        <span />
        <div className="eje"><span>{fechaCorta(filas.reduce((a, f) => (f.inicio < a ? f.inicio : a), filas[0].inicio))}</span><span>{fechaCorta(new Date(fin - 86400000).toISOString())}</span></div>
      </div>
      {filas.map((f) => {
        const izquierda = ((ms(f.inicio) - inicio) / total) * 100;
        const ancho = Math.max(3, ((ms(f.fin) + 86400000 - ms(f.inicio)) / total) * 100);
        return (
          <div className="fila-g" key={f.accion}>
            <span>
              {f.accion}
              {f.origen === "iniciativa" && <span className="chip morado" style={{ marginLeft: 6 }}>iniciativa</span>}
            </span>
            <div className="pista" title={`${fechaCorta(f.inicio)} → ${fechaCorta(f.fin)}`}>
              <div className={`tramo ${f.origen || ""}`} style={{ left: `${izquierda}%`, width: `${ancho}%` }}>
                {fechaCorta(f.inicio)}–{fechaCorta(f.fin)}
              </div>
              {hoy >= inicio && hoy <= fin && <div className="hoy" style={{ left: `${((hoy - inicio) / total) * 100}%` }} />}
            </div>
          </div>
        );
      })}
      <p className="aviso">La línea naranja marca hoy. Tus metas diarias salen de las acciones vigentes.</p>
    </div>
  );
}

function PlanVista({ plan, token, irA }) {
  const c = plan.contenido || {};
  return (
    <div className="columna">
      <Bloque className="oscuro">
        <div className="fila" style={{ justifyContent: "space-between" }}>
          <div>
            <p className="cmd" style={{ color: "var(--amber)" }}>$ git checkout -b {c.ruta || plan.ruta}</p>
            <h3 style={{ fontSize: 26 }}>
              De {c.posicion_actual || "tu posición actual"} a {c.posicion_futura || "tu próxima posición"}
            </h3>
          </div>
          <span className="chip xp">Ruta {plan.ruta}</span>
        </div>
        {c.resumen && <p style={{ margin: "12px 0 0", color: "#dcdcf7" }}>{c.resumen}</p>}
        <p className="aviso" style={{ margin: "10px 0 0", color: "#cfcff0" }}>
          Generado el {fechaCorta(plan.creado_en)} con la base de conocimiento. El plan describe requisitos, no promete ascensos.
        </p>
      </Bloque>

      {c.foda && typeof c.foda === "object" && (
        <div className="cuadrantes">
          {Object.entries(FODA).map(([clave, info]) => (
            <div className={`cuadrante ${info.clase}`} key={clave}>
              <h4><i>{info.letra}</i>{info.titulo}</h4>
              <ul>{(Array.isArray(c.foda[clave]) ? c.foda[clave] : [c.foda[clave]]).filter(Boolean).map((x, i) => <li key={i}>{texto(x)}</li>)}</ul>
            </div>
          ))}
        </div>
      )}

      <div className="dos">
        <Bloque titulo="Competencias requeridas" detalle={`para ${c.posicion_futura || "tu posición futura"}`}>
          {!c.competencias_requeridas?.length ? (
            <p className="nota">Sin datos.</p>
          ) : (
            <div className="tabla">
              <table>
                <thead><tr><th>Competencia</th><th className="num">Actual</th><th className="num">Requerido</th><th>Estado</th></tr></thead>
                <tbody>
                  {c.competencias_requeridas.map((x, i) => {
                    if (typeof x !== "object") return <tr key={i}><td colSpan={4}>{texto(x).replace(/_/g, " ")}</td></tr>;
                    const actual = Number(x.nivel_actual);
                    const requerido = Number(x.nivel_requerido);
                    const medible = !Number.isNaN(actual) && !Number.isNaN(requerido) && x.nivel_requerido !== null;
                    return (
                      <tr key={i}>
                        <td>{x.competencia}</td>
                        <td className="num">{x.nivel_actual ?? "—"}</td>
                        <td className="num">{x.nivel_requerido ?? "—"}</td>
                        <td>
                          {!medible ? <span className="chip">Por definir</span>
                            : actual >= requerido ? <span className="chip cumplido">Cumplido</span>
                            : <span className="chip mal">Brecha de {requerido - actual}</span>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Bloque>

        <Bloque titulo="Acciones a realizar" detalle={`${c.acciones?.length || 0} acciones`}>
          <ol style={{ margin: 0, paddingLeft: 20 }}>
            {(c.acciones || []).map((a, i) => <li key={i} style={{ marginBottom: 6 }}>{texto(a)}</li>)}
          </ol>
          <p style={{ margin: "12px 0 0" }}>
            <button className="suave" onClick={() => irA("seguimiento")}>Ver mis metas de hoy</button>
          </p>
        </Bloque>
      </div>

      <Bloque titulo="Cronograma de trabajo" detalle="fechas de inicio y fin de cada acción">
        <Cronograma filas={c.cronograma} />
      </Bloque>

      {Array.isArray(c.pdi) && c.pdi.length > 0 && (
        <Bloque titulo="PDI propuesto" detalle="modelo 70/20/10">
          <div className="tabla">
            <table>
              <thead><tr><th>Competencia</th><th>Acción</th><th>¿Cómo? (70/20/10)</th><th>Entregable</th><th>Indicador</th><th>Fecha</th></tr></thead>
              <tbody>
                {c.pdi.map((p, i) =>
                  typeof p !== "object" ? (
                    <tr key={i}><td colSpan={6}>{texto(p)}</td></tr>
                  ) : (
                    <tr key={i}>
                      <td>{p.competencia || "—"}</td><td>{p.accion || "—"}</td><td>{p.como_70_20_10 || "—"}</td>
                      <td>{p.entregable || "—"}</td><td>{p.indicador || "—"}</td><td>{p.fecha ? fechaCorta(p.fecha) : "—"}</td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>
        </Bloque>
      )}

      <div className="dos">
        <Bloque titulo="Fuentes de información" detalle="documentos de la base de conocimiento">
          {!c.fuentes?.length ? (
            <p className="nota">El agente no encontró documentos relevantes. Pide al administrador sincronizar la base de conocimiento.</p>
          ) : (
            <ul className="fuentes" style={{ margin: 0, paddingLeft: 18 }}>
              {c.fuentes.map((f) => (
                <li key={f.documento} style={{ marginBottom: 6 }}>
                  {f.url ? <a href={f.url} target="_blank" rel="noreferrer">{f.documento}</a> : f.documento}
                  {f.ubicaciones?.length > 0 && <div className="chips">{f.ubicaciones.map((u) => <span className="chip" key={u}>{u}</span>)}</div>}
                </li>
              ))}
            </ul>
          )}
        </Bloque>

        <Bloque titulo="Ajustes del plan" detalle="por feedback o iniciativas">
          {!c.ajustes?.length ? (
            <p className="nota">Aún no hay ajustes. El plan se replantea solo cuando registras el feedback de tu jefe.</p>
          ) : (
            <ul className="timeline">
              {[...c.ajustes].reverse().map((a, i) => (
                <li key={i} className={a.origen === "feedback" ? "feedback" : "iniciativa"}>
                  <time>{fechaCorta(a.fecha)} · {a.origen}</time>
                  {(a.cambios || []).join(" ")}
                </li>
              ))}
            </ul>
          )}
          <Valoracion token={token} interaccionId={plan.interaccion_id} />
        </Bloque>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Pantalla

export default function Plan({ token, perfil, irA }) {
  const [paso, setPaso] = useState(null);
  const [competencias, setCompetencias] = useState(null);
  const [pdi, setPdi] = useState(null);
  const [foda, setFoda] = useState(null);
  const [plan, setPlan] = useState(undefined); // undefined = cargando, null = sin plan
  const [ruta, setRuta] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [generando, setGenerando] = useState(false);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("/api/plan/formulario", token)
      .then((f) => {
        setCompetencias(f.competencias);
        setPdi(pdiInicial(f.pdi, f.competencias));
        setFoda(fodaInicial(f.foda));
      })
      .catch((e) => setError(e.message));
    llamar("/api/plan/actual", token)
      .then((p) => { setPlan(p); setPaso((actual) => actual || "plan"); })
      .catch(() => { setPlan(null); setPaso((actual) => actual || "pdi"); });
  }, [token]);

  if (!pdi || plan === undefined) return error ? <Alerta mensaje={error} /> : <Cargando texto="Cargando tu plan…" />;

  async function guardar(siguiente) {
    setGuardando(true);
    setError("");
    setMensaje("");
    try {
      await llamar("/api/plan/formulario", token, { metodo: "POST", cuerpo: { pdi, foda } });
      setMensaje("Guardado.");
      if (siguiente) setPaso(siguiente);
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setGuardando(false);
    }
  }

  async function generar() {
    if (!(await guardar())) return;
    setGenerando(true);
    setMensaje("");
    try {
      const nuevo = await llamar("/api/plan/generar", token, { metodo: "POST", cuerpo: { ruta: ruta || null, respuestas_diagnostico: [] } });
      setPlan(nuevo);
      setPaso("plan");
      setMensaje("¡Listo! Tu plan está generado y tus metas diarias ya salen de su cronograma.");
    } catch (e) {
      setError(e.message);
    } finally {
      setGenerando(false);
    }
  }

  const listoPdi = pdiCompleto(pdi);
  const listoFoda = fodaCompleto(foda);

  return (
    <section>
      <Encabezado
        cmd="$ git checkout -b mi-plan"
        eyebrow="Plan de carrera"
        titulo="Tu plan, versionado"
        lead="Completa tu PDI y tu FODA. Con eso, el agente arma tu plan con las competencias que pide tu posición futura, las acciones, su cronograma y las fuentes oficiales."
      />

      <nav className="pasos" aria-label="Pasos del plan">
        <button aria-current={paso === "pdi" ? "step" : undefined} onClick={() => setPaso("pdi")}>
          <b>1</b> PDI {listoPdi && <span className="chip cumplido">listo</span>}
        </button>
        <button aria-current={paso === "foda" ? "step" : undefined} onClick={() => setPaso("foda")}>
          <b>2</b> FODA {listoFoda && <span className="chip cumplido">listo</span>}
        </button>
        <button aria-current={paso === "plan" ? "step" : undefined} onClick={() => setPaso("plan")}>
          <b>3</b> Mi plan {plan && <span className="chip cielo">activo</span>}
        </button>
      </nav>

      {mensaje && <p className="ok" role="status">{mensaje}</p>}
      <Alerta mensaje={error} />

      {paso === "pdi" && (
        <div className="columna">
          <FormPDI pdi={pdi} setPdi={setPdi} competencias={competencias} nivel={perfil.nivel} />
          <div className="fila">
            <button onClick={() => guardar("foda")} disabled={guardando}>{guardando ? "Guardando…" : "Guardar y seguir con el FODA"}</button>
            <button className="secundario" onClick={() => guardar()} disabled={guardando}>Solo guardar</button>
          </div>
        </div>
      )}

      {paso === "foda" && (
        <div className="columna">
          <Mascota>
            <span>Responde con tus palabras: no hace falta que sea perfecto. Con tus respuestas redacto tu <b>FODA</b>.</span>
          </Mascota>
          <FormFODA foda={foda} setFoda={setFoda} />
          <Bloque className="tinta" titulo="Generar mi plan con el agente">
            <div className="fila">
              <select value={ruta} onChange={(e) => setRuta(e.target.value)} style={{ maxWidth: 280 }} aria-label="Ruta">
                <option value="">Que el agente proponga la ruta</option>
                <option value="ascendente">Crecimiento ascendente</option>
                <option value="lateral">Crecimiento lateral</option>
              </select>
              <button className="ambar" onClick={generar} disabled={generando || guardando}>
                {generando ? "El agente está armando tu plan…" : plan ? "Regenerar mi plan" : "Generar mi plan"}
              </button>
              <button className="secundario" style={{ background: "transparent", color: "#fff", borderColor: "#9a9be6" }} onClick={() => guardar()} disabled={guardando}>
                Solo guardar
              </button>
            </div>
            {!listoPdi && <p className="aviso" style={{ color: "#cfcff0", margin: "10px 0 0" }}>Tip: completa tu propósito, tu sueño, tu posición futura y al menos un objetivo del PDI para un plan más preciso.</p>}
            {plan && <p className="aviso" style={{ color: "#cfcff0", margin: "10px 0 0" }}>Tu plan actual quedará archivado; tus iniciativas se conservan.</p>}
          </Bloque>
        </div>
      )}

      {paso === "plan" &&
        (plan ? (
          <PlanVista plan={plan} token={token} irA={irA} />
        ) : (
          <Mascota tono="alerta">
            <span>Aún no tienes plan. Completa tu <b>PDI</b> y tu <b>FODA</b> y lo genero contigo.</span>
            <div className="acciones"><button className="ambar" onClick={() => setPaso("pdi")}>Empezar por mi PDI</button></div>
          </Mascota>
        ))}
    </section>
  );
}
