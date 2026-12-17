// Reporte de seguimiento del agente (solo administradores):
// KPIs del agente, KPIs de uso de la herramienta y costo por sesión de cada usuario.
import { useCallback, useEffect, useState } from "react";
import { descargar, llamar } from "../api.js";
import { Alerta, Bloque, Cargando, Encabezado, Mascota } from "../components/ui.jsx";

const fmtNum = (v, dec = 0) =>
  v === null || v === undefined ? "—" : Number(v).toLocaleString("es-PE", { maximumFractionDigits: dec, minimumFractionDigits: dec });
const fmtPct = (v) => (v === null || v === undefined ? "—" : `${fmtNum(v, 1)} %`);
const fmtUsd = (v, dec = 4) => (v === null || v === undefined ? "—" : `US$ ${fmtNum(v, dec)}`);
const fmtMs = (v) => (v === null || v === undefined ? "—" : v >= 1000 ? `${fmtNum(v / 1000, 1)} s` : `${fmtNum(v)} ms`);

const NOMBRES_AGENTE = {
  agente_plan: "Planes de carrera",
  agente_feedback: "Sugerencias de feedback",
  agente_seguimiento: "Bot de seguimiento",
  agente_evaluacion: "Evaluación de logros",
  agente_commit: "Commit semanal",
  agente_release: "Release",
};

function hoyMenos(dias) {
  const d = new Date();
  d.setDate(d.getDate() - dias);
  return d.toLocaleDateString("en-CA"); // AAAA-MM-DD en hora local
}

function Kpi({ etiqueta, valor, detalle }) {
  return (
    <div className="kpi">
      <span className="kpi-etiqueta">{etiqueta}</span>
      <strong className="kpi-valor">{valor}</strong>
      {detalle && <span className="kpi-detalle">{detalle}</span>}
    </div>
  );
}

// Columnas por día (una sola serie: no necesita leyenda; el título la nombra).
function UsuariosPorDia({ desde, hasta, filas }) {
  const [activo, setActivo] = useState(null);
  const [verTabla, setVerTabla] = useState(false);

  // Completa los días sin actividad con 0 para no deformar la línea de tiempo
  const porDia = Object.fromEntries(filas.map((f) => [f.dia, f]));
  const dias = [];
  for (let d = new Date(`${desde}T00:00`); d <= new Date(`${hasta}T00:00`); d.setDate(d.getDate() + 1)) {
    const clave = d.toLocaleDateString("en-CA");
    dias.push({ dia: clave, usuarios: porDia[clave]?.usuarios_activos ?? 0, sesiones: porDia[clave]?.sesiones ?? 0 });
  }
  const maximo = Math.max(1, ...dias.map((d) => d.usuarios));
  const etiquetaDia = (iso) => new Date(`${iso}T00:00`).toLocaleDateString("es-PE", { day: "2-digit", month: "short" });

  return (
    <figure className="grafico">
      <figcaption>
        <strong>Usuarios activos por día</strong>
        <button type="button" className="mini secundario" onClick={() => setVerTabla(!verTabla)}>
          {verTabla ? "Ver gráfico" : "Ver tabla"}
        </button>
      </figcaption>
      {verTabla ? (
        <table>
          <thead><tr><th>Día</th><th>Usuarios activos</th><th>Sesiones</th></tr></thead>
          <tbody>
            {dias.map((d) => (
              <tr key={d.dia}><td>{etiquetaDia(d.dia)}</td><td>{d.usuarios}</td><td>{d.sesiones}</td></tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="columnas" role="img" aria-label="Usuarios activos por día" onMouseLeave={() => setActivo(null)}>
          <span className="eje-max">{maximo}</span>
          {dias.map((d, i) => (
            <div
              key={d.dia}
              className="columna-zona"
              onMouseEnter={() => setActivo(i)}
              onFocus={() => setActivo(i)}
              tabIndex={0}
              aria-label={`${etiquetaDia(d.dia)}: ${d.usuarios} usuarios, ${d.sesiones} sesiones`}
            >
              <div className="columna-barra" style={{ height: `${(d.usuarios / maximo) * 100}%` }} />
              {activo === i && (
                <div className={`tooltip ${i > dias.length / 2 ? "izquierda" : ""}`}>
                  <strong>{etiquetaDia(d.dia)}</strong>
                  <span>{d.usuarios} usuarios activos</span>
                  <span>{d.sesiones} sesiones</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
      {!verTabla && (
        <div className="eje-x">
          <span>{etiquetaDia(desde)}</span>
          <span>{etiquetaDia(hasta)}</span>
        </div>
      )}
    </figure>
  );
}

export default function Reporte({ token }) {
  const [desde, setDesde] = useState(hoyMenos(29));
  const [hasta, setHasta] = useState(hoyMenos(0));
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");

  const cargar = useCallback(() => {
    setError("");
    llamar(`/api/admin/reporte?desde=${desde}&hasta=${hasta}`, token)
      .then(setDatos)
      .catch((e) => setError(e.message));
  }, [token, desde, hasta]);

  useEffect(() => {
    cargar();
    // Solo al abrir la pantalla; luego se actualiza con el botón
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function exportar() {
    try {
      await descargar(
        `/api/admin/reporte/costos-por-sesion.csv?desde=${desde}&hasta=${hasta}`,
        token,
        `costos_por_sesion_${desde}_${hasta}.csv`
      );
    } catch (e) {
      setError(e.message);
    }
  }

  const { agente: a, uso: u, costos: c, base_conocimiento: bc } = datos || {};

  return (
    <section className="columna">
      <Encabezado
        cmd="$ git log --stat --since=30.days"
        eyebrow="Administración"
        titulo="Reporte del agente"
        lead="Calidad, uso y costo del agente BlueGrow en el periodo elegido."
      />

      <div className="filtros">
        <label>
          Desde
          <input type="date" value={desde} max={hasta} onChange={(e) => setDesde(e.target.value)} />
        </label>
        <label>
          Hasta
          <input type="date" value={hasta} min={desde} onChange={(e) => setHasta(e.target.value)} />
        </label>
        <button onClick={cargar}>Actualizar</button>
        <button className="secundario" onClick={exportar} disabled={!datos}>
          Descargar costos por sesión (CSV)
        </button>
      </div>
      <Alerta mensaje={error} />
      {!datos && !error && <Cargando texto="Cargando reporte…" />}

      {datos && (
        <>
          {a.respuestas_modo_demo_pct > 0 && (
            <Mascota tono="alerta">
              El {fmtPct(a.respuestas_modo_demo_pct)} de las respuestas del periodo son del modo demo: los
              tokens son estimados y los costos se calculan con la tarifa provisional.
            </Mascota>
          )}

          <Bloque titulo="KPIs del agente">
          <div className="kpis">
            <Kpi etiqueta="Interacciones" valor={fmtNum(a.interacciones)} detalle={`${fmtNum(a.tokens_totales)} tokens`} />
            <Kpi etiqueta="Tasa de éxito" valor={fmtPct(a.tasa_exito_pct)} detalle={`${fmtPct(a.tasa_error_pct)} errores · ${a.respuestas_invalidas} inválidas`} />
            <Kpi etiqueta="Latencia media" valor={fmtMs(a.latencia_media_ms)} detalle={`p95: ${fmtMs(a.latencia_p95_ms)}`} />
            <Kpi etiqueta="Valoración positiva" valor={fmtPct(a.valoracion_positiva_pct)} detalle={`${a.valoraciones} valoraciones (${fmtPct(a.tasa_valoracion_pct)} del total)`} />
            <Kpi etiqueta="Planes con contexto RAG" valor={fmtPct(a.planes_con_contexto_rag_pct)} detalle="usaron la base de conocimiento" />
          </div>

          <div className="tabla"><table>
            <thead>
              <tr>
                <th>Agente</th><th>Interacciones</th><th>Éxito</th><th>Latencia media</th>
                <th>Latencia p95</th><th>Tokens medios</th><th>Valoración positiva</th><th>Costo</th>
              </tr>
            </thead>
            <tbody>
              {a.por_agente.length === 0 && <tr><td colSpan={8}>Sin interacciones en el periodo</td></tr>}
              {a.por_agente.map((x) => (
                <tr key={x.agente}>
                  <td>{NOMBRES_AGENTE[x.agente] || x.agente}</td>
                  <td className="num">{fmtNum(x.interacciones)}</td>
                  <td className="num">{fmtPct(x.tasa_exito_pct)}</td>
                  <td className="num">{fmtMs(x.latencia_media_ms)}</td>
                  <td className="num">{fmtMs(x.latencia_p95_ms)}</td>
                  <td className="num">{fmtNum(x.tokens_medios)}</td>
                  <td className="num">{fmtPct(x.valoracion_positiva_pct)}</td>
                  <td className="num">{fmtUsd(x.costo_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>

          {a.errores_recientes.length > 0 && (
            <details>
              <summary>Errores recientes ({a.errores_recientes.length})</summary>
              <div className="tabla"><table>
                <thead><tr><th>Fecha</th><th>Agente</th><th>Estado</th><th>Detalle</th></tr></thead>
                <tbody>
                  {a.errores_recientes.map((e) => (
                    <tr key={e.id}>
                      <td>{new Date(e.creado_en).toLocaleString("es-PE")}</td>
                      <td>{NOMBRES_AGENTE[e.agente] || e.agente}</td>
                      <td>{e.estado}</td>
                      <td>{e.detalle}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            </details>
          )}

          </Bloque>

          <Bloque titulo="Uso de la herramienta">
          <div className="kpis">
            <Kpi etiqueta="Adopción" valor={fmtPct(u.adopcion_pct)} detalle={`${u.usuarios_registrados} de ${u.colaboradores_autorizados} colaboradores`} />
            <Kpi etiqueta="Usuarios activos" valor={fmtNum(u.usuarios_activos)} detalle={`${u.usuarios_con_plan_activo} con plan activo`} />
            <Kpi etiqueta="Sesiones" valor={fmtNum(u.sesiones)} detalle={`${fmtNum(u.sesiones_por_usuario_activo, 1)} por usuario activo`} />
            <Kpi etiqueta="Duración media" valor={u.duracion_media_sesion_min === null ? "—" : `${fmtNum(u.duracion_media_sesion_min, 1)} min`} detalle="por sesión" />
            <Kpi etiqueta="Planes generados" valor={fmtNum(u.planes_generados)} detalle={`${fmtNum(u.feedbacks_registrados)} feedbacks`} />
            <Kpi etiqueta="Mensajes al bot" valor={fmtNum(u.mensajes_al_bot)} detalle={`${fmtNum(u.aperturas_seguimiento)} aperturas de seguimiento`} />
          </div>

          <UsuariosPorDia desde={datos.periodo.desde} hasta={datos.periodo.hasta} filas={u.actividad_diaria} />

          <details>
            <summary>Eventos de uso ({u.eventos.length} tipos)</summary>
            <div className="tabla"><table>
              <thead><tr><th>Evento</th><th>Total</th><th>Usuarios</th></tr></thead>
              <tbody>
                {u.eventos.map((e) => (
                  <tr key={e.evento}><td>{e.evento}</td><td className="num">{e.total}</td><td className="num">{e.usuarios}</td></tr>
                ))}
              </tbody>
            </table></div>
          </details>

          </Bloque>

          <Bloque titulo="Costos">
          <div className="kpis">
            <Kpi etiqueta="Costo total" valor={fmtUsd(c.costo_total_usd)} detalle={`tarifa: US$ ${c.tarifa_usd_1m_tokens.entrada} / ${c.tarifa_usd_1m_tokens.salida} por 1M tokens (entrada / salida)`} />
            <Kpi etiqueta="Costo medio por sesión" valor={fmtUsd(c.costo_medio_por_sesion_usd)} />
            <Kpi etiqueta="Costo medio por usuario" valor={fmtUsd(c.costo_medio_por_usuario_usd)} />
            <Kpi etiqueta="Costo por interacción" valor={fmtUsd(c.costo_medio_por_interaccion_usd)} detalle={`${fmtPct(c.tokens_estimados_pct)} con tokens estimados`} />
          </div>

          <h4>Costo por usuario</h4>
          <div className="tabla"><table>
            <thead>
              <tr><th>Matrícula</th><th>Nombre</th><th>Nivel</th><th>Sesiones</th><th>Interacciones</th><th>Tokens</th><th>Costo total</th><th>Costo por sesión</th></tr>
            </thead>
            <tbody>
              {c.por_usuario.length === 0 && <tr><td colSpan={8}>Sin sesiones en el periodo</td></tr>}
              {c.por_usuario.map((x) => (
                <tr key={x.matricula}>
                  <td>{x.matricula}</td><td>{x.nombre}</td><td>{x.nivel}</td>
                  <td className="num">{x.sesiones}</td><td className="num">{x.interacciones}</td>
                  <td className="num">{fmtNum(x.tokens)}</td>
                  <td className="num">{fmtUsd(x.costo_total_usd)}</td>
                  <td className="num">{fmtUsd(x.costo_por_sesion_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>

          <h4>Costo por sesión (últimas {c.sesiones.length})</h4>
          <div className="tabla"><table>
            <thead>
              <tr><th>Inicio</th><th>Usuario</th><th>Duración</th><th>Interacciones</th><th>Tokens</th><th>Costo</th></tr>
            </thead>
            <tbody>
              {c.sesiones.map((x) => (
                <tr key={x.sesion_id}>
                  <td>{new Date(x.inicio).toLocaleString("es-PE")}</td>
                  <td>{x.nombre} ({x.matricula})</td>
                  <td className="num">{fmtNum(x.duracion_min, 1)} min</td>
                  <td className="num">{x.interacciones}</td>
                  <td className="num">{fmtNum(x.tokens_entrada + x.tokens_salida)}</td>
                  <td className="num">{fmtUsd(x.costo_usd, 6)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>

          </Bloque>

          <Bloque titulo="Base de conocimiento">
          <div className="kpis">
            <Kpi etiqueta="Documentos activos" valor={fmtNum(bc.documentos_activos)} detalle={`${bc.documentos_con_error} con error`} />
            <Kpi etiqueta="Fragmentos indexados" valor={fmtNum(bc.fragmentos)} />
            <Kpi etiqueta="Última sincronización" valor={bc.ultima_sincronizacion ? new Date(bc.ultima_sincronizacion).toLocaleString("es-PE") : "Nunca"} />
          </div>
          </Bloque>
        </>
      )}
    </section>
  );
}
