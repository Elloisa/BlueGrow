// Commit y seguimiento (una sola pestaña):
// - Metas de hoy tomadas del cronograma del plan. Al final del día el colaborador marca si
//   las logró, si no, o si necesita más tiempo (pasan al día siguiente).
// - Recordatorios: el bot avisa al inicio del día, pregunta al cierre y vuelve a preguntar
//   antes de que termine el día (notificaciones del navegador mientras BlueGrow está abierto).
// - Conversación con el bot de seguimiento.
// - Commit semanal: el colaborador cuenta su semana y el agente la ordena por competencia.
// - Iniciativas propias que no estaban en el plan: se suman como acciones.
import { useCallback, useEffect, useRef, useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";
import { Alerta, Bloque, Cargando, Encabezado, Mascota, MASCOTA, fechaCorta, fechaHora } from "../components/ui.jsx";

const ESTADOS = [
  { valor: "logrado", texto: "✓ Lo logré" },
  { valor: "no_logrado", texto: "✗ No lo logré" },
  { valor: "mas_tiempo", texto: "⏱ Necesito más tiempo" },
];

const minutos = (hhmm) => {
  const [h, m] = String(hhmm || "00:00").split(":").map(Number);
  return h * 60 + m;
};

/** Momento del día según los horarios de recordatorio. */
function faseDelDia(horarios, ahora) {
  const t = ahora.getHours() * 60 + ahora.getMinutes();
  if (t >= minutos(horarios.ultimo)) return "ultimo";
  if (t >= minutos(horarios.cierre)) return "cierre";
  return "dia";
}

const TEXTO_AVISO = {
  dia: (n) => `Tienes ${n} meta(s) para hoy en tu plan.`,
  cierre: (n) => `¿Cómo te fue hoy? Te quedan ${n} meta(s) por marcar.`,
  ultimo: (n) => `Último aviso: el día está por terminar y tienes ${n} meta(s) sin marcar.`,
};

/** Recordatorios: revisa la hora cada minuto y avisa una vez por fase y por día. */
function useRecordatorios(hoy) {
  const [ahora, setAhora] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setAhora(new Date()), 60_000);
    return () => clearInterval(id);
  }, []);

  const fase = hoy ? faseDelDia(hoy.recordatorios, ahora) : "dia";
  const pendientes = hoy?.pendientes ?? 0;

  useEffect(() => {
    if (!hoy || pendientes === 0 || !("Notification" in window) || Notification.permission !== "granted") return;
    const clave = `bluegrow_aviso_${hoy.fecha}_${fase}`;
    try {
      if (localStorage.getItem(clave)) return;
      localStorage.setItem(clave, "1");
    } catch {
      /* sin almacenamiento: puede repetirse el aviso */
    }
    new Notification("BlueGrow", { body: TEXTO_AVISO[fase](pendientes), icon: "/marca/favicon.png", tag: clave });
  }, [hoy, fase, pendientes]);

  return fase;
}

function Metas({ token, hoy, setHoy, irA }) {
  const [notas, setNotas] = useState({});
  const [cierre, setCierre] = useState("");
  const [error, setError] = useState("");

  async function marcar(meta, estado) {
    setError("");
    try {
      const r = await llamar(`/api/seguimiento/metas/${meta.id}`, token, {
        metodo: "POST",
        cuerpo: { estado, comentario: notas[meta.id] || null },
      });
      setHoy({ ...hoy, metas: r.metas, pendientes: r.metas.filter((m) => m.estado === "pendiente").length });
      if (r.mensaje) setCierre(r.mensaje);
    } catch (e) {
      setError(e.message);
    }
  }

  if (!hoy.tiene_plan) {
    return (
      <Mascota tono="alerta">
        <span>Para recibir metas diarias primero necesitas tu <b>plan de carrera</b>.</span>
        <div className="acciones"><button className="ambar" onClick={() => irA("plan")}>Armar mi plan</button></div>
      </Mascota>
    );
  }

  const logradas = hoy.metas.filter((m) => m.estado === "logrado").length;
  return (
    <Bloque titulo="Metas de hoy" detalle={`${logradas} de ${hoy.metas.length} logradas · ${fechaCorta(hoy.fecha)}`}>
      {hoy.metas.length === 0 && <p className="nota">Tu plan no tiene acciones vigentes hoy.</p>}
      {hoy.metas.map((m) => (
        <div key={m.id} className={`meta ${m.estado}`}>
          <p>
            <i aria-hidden="true">{m.estado === "logrado" ? "✓" : m.estado === "mas_tiempo" ? "⏱" : m.estado === "no_logrado" ? "✗" : ""}</i>
            {m.descripcion}
          </p>
          <div className="segmento" role="group" aria-label={`¿Lograste «${m.descripcion}»?`}>
            {ESTADOS.map((e) => (
              <button key={e.valor} type="button" aria-pressed={m.estado === e.valor} onClick={() => marcar(m, e.valor)}>
                {e.texto}
              </button>
            ))}
          </div>
          <input
            style={{ marginTop: 8 }}
            placeholder={m.comentario || "Nota opcional (se guarda al marcar)"}
            value={notas[m.id] || ""}
            onChange={(e) => setNotas({ ...notas, [m.id]: e.target.value })}
            maxLength={1000}
            aria-label="Nota sobre la meta"
          />
        </div>
      ))}
      {cierre && <p className="ok" role="status">{cierre}</p>}
      <p className="aviso" style={{ margin: 0 }}>«Necesito más tiempo» pasa la meta a mañana. Las metas logradas suman a tu avance del plan.</p>
      <Alerta mensaje={error} />
    </Bloque>
  );
}

function Chat({ token, irA }) {
  const [datos, setDatos] = useState(null);
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const finRef = useRef(null);

  useEffect(() => {
    llamar("/api/seguimiento", token).then(setDatos).catch((e) => setError(e.message));
  }, [token]);

  useEffect(() => {
    finRef.current?.scrollIntoView({ block: "nearest" });
  }, [datos]);

  async function enviar(evento) {
    evento.preventDefault();
    if (!texto.trim()) return;
    setEnviando(true);
    setError("");
    try {
      const nuevos = await llamar("/api/seguimiento/mensaje", token, { metodo: "POST", cuerpo: { texto } });
      setDatos((previo) => ({ ...previo, mensajes: [...previo.mensajes, ...nuevos] }));
      setTexto("");
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  if (!datos) return error ? <Alerta mensaje={error} /> : <Cargando texto="Cargando la conversación…" />;

  return (
    <Bloque titulo="Conversa con tu agente" detalle="sobre tu plan, tus metas o tu semana">
      {datos.aviso && (
        <p className="nota" role="status">
          {datos.aviso} {!datos.tiene_plan && <button className="enlace" onClick={() => irA("plan")}>Ir a Plan de carrera</button>}
        </p>
      )}
      <div className="msgs" aria-live="polite">
        {datos.mensajes.length === 0 && datos.tiene_plan && <p className="nota">Aún no hay mensajes.</p>}
        {datos.mensajes.map((m) => (
          <div key={m.id} className={`m ${m.rol}`}>
            {m.tipo === "diario" && <span className="etiqueta">Metas del día</span>}
            {/* El texto del agente se muestra como texto plano para no ejecutar HTML */}
            <p>{m.contenido}</p>
            <time>{fechaHora(m.creado_en)}</time>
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
            placeholder="Cuéntale tu avance o pregúntale algo de tu plan…"
            aria-label="Mensaje para el agente"
          />
          <button type="submit" disabled={enviando || !texto.trim()}>{enviando ? "Enviando…" : "Enviar"}</button>
        </form>
      )}
      <Alerta mensaje={error} />
    </Bloque>
  );
}

function CommitSemanal({ token }) {
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [historial, setHistorial] = useState([]);
  const [error, setError] = useState("");

  const cargar = useCallback(() => {
    llamar("/api/commit", token).then(setHistorial).catch((e) => setError(e.message));
  }, [token]);
  useEffect(cargar, [cargar]);

  async function enviar(evento) {
    evento.preventDefault();
    setEnviando(true);
    setError("");
    setResultado(null);
    try {
      setResultado(await llamar("/api/commit", token, { metodo: "POST", cuerpo: { texto } }));
      setTexto("");
      cargar();
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <Bloque titulo="Commit semanal" detalle="+20 XP">
      <p className="cmd" style={{ margin: "0 0 8px" }}>$ git commit -m "mi semana"</p>
      <form onSubmit={enviar}>
        <textarea
          rows={3}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={2000}
          placeholder="Ej.: Guié a un compañero nuevo durante el sprint y presenté el avance en el comité."
          aria-label="Tu semana"
        />
        <button type="submit" disabled={enviando || texto.trim().length < 3}>
          {enviando ? "El agente está ordenando tu semana…" : "Hacer commit"}
        </button>
      </form>
      <p className="aviso">No incluyas nombres de clientes ni datos confidenciales.</p>
      {resultado && (
        <div className="m bot" style={{ maxWidth: "100%" }} aria-live="polite">
          <span className="etiqueta">Commit registrado</span>
          <p>{resultado.respuesta}</p>
          {resultado.evidencias.length === 0 ? (
            <p className="aviso">No identifiqué logros para guardar. Prueba con más detalle.</p>
          ) : (
            <div className="chips">
              {resultado.evidencias.map((e) => <span key={e.id} className="chip xp">{e.competencia_nombre}: {e.resumen}</span>)}
            </div>
          )}
          <Valoracion token={token} interaccionId={resultado.interaccion_id} />
        </div>
      )}
      {historial.length > 0 && (
        <>
          <h4 style={{ margin: "14px 0 6px", fontSize: 15 }}>Tu historial</h4>
          <ul className="log">
            {historial.slice(0, 5).map((e) => (
              <li key={e.id}><time>{fechaCorta(e.fecha_dia)}</time><b>{e.competencia_nombre.toLowerCase()}:</b> {e.resumen}</li>
            ))}
          </ul>
        </>
      )}
      <Alerta mensaje={error} />
    </Bloque>
  );
}

function Iniciativa({ token, irA }) {
  const [texto, setTexto] = useState("");
  const [estado, setEstado] = useState("");
  const [error, setError] = useState("");

  async function enviar(evento) {
    evento.preventDefault();
    setError("");
    setEstado("");
    try {
      await llamar("/api/plan/iniciativa", token, { metodo: "POST", cuerpo: { texto } });
      setTexto("");
      setEstado("¡Sumada! Tu iniciativa ya es parte de tu plan y aparece en Mis logros.");
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <Bloque titulo="¿Propusiste algo que suma?" detalle="iniciativas fuera del plan" className="lav">
      <form onSubmit={enviar}>
        <textarea
          rows={2}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={500}
          placeholder="Ej.: Propuse automatizar el reporte semanal del equipo."
          aria-label="Tu iniciativa"
        />
        <button type="submit" className="ambar" disabled={texto.trim().length < 3}>Sumar a mi plan</button>
      </form>
      {estado && (
        <p className="ok" role="status" style={{ marginTop: 10 }}>
          {estado} <button className="enlace" onClick={() => irA("plan")}>Ver plan</button>
        </p>
      )}
      <Alerta mensaje={error} />
    </Bloque>
  );
}

function Recordatorios({ hoy }) {
  const soporta = typeof window !== "undefined" && "Notification" in window;
  const [permiso, setPermiso] = useState(soporta ? Notification.permission : "no-soportado");
  const r = hoy.recordatorios;
  return (
    <Bloque titulo="Recordatorios" detalle="hora local">
      <ul className="log">
        <li><b>{r.inicio}</b> tus metas del día</li>
        <li><b>{r.cierre}</b> ¿lo lograste?</li>
        <li><b>{r.ultimo}</b> último aviso antes de cerrar el día</li>
      </ul>
      {permiso === "default" && (
        <button className="suave" style={{ marginTop: 10 }} onClick={() => Notification.requestPermission().then(setPermiso)}>
          Activar avisos del navegador
        </button>
      )}
      {permiso === "granted" && <p className="aviso" style={{ margin: "10px 0 0" }}>Avisos activados.</p>}
      {permiso === "denied" && <p className="aviso" style={{ margin: "10px 0 0" }}>Los avisos están bloqueados en tu navegador.</p>}
      <p className="aviso" style={{ margin: "8px 0 0" }}>Los avisos llegan mientras BlueGrow esté abierto en tu navegador.</p>
    </Bloque>
  );
}

export default function Seguimiento({ token, perfil, irA }) {
  const [hoy, setHoy] = useState(null);
  const [error, setError] = useState("");
  const fase = useRecordatorios(hoy);

  useEffect(() => {
    llamar("/api/seguimiento/hoy", token).then(setHoy).catch((e) => setError(e.message));
  }, [token]);

  if (!hoy) return error ? <Alerta mensaje={error} /> : <Cargando texto="Preparando tus metas…" />;

  const nombre = perfil.nombre.split(" ")[0];
  const pendientes = hoy.pendientes;
  let aviso;
  if (!hoy.tiene_plan || hoy.metas.length === 0) aviso = null;
  else if (pendientes === 0)
    aviso = <Mascota tono="exito"><span>Día cerrado, <b>{nombre}</b>. ¡Gracias por contarme cómo te fue!</span></Mascota>;
  else if (fase === "ultimo")
    aviso = <Mascota tono="alerta"><span><b>Último aviso:</b> el día está por terminar y tienes {pendientes} meta(s) sin marcar. ¿Lo lograste o necesitas más tiempo?</span></Mascota>;
  else if (fase === "cierre")
    aviso = <Mascota tono="alerta"><span>¿Cómo te fue hoy, {nombre}? Marca cada meta: <b>lo logré</b>, <b>no lo logré</b> o <b>necesito más tiempo</b>.</span></Mascota>;
  else
    aviso = <Mascota><span>Hola, <b>{nombre}</b>. Hoy tienes {pendientes} meta(s) de tu plan. A las {hoy.recordatorios.cierre} te pregunto cómo te fue.</span></Mascota>;

  return (
    <section>
      <Encabezado
        cmd="$ git status"
        eyebrow="Commit y seguimiento"
        titulo="Tu día y tu semana"
        lead="Tu agente te recuerda qué lograr hoy, te pregunta cómo te fue y guarda tus logros de la semana."
      >
        <img src={MASCOTA} alt="" width="70" style={{ filter: "drop-shadow(0 8px 12px #1a155033)" }} />
      </Encabezado>

      <div className="principal">
        <div className="columna">
          {aviso}
          <Metas token={token} hoy={hoy} setHoy={setHoy} irA={irA} />
          <Chat token={token} irA={irA} />
        </div>
        <div className="columna">
          <CommitSemanal token={token} />
          {hoy.tiene_plan && <Iniciativa token={token} irA={irA} />}
          <Recordatorios hoy={hoy} />
        </div>
      </div>
    </section>
  );
}
