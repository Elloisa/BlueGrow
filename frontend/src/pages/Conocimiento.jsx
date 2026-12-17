// Base de conocimiento (solo administradores): origen configurado, documentos indexados,
// historial de sincronizaciones y botón para sincronizar con SharePoint o la carpeta local.
import { useCallback, useEffect, useState } from "react";
import { llamar } from "../api.js";
import { Alerta, Bloque, Cargando, Encabezado, Mascota, fechaHora } from "../components/ui.jsx";

const ESTADOS = { ok: "Correcta", con_errores: "Con errores", fallida: "Fallida", en_curso: "En curso" };

export default function Conocimiento({ token }) {
  const [datos, setDatos] = useState(null);
  const [sincronizando, setSincronizando] = useState(false);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");

  const cargar = useCallback(() => {
    llamar("/api/admin/conocimiento", token)
      .then(setDatos)
      .catch((e) => setError(e.message));
  }, [token]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function sincronizar() {
    setSincronizando(true);
    setMensaje("");
    setError("");
    try {
      const r = await llamar("/api/admin/conocimiento/sincronizar", token, { metodo: "POST" });
      setMensaje(
        `Sincronización ${ESTADOS[r.estado]?.toLowerCase() || r.estado}: ${r.nuevos} nuevos, ` +
          `${r.actualizados} actualizados, ${r.sin_cambios} sin cambios, ${r.eliminados} eliminados, ` +
          `${r.con_error} con error · ${r.fragmentos} fragmentos generados.`
      );
      cargar();
    } catch (e) {
      setError(e.message);
    } finally {
      setSincronizando(false);
    }
  }

  if (!datos) return error ? <Alerta mensaje={error} /> : <Cargando />;
  const cfg = datos.configuracion;

  return (
    <section className="columna">
      <Encabezado
        cmd="$ git fetch origin conocimiento"
        eyebrow="Administración"
        titulo="Base de conocimiento"
        lead="Documentos que el agente BlueGrow consulta para planes, evaluaciones y feedback."
      >
        <button onClick={sincronizar} disabled={sincronizando}>
          {sincronizando ? "Sincronizando…" : "Sincronizar ahora"}
        </button>
      </Encabezado>

      <Bloque titulo="Origen" className="lav">
        <p>
          <strong>{cfg.fuente === "sharepoint" ? "SharePoint" : "Carpeta local"}</strong>
          <br />
          <code>{cfg.origen}</code>
        </p>
        <p className="aviso">
          Fragmentos de {cfg.fragmento_tamano} caracteres con {cfg.fragmento_solape} de solape ·
          Embeddings: {cfg.embeddings_modelo ? `${cfg.embeddings_proveedor} (${cfg.embeddings_modelo})` : "desactivados (solo búsqueda de texto)"}
        </p>
        {sincronizando && <p className="aviso">La primera vez puede tardar: descarga el modelo de embeddings.</p>}
      </Bloque>
      {mensaje && <Mascota tono="exito">{mensaje}</Mascota>}
      <Alerta mensaje={error} />

      <Bloque titulo="Documentos" detalle={`${datos.documentos.length} indexados`}>
      <div className="tabla"><table>
        <thead>
          <tr><th>Documento</th><th>Tipo</th><th>Fragmentos</th><th>Estado</th><th>Sincronizado</th></tr>
        </thead>
        <tbody>
          {datos.documentos.length === 0 && (
            <tr><td colSpan={5}>Aún no hay documentos. Pulsa «Sincronizar ahora».</td></tr>
          )}
          {datos.documentos.map((d) => (
            <tr key={d.id}>
              <td>
                {d.url ? <a href={d.url} target="_blank" rel="noreferrer">{d.nombre}</a> : d.nombre}
                <div className="aviso">{d.ruta}</div>
              </td>
              <td>{d.tipo}</td>
              <td className="num">{d.num_fragmentos}</td>
              <td>{d.error ? <span className="estado-error">Error: {d.error}</span> : d.activo ? "Activo" : "Eliminado de la fuente"}</td>
              <td>{fechaHora(d.sincronizado_en)}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      </Bloque>

      <Bloque titulo="Últimas sincronizaciones">
      <div className="tabla"><table>
        <thead>
          <tr><th>Inicio</th><th>Estado</th><th>Nuevos</th><th>Actualizados</th><th>Sin cambios</th><th>Eliminados</th><th>Con error</th><th>Fragmentos</th></tr>
        </thead>
        <tbody>
          {datos.sincronizaciones.map((s) => (
            <tr key={s.id} title={s.detalle || ""}>
              <td>{fechaHora(s.inicio)}</td>
              <td>{ESTADOS[s.estado] || s.estado}</td>
              <td className="num">{s.nuevos}</td>
              <td className="num">{s.actualizados}</td>
              <td className="num">{s.sin_cambios}</td>
              <td className="num">{s.eliminados}</td>
              <td className="num">{s.con_error}</td>
              <td className="num">{s.fragmentos}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      </Bloque>
    </section>
  );
}
