// Raíz de BlueGrow: acceso, aceptación de T&C y navegación entre pestañas según el rol.
import { useCallback, useEffect, useState } from "react";
import { llamar } from "./api.js";
import { MASCOTA } from "./components/ui.jsx";
import Acceso from "./pages/Acceso.jsx";
import Terminos from "./pages/Terminos.jsx";
import MiRepo from "./pages/MiRepo.jsx";
import Plan from "./pages/Plan.jsx";
import Seguimiento from "./pages/Seguimiento.jsx";
import Logros from "./pages/Logros.jsx";
import Feedback from "./pages/Feedback.jsx";
import Colaboradores from "./pages/Colaboradores.jsx";
import Reporte from "./pages/Reporte.jsx";
import Conocimiento from "./pages/Conocimiento.jsx";

// Perfil colaborador
const PANTALLAS = {
  repo: { titulo: "Mi repo", componente: MiRepo },
  plan: { titulo: "Plan de carrera", componente: Plan },
  seguimiento: { titulo: "Commit y seguimiento", componente: Seguimiento },
  logros: { titulo: "Mis logros", componente: Logros },
  feedback: { titulo: "Feedback", componente: Feedback },
};

// Perfil administrador (el backend también exige el rol)
const PANTALLAS_ADMIN = {
  colaboradores: { titulo: "Colaboradores", componente: Colaboradores },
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
  const [pantalla, setPantalla] = useState(null);
  const [error, setError] = useState("");

  const limpiarSesion = useCallback(() => {
    try {
      sessionStorage.removeItem(CLAVE_TOKEN);
    } catch {
      /* sin almacenamiento disponible */
    }
    setToken(null);
    setPerfil(null);
    setPantalla(null);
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

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pantalla]);

  if (!token) return <Acceso onIngreso={ingresar} />;

  if (!perfil) {
    return (
      <main className="centro">
        <div>
          <img src={MASCOTA} alt="" width="90" />
          {error ? (
            <>
              <p role="alert">{error}</p>
              <div className="fila" style={{ justifyContent: "center" }}>
                <button onClick={cargarPerfil}>Reintentar</button>
                <button className="secundario" onClick={limpiarSesion}>Salir</button>
              </div>
            </>
          ) : (
            <p>Cargando BlueGrow…</p>
          )}
        </div>
      </main>
    );
  }

  if (!perfil.tc_vigentes) {
    return <Terminos token={token} perfil={perfil} onAceptado={cargarPerfil} onSalir={salir} />;
  }

  const esAdmin = perfil.rol === "admin";
  const disponibles = esAdmin ? PANTALLAS_ADMIN : PANTALLAS;
  const clave = pantalla in disponibles ? pantalla : Object.keys(disponibles)[0];
  const Componente = disponibles[clave].componente;

  return (
    <>
      <header className="appbar">
        <div className="interior">
          <button className="marca" onClick={() => setPantalla(null)} aria-label="BlueGrow, ir al inicio">
            <img src={MASCOTA} alt="" />
            <span>
              <span className="wordmark claro">/bluegrow</span>
              <span className="lema">Agente de crecimiento</span>
            </span>
          </button>
          <nav className="tabs" aria-label="Secciones de BlueGrow">
            {Object.entries(disponibles).map(([id, { titulo }]) => (
              <button key={id} onClick={() => setPantalla(id)} aria-current={clave === id ? "page" : undefined}>
                {titulo}
              </button>
            ))}
          </nav>
          <div className="usuario">
            <span>
              <b>{perfil.nombre}</b>
              {esAdmin ? "Administración" : perfil.nivel}
            </span>
            <button onClick={salir}>Salir</button>
          </div>
        </div>
      </header>
      <main className="pantalla">
        <Componente token={token} perfil={perfil} irA={setPantalla} />
      </main>
      <footer className="pie">
        BlueGrow · Agente de crecimiento de los Bluetabers. Las evaluaciones y estimados del agente son
        referenciales: la calificación oficial la define la evaluación de desempeño.
      </footer>
    </>
  );
}
