// Release del semestre: borrador de autoevaluación, tarjeta de cierre y brief para el líder.
import { useState } from "react";
import { llamar } from "../api.js";
import Valoracion from "../components/Valoracion.jsx";

export default function Release({ token, perfil }) {
  const [datos, setDatos] = useState(null);
  const [generando, setGenerando] = useState(false);
  const [error, setError] = useState("");
  const [copiado, setCopiado] = useState("");
  const [conCiudad, setConCiudad] = useState(true);

  const nombre = perfil.nombre.split(" ")[0];
  // Imagen pre-renderizada (opcional). Si no existe para esta persona, se oculta.
  const ciudad = `/ciudad/${nombre.toLowerCase().normalize("NFD").replace(/[^a-z]/g, "")}.webp`;

  async function generar() {
    setGenerando(true);
    setError("");
    try {
      setDatos(await llamar("/api/release", token, { metodo: "POST" }));
    } catch (e) {
      setError(e.message);
    } finally {
      setGenerando(false);
    }
  }

  async function copiar(texto, cual) {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiado(cual);
    } catch {
      setCopiado("error");
    }
  }

  if (!datos) {
    return (
      <section>
        <p className="cmd">$ git tag release-semestre</p>
        <h2>Release del semestre</h2>
        <p>El agente arma el borrador de tu autoevaluación solo con lo que registraste en tus commits. Tú lo revisas y decides qué compartir.</p>
        <button onClick={generar} disabled={generando}>
          {generando ? "Armando tu borrador…" : "Generar mi release"}
        </button>
        {error && <p role="alert">{error}</p>}
      </section>
    );
  }

  const t = datos.tarjeta;
  const borrador = datos.autoevaluacion
    .map((b) => `${b.competencia_nombre}\n${b.texto}`)
    .concat(datos.oportunidad ? [`Oportunidad de mejora\n${datos.oportunidad}`] : [])
    .join("\n\n");
  const resumenTarjeta = `Mi semestre en Commit: ${t.commits} commits, ${t.competencias_completas} competencias completas y ${t.racha_max} semanas de racha máxima.`;

  return (
    <section>
      <p className="cmd">$ git tag release-semestre</p>
      <h2>Release del semestre</h2>

      <div className="release">
        <div className="tarjeta-bloque">
          <h3>Borrador de tu autoevaluación</h3>
          <p className="aviso">Generado con IA sobre ICA a partir de tus {t.evidencias} evidencias. Revísalo y edítalo antes de usarlo.</p>
          {datos.autoevaluacion.map((b) => (
            <div key={b.competencia}>
              <h4>{b.competencia_nombre} <small className="aviso">{b.evidencias} evidencia(s)</small></h4>
              <p>{b.texto}</p>
            </div>
          ))}
          {datos.oportunidad && (<><h4>Oportunidad de mejora</h4><p>{datos.oportunidad}</p></>)}
          <button onClick={() => copiar(borrador, "borrador")}>
            {copiado === "borrador" ? "Copiado" : "Copiar borrador"}
          </button>
          <Valoracion token={token} interaccionId={datos.interaccion_id} />
        </div>

        <div>
          <div className="cierre">
            <span className="cmd">tu semestre</span>
            {conCiudad && (
              <img src={ciudad} alt={`Ciudad del semestre de ${nombre}: un edificio por cada semana con commit`} onError={() => setConCiudad(false)} />
            )}
            <h3>{nombre} hizo commit {t.commits} semanas de 26</h3>
            <div className="tres">
              <div><b>{t.commits}</b>commits</div>
              <div><b>{t.competencias_completas}</b>competencias completas</div>
              <div><b>{t.racha_max}</b>semanas de racha máxima</div>
            </div>
            {datos.frase_tarjeta && <p>«{datos.frase_tarjeta}» <small>Frase redactada por el agente.</small></p>}
            <button onClick={() => copiar(resumenTarjeta, "tarjeta")}>
              {copiado === "tarjeta" ? "Copiado" : "Compartir mi tarjeta"}
            </button>
          </div>

          <div className="tarjeta-bloque">
            <h3>Para tu one to one</h3>
            <p><strong>Brecha en foco:</strong> {datos.brief.brecha || "por definir"}</p>
            <p><strong>Pedido:</strong> {datos.brief.pedido || "por definir"}</p>
            <p className="aviso">Nada se envía solo. Tú decides qué llevar a tu líder; la evaluación la define una persona.</p>
          </div>
        </div>
      </div>

      <p><button className="secundario" onClick={generar} disabled={generando}>{generando ? "Generando…" : "Volver a generar"}</button></p>
      {copiado === "error" && <p role="alert">No se pudo copiar. Selecciona el texto a mano.</p>}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
