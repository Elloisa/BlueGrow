// Acceso a BlueGrow: iniciar sesión o crear cuenta con la matrícula autorizada por RR. HH.
import { useState } from "react";
import { llamar } from "../api.js";
import { Alerta, MASCOTA_ESCALERA } from "../components/ui.jsx";

// Celdas decorativas del semestre (como en la web de BlueGrow)
const SEMANAS = [0, 0, 1, 2, 1, 3, 1, 2, 1, 2, 3, 0, 1, 2, 1, 1, 2, 3, 2, 1, 2, 3, 1, 2, 3, 2];

export default function Acceso({ onIngreso }) {
  const [modo, setModo] = useState("ingresar"); // "ingresar" o "crear"
  const [matricula, setMatricula] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento) {
    evento.preventDefault();
    setMensaje("");
    setEnviando(true);
    try {
      const { token } =
        modo === "ingresar"
          ? await llamar("/api/auth/login", null, { metodo: "POST", cuerpo: { email, password } })
          : await llamar("/api/auth/crear-cuenta", null, {
              metodo: "POST",
              cuerpo: { matricula, email, password },
            });
      onIngreso(token);
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="acceso">
      <header className="hero">
        <div>
          <div className="lema" style={{ color: "#cfcff0" }}>Bluetab · Agente de crecimiento</div>
          <p className="cmd" style={{ marginTop: 34 }}>$ git commit -m "mi semana"</p>
          <h1>
            <span className="wordmark claro" style={{ fontSize: "inherit" }}>/bluegrow</span>
          </h1>
          <div className="sub">Tu carrera merece control de versiones.</div>
          <p>
            Arma tu plan de carrera con tu PDI y tu FODA, recibe metas diarias, registra tus logros y mira
            cómo subes, escalón por escalón, hacia tu próxima posición.
          </p>
        </div>
        <img src={MASCOTA_ESCALERA} alt="La mascota de BlueGrow subiendo una escalera azul, morada y naranja" />
        <div className="hgrid" aria-hidden="true">
          {SEMANAS.map((n, i) => <i key={i} className={`l${n}`} />)}
        </div>
      </header>

      <main className="panel">
        <div className="tarjeta">
          <div>
            <div className="eyebrow">Bienvenido</div>
            <h2 style={{ fontSize: 30 }}>{modo === "ingresar" ? "Ingresa a BlueGrow" : "Crea tu cuenta"}</h2>
          </div>
          <div className="selector" role="tablist">
            <button role="tab" aria-selected={modo === "ingresar"} onClick={() => setModo("ingresar")}>
              Ingresar
            </button>
            <button role="tab" aria-selected={modo === "crear"} onClick={() => setModo("crear")}>
              Crear cuenta
            </button>
          </div>

          <form onSubmit={enviar}>
            {modo === "crear" && (
              <label>
                Matrícula
                <input value={matricula} onChange={(e) => setMatricula(e.target.value)} required />
              </label>
            )}
            <label>
              Correo corporativo
              <input
                type="email"
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </label>
            <label>
              Contraseña {modo === "crear" && <small>mínimo 8 caracteres</small>}
              <input
                type="password"
                autoComplete={modo === "crear" ? "new-password" : "current-password"}
                minLength={modo === "crear" ? 8 : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </label>
            <button type="submit" disabled={enviando}>
              {enviando ? "Un momento…" : modo === "ingresar" ? "Ingresar" : "Crear cuenta"}
            </button>
          </form>

          {modo === "crear" && (
            <p className="aviso">
              Solo pueden crear cuenta los colaboradores registrados por RR. HH. La matrícula y el correo
              deben coincidir con los de RR. HH.
            </p>
          )}
          <Alerta mensaje={mensaje} />
        </div>
      </main>
    </div>
  );
}
