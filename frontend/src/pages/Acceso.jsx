// Pantalla de acceso: iniciar sesión o crear cuenta con la matrícula autorizada por RR. HH.
import { useState } from "react";
import { llamar } from "../api.js";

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
    <main className="centro">
      <div className="tarjeta">
        <h1>BlueGrow · Planes de carrera</h1>
        <div className="pestanas" role="tablist">
          <button
            role="tab"
            aria-selected={modo === "ingresar"}
            onClick={() => setModo("ingresar")}
          >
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
            Contraseña {modo === "crear" && <small>(mínimo 8 caracteres)</small>}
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
            {modo === "ingresar" ? "Ingresar" : "Crear cuenta"}
          </button>
        </form>

        {modo === "crear" && (
          <p className="aviso">
            Solo pueden crear cuenta los colaboradores registrados por RR. HH. La matrícula y el
            correo deben coincidir con los de RR. HH.
          </p>
        )}
        {mensaje && <p role="alert">{mensaje}</p>}
      </div>
    </main>
  );
}
