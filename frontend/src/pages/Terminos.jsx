// Términos y condiciones de BlueGrow: obligatorios antes de usar el resto de la aplicación.
import { useState } from "react";
import { llamar } from "../api.js";
import { Alerta, Mascota } from "../components/ui.jsx";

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
    <main className="centro" style={{ textAlign: "left" }}>
      <div className="tarjeta" style={{ width: "min(560px, 100%)" }}>
        <Mascota>
          <span>
            Hola, <b>{perfil.nombre.split(" ")[0]}</b>. Antes de empezar, revisa cómo usamos tu información.
          </span>
        </Mascota>
        <div>
          <div className="eyebrow">Versión {perfil.version_tc}</div>
          <h2 style={{ fontSize: 28 }}>Términos y condiciones de BlueGrow</h2>
        </div>
        {/* TODO: texto legal definitivo, validado por el área legal */}
        <p>
          Autorizo el uso de la información que registro en BlueGrow (PDI, FODA, plan de carrera, metas
          diarias, logros, feedback y conversaciones con el agente) por parte de Recursos Humanos para la
          gestión de mi desarrollo profesional, conforme a la Ley 29733. Las evaluaciones que genera el agente
          son referenciales y no reemplazan la evaluación de desempeño.
        </p>
        <label className="casilla">
          <input type="checkbox" checked={aceptado} onChange={(e) => setAceptado(e.target.checked)} />
          Acepto los términos y condiciones
        </label>
        <div className="fila">
          <button onClick={aceptarTC} disabled={!aceptado}>Confirmar aceptación</button>
          <button className="secundario" onClick={onSalir}>Salir</button>
        </div>
        <Alerta mensaje={mensaje} />
      </div>
    </main>
  );
}
