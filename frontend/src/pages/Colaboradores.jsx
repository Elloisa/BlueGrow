// Reporte de colaboradores (solo administradores): nivel de avance del plan, posición actual,
// posición futura, última calificación, evaluación del agente y resumen de logros con
// palabras clave.
import { useEffect, useState } from "react";
import { llamar } from "../api.js";
import { Alerta, Barra, Cargando, Encabezado, fechaCorta, textoCalificacion } from "../components/ui.jsx";

const VEREDICTOS = { avanzaste: ["Avanzó", "bien"], no_avanzaste: ["No avanzó", "mal"], sin_referencia: ["Sin referencia", ""] };

function Kpi({ etiqueta, valor, detalle }) {
  return (
    <div className="kpi">
      <span className="kpi-etiqueta">{etiqueta}</span>
      <strong className="kpi-valor">{valor}</strong>
      {detalle && <span className="kpi-detalle">{detalle}</span>}
    </div>
  );
}

function descargarCsv(filas) {
  const columnas = [
    ["Matrícula", (c) => c.matricula],
    ["Nombre", (c) => c.nombre],
    ["Cuenta", (c) => (c.tiene_cuenta ? "Sí" : "No")],
    ["Avance del plan %", (c) => c.avance_plan?.porcentaje ?? ""],
    ["Acciones logradas", (c) => (c.avance_plan ? `${c.avance_plan.logradas} de ${c.avance_plan.total}` : "")],
    ["Posición actual", (c) => c.posicion_actual],
    ["Posición futura", (c) => c.posicion_futura ?? ""],
    ["Última calificación", (c) => (c.ultima_calificacion ? textoCalificacion(c.ultima_calificacion) : "")],
    ["Evaluación del agente", (c) => (c.evaluacion_agente ? VEREDICTOS[c.evaluacion_agente.veredicto][0] : "")],
    ["Resumen de logros", (c) => c.logros.resumen],
    ["Palabras clave", (c) => c.logros.palabras_clave.join(", ")],
  ];
  const celda = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const csv = [columnas.map(([t]) => celda(t)).join(";"), ...filas.map((c) => columnas.map(([, f]) => celda(f(c))).join(";"))].join("\n");
  const url = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = `colaboradores_bluegrow_${new Date().toLocaleDateString("en-CA")}.csv`;
  enlace.click();
  URL.revokeObjectURL(url);
}

export default function Colaboradores({ token }) {
  const [datos, setDatos] = useState(null);
  const [filtro, setFiltro] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("/api/admin/colaboradores", token).then(setDatos).catch((e) => setError(e.message));
  }, [token]);

  if (!datos) return error ? <Alerta mensaje={error} /> : <Cargando texto="Cargando colaboradores…" />;

  const t = datos.totales;
  const texto = filtro.trim().toLowerCase();
  const filas = datos.colaboradores.filter(
    (c) =>
      !texto ||
      [c.nombre, c.matricula, c.posicion_actual, c.posicion_futura, ...c.logros.palabras_clave]
        .filter(Boolean)
        .some((v) => v.toLowerCase().includes(texto))
  );

  return (
    <section>
      <Encabezado
        cmd="$ git shortlog -sn"
        eyebrow="Administración · Colaboradores"
        titulo="Colaboradores de la plataforma"
        lead="Avance del plan, posición actual y futura, última calificación y resumen de logros de cada colaborador."
      />

      <div className="kpis">
        <Kpi etiqueta="Colaboradores" valor={t.colaboradores} detalle="autorizados por RR. HH." />
        <Kpi etiqueta="Con cuenta" valor={t.con_cuenta} detalle={`${t.colaboradores ? Math.round((t.con_cuenta / t.colaboradores) * 100) : 0}% de adopción`} />
        <Kpi etiqueta="Con plan activo" valor={t.con_plan} />
        <Kpi etiqueta="Avance medio del plan" valor={t.avance_medio_pct === null ? "—" : `${t.avance_medio_pct}%`} detalle="acciones logradas / total" />
      </div>

      <div className="filtros">
        <label style={{ flex: 1, maxWidth: 380 }}>
          Buscar
          <input value={filtro} onChange={(e) => setFiltro(e.target.value)} placeholder="Nombre, matrícula, posición o palabra clave" />
        </label>
        <button className="secundario" onClick={() => descargarCsv(filas)} disabled={filas.length === 0}>Descargar CSV</button>
      </div>

      <div className="blk tabla" style={{ padding: 0 }}>
        <table className="colab">
          <thead>
            <tr>
              <th>Colaborador</th><th>Nivel de avance</th><th>Posición actual</th><th>Posición futura</th>
              <th>Última calificación</th><th>Evaluación del agente</th><th>Resumen de logros</th>
            </tr>
          </thead>
          <tbody>
            {filas.length === 0 && <tr><td colSpan={7}>No hay colaboradores que coincidan.</td></tr>}
            {filas.map((c) => (
              <tr key={c.matricula}>
                <td>
                  <b>{c.nombre}</b>
                  <small>{c.matricula}{!c.tiene_cuenta && " · sin cuenta"}</small>
                </td>
                <td>
                  {c.avance_plan ? (
                    <div className="avance">
                      <b>{c.avance_plan.porcentaje}%</b>
                      <Barra porcentaje={c.avance_plan.porcentaje} marca fina etiqueta={`Avance de ${c.nombre}`} />
                      <small>{c.avance_plan.logradas} de {c.avance_plan.total} acciones</small>
                    </div>
                  ) : (
                    <span className="aviso">Sin plan</span>
                  )}
                </td>
                <td>{c.posicion_actual}</td>
                <td>{c.posicion_futura || <span className="aviso">Sin definir</span>}{c.ruta && <small>ruta {c.ruta}</small>}</td>
                <td>
                  {c.ultima_calificacion ? (
                    <>{textoCalificacion(c.ultima_calificacion)}<small>{fechaCorta(c.ultima_calificacion.fecha)}</small></>
                  ) : (
                    <span className="aviso">Sin registrar</span>
                  )}
                </td>
                <td>
                  {c.evaluacion_agente ? (
                    <>
                      <span className={`chip ${VEREDICTOS[c.evaluacion_agente.veredicto][1]}`}>{VEREDICTOS[c.evaluacion_agente.veredicto][0]}</span>
                      <small>{c.evaluacion_agente.promedio ?? "—"} / 5 · {fechaCorta(c.evaluacion_agente.fecha)}</small>
                    </>
                  ) : (
                    <span className="aviso">No solicitada</span>
                  )}
                </td>
                <td className="logros">
                  {c.logros.resumen}
                  {c.logros.palabras_clave.length > 0 && (
                    <div className="chips">{c.logros.palabras_clave.map((p) => <span key={p} className="chip cielo">{p}</span>)}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="aviso" style={{ marginTop: 10 }}>
        Las palabras clave salen de los logros que cada colaborador registró. La evaluación del agente es referencial y solo existe si el
        colaborador la pidió.
      </p>
      <Alerta mensaje={error} />
    </section>
  );
}
