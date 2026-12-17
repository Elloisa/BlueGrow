// Raíz de la aplicación: acceso, aceptación de T&C y navegación entre pantallas.
import { useCallback, useEffect, useState } from "react";
import { llamar } from "./api.js";
import Acceso from "./pages/Acceso.jsx";
import Terminos from "./pages/Terminos.jsx";
import Seguimiento from "./pages/Seguimiento.jsx";
import Plan from "./pages/Plan.jsx";
import Feedback from "./pages/Feedback.jsx";
import Avance from "./pages/Avance.jsx";
import Reporte from "./pages/Reporte.jsx";
import Conocimiento from "./pages/Conocimiento.jsx";
import MiRepo from "./pages/MiRepo.jsx";
import Commit from "./pages/Commit.jsx";
import Release from "./pages/Release.jsx";

const PANTALLAS = {
  repo: { titulo: "Mi repo", componente: MiRepo },
  commit: { titulo: "Commit semanal", componente: Commit },
  plan: { titulo: "Plan de carrera", componente: Plan },
  release: { titulo: "Release", componente: Release },
  seguimiento: { titulo: "Seguimiento", componente: Seguimiento },
  feedback: { titulo: "Feedback", componente: Feedback },
  avance: { titulo: "Mi avance", componente: Avance },
};

// Solo visibles para el rol admin (el backend también lo exige)
const PANTALLAS_ADMIN = {
  reporte: { titulo: "Reporte del agente", componente: Reporte },
  conocimiento: { titulo: "Base de conocimiento", componente: Conocimiento },
};

const CLAVE_TOKEN = "bluegrow_token";

function leerToken() {
  try {
    return sessionStorage.getItem(CLAVE_TOKEN);
  } catch {
    return null;
  }
}

export default function App() {
  // El token se guarda en sessionStorage: sobrevive a recargar la página, no a cerrar la pestaña
  const [token, setToken] = useState(leerToken);
  const [perfil, setPerfil] = useState(null);
  const [pantalla, setPantalla] = useState("repo");
  const [error, setError] = useState("");

  const limpiarSesion = useCallback(() => {
    try {
      sessionStorage.removeItem(CLAVE_TOKEN);
    } catch {
      /* sin almacenamiento disponible */
    }
    setToken(null);
    setPerfil(null);
    setPantalla("repo");
  }, []);

  async function salir() {
    // Cierra la sesión en el servidor (registra su fin) y luego limpia el navegador
    await llamar("/api/auth/logout", token, { metodo: "POST" }).catch(() => {});
    limpiarSesion();
  }

  function ingresar(nuevoToken) {
    try {
      sessionStorage.setItem(CLAVE_TOKEN, nuevoToken);
    } catch {
      /* sin almacenamiento: la sesión vive solo en memoria */
    }
    setToken(nuevoToken);
  }

  const cargarPerfil = useCallback(() => {
    setError("");
    llamar("/api/auth/perfil", token)
      .then(setPerfil)
      .catch((e) => setError(e.message));
  }, [token]);

  useEffect(() => {
    if (token) cargarPerfil();
  }, [token, cargarPerfil]);

  useEffect(() => {
    window.addEventListener("sesion-vencida", limpiarSesion);
    return () => window.removeEventListener("sesion-vencida", limpiarSesion);
  }, [limpiarSesion]);

  if (!token) return <Acceso onIngreso={ingresar} />;

  if (!perfil) {
    return (
      <main className="centro">
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button onClick={cargarPerfil}>Reintentar</button>
            <button className="secundario" onClick={limpiarSesion}>Salir</button>
          </>
        ) : (
          <p>Cargando…</p>
        )}
      </main>
    );
  }

  if (!perfil.tc_vigentes) {
    return <Terminos token={token} perfil={perfil} onAceptado={cargarPerfil} onSalir={salir} />;
  }

  const disponibles = perfil.rol === "admin" ? { ...PANTALLAS, ...PANTALLAS_ADMIN } : PANTALLAS;
  const Componente = (disponibles[pantalla] || PANTALLAS.repo).componente;
  const esAdmin = pantalla in PANTALLAS_ADMIN;

  return (
    <div className="app">
      <header>
        <strong className="marca">Commit<span>.</span></strong>
        <nav>
          {Object.entries(disponibles).map(([clave, { titulo }]) => (
            <button
              key={clave}
              onClick={() => setPantalla(clave)}
              aria-current={pantalla === clave ? "page" : undefined}
            >
              {titulo}
            </button>
          ))}
        </nav>
        <span className="usuario">
          {perfil.nombre} · {perfil.nivel}
        </span>
        <button onClick={salir}>Salir</button>
      </header>
      <main className={esAdmin ? "ancho" : undefined}>
        <Componente token={token} perfil={perfil} irA={setPantalla} />
        {!esAdmin && (
          <p className="aviso">
            Los estimados de calificación son no oficiales. La calificación oficial la define la
            evaluación de desempeño.
          </p>
        )}
      </main>
    </div>
  );
}
