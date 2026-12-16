// Configuración de Vite: compila React y sirve la app en desarrollo.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Lee el .env de la raíz del proyecto. Vite solo expone al navegador las variables
  // que empiezan con VITE_, así que SECRET_KEY o ICA_API_KEY nunca llegan al frontend.
  envDir: "..",
  server: {
    port: 5173, // debe estar en CORS_ORIGINS del backend
  },
});
