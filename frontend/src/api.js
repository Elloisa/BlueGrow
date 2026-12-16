// Cliente HTTP hacia el backend. Adjunta el token de sesión en cada solicitud.

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function solicitar(ruta, token, { metodo = "GET", cuerpo } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  let respuesta;
  try {
    respuesta = await fetch(`${API_URL}${ruta}`, {
      method: metodo,
      headers,
      body: cuerpo ? JSON.stringify(cuerpo) : undefined,
    });
  } catch {
    throw new Error("No se pudo conectar con el servidor. ¿Está encendido el backend?");
  }
  if (!respuesta.ok) {
    const datos = await respuesta.json().catch(() => ({}));
    // Sesión vencida: la app escucha este evento y vuelve a la pantalla de acceso
    if (respuesta.status === 401 && token) window.dispatchEvent(new Event("sesion-vencida"));
    const detalle = Array.isArray(datos.detail) ? "Revisa los datos ingresados" : datos.detail;
    throw new Error(detalle || `Error ${respuesta.status}`);
  }
  return respuesta;
}

/**
 * Llama a un endpoint del backend y devuelve el JSON (o null si no hay contenido).
 * @param {string} ruta - ruta relativa, por ejemplo "/api/plan/actual"
 * @param {string|null} token - token de sesión (null si no aplica)
 * @param {object} [opciones] - método y cuerpo
 */
export async function llamar(ruta, token, opciones) {
  const respuesta = await solicitar(ruta, token, opciones);
  if (respuesta.status === 204) return null;
  return respuesta.json().catch(() => null);
}

/** Descarga un archivo protegido (por ejemplo, el CSV de costos) y lo guarda. */
export async function descargar(ruta, token, nombreArchivo) {
  const respuesta = await solicitar(ruta, token);
  const url = URL.createObjectURL(await respuesta.blob());
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombreArchivo;
  enlace.click();
  URL.revokeObjectURL(url);
}
