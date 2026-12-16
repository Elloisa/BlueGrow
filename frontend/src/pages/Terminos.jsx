// Pantalla de términos y condiciones: obligatoria antes de usar el resto de la aplicación.
import { useState } from "react";
import { llamar } from "../api.js";

export default function Terminos({ token, perfil, onAceptado, onSalir }) {
  const [aceptado, setAceptado] = useState(false);
  const [mensaje, setMensaje] = useState("");

  async function aceptarTC() {
    try {
      await llamar("/api/registro/aceptar-tc", token, { metodo: "POST", cuerpo: { aceptado } });
      onAceptado();
    } catch (error) {
      setMensaje(error.message);
    }
  }

  return (
    <main className="centro">
      <div className="tarjeta tc">
        <h1>Hola, {perfil.nombre}</h1>
        <h2>Términos y condiciones (versión {perfil.version_tc})</h2>
        {/* TODO: texto legal definitivo, validado por el área legal */}
        <p>
          Autorizo el uso de la información que registro en esta aplicación (feedback, plan de
          carrera, conversaciones con el bot de seguimiento y avance) por parte de Recursos
          Humanos para la gestión de mi desarrollo profesional, conforme a la Ley 29733.
        </p>
        <label className="casilla">
          <input type="checkbox" checked={aceptado} onChange={(e) => setAceptado(e.target.checked)} />
          Acepto los términos y condiciones
        </label>
        <button onClick={aceptarTC} disabled={!aceptado}>
          Confirmar aceptación
        </button>
        <button className="secundario" onClick={onSalir}>
          Salir
        </button>
        {mensaje && <p role="alert">{mensaje}</p>}
      </div>
    </main>
  );
}
