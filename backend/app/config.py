"""Configuración central del backend.

Lee todos los valores desde variables de entorno (o desde un archivo .env en desarrollo).
Ningún secreto va escrito en el código.
"""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Busca .env en la carpeta actual y en la raíz del proyecto (arrancando desde backend/).
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # --- Base de datos ---
    database_url: str = "postgresql+psycopg://bluegrow:bluegrow@localhost:5432/bluegrow"
    datos_demo: bool = False  # usuarios de prueba (matrículas públicas): nunca en un servidor
    # Primer administrador: se autoriza al arrancar y luego crea su cuenta en la app
    admin_matricula: str = ""
    admin_email: str = ""
    admin_nombre: str = "Administrador"

    @field_validator("database_url")
    @classmethod
    def _usar_psycopg3(cls, url: str) -> str:
        """Railway y otros servicios entregan postgresql:// o postgres://, sin el driver."""
        for prefijo in ("postgresql://", "postgres://"):
            if url.startswith(prefijo):
                return "postgresql+psycopg://" + url[len(prefijo):]
        return url

    # --- Sesiones ---
    secret_key: str = ""  # mínimo 32 caracteres
    duracion_sesion_horas: int = 8
    dominio_permitido: str = ""  # si tiene valor, solo correos de este dominio

    # --- ICA de IBM (API compatible con OpenAI) ---
    ica_base_url: str = ""  # https://api.servicesessentials.ibm.com/v1/chat-models (verificado)
    ica_api_key: str = ""
    ica_ruta_chat: str = "/chat/completions"
    ica_modelo: str = ""  # advantage_assist.advantage-assist (verificado)
    ica_temperatura: float = 0.3
    ica_max_tokens: int = 2048
    ica_timeout_segundos: float = 120.0

    # Costo por millón de tokens (USD). PROVISIONAL: reemplazar por la tarifa interna de ICA.
    costo_entrada_usd_1m: float = 3.0
    costo_salida_usd_1m: float = 15.0

    # Modo demo: respuestas simuladas si ICA no está configurada. SOLO desarrollo.
    modo_demo: bool = False

    # --- Base de conocimiento ---
    # "local" lee una carpeta del disco; "drive" lee la carpeta de Google Drive.
    fuente_conocimiento: str = "local"
    carpeta_conocimiento_local: str = "../base_conocimiento_demo"

    # Google Drive (API REST, cuenta de servicio con permiso de solo lectura)
    drive_carpeta: str = ""  # id o enlace de la carpeta
    google_credenciales: str = ""  # JSON de la cuenta de servicio, o ruta del archivo

    # División en fragmentos (caracteres)
    fragmento_tamano: int = 1000
    fragmento_solape: int = 150

    # Embeddings: "local" (fastembed/ONNX), "ica" (endpoint /embeddings de ICA) o "ninguno"
    embeddings_proveedor: str = "local"
    embeddings_modelo: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embeddings_dimension: int = 384  # debe coincidir con vector(384) en sql/001_schema.sql
    embeddings_cache: str = ""  # carpeta donde se guarda el modelo descargado

    # --- Otros ---
    zona_horaria: str = "America/Lima"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    version_tc: str = "2026.1"
    # Versión de las instrucciones (prompts) de los agentes; se guarda en cada interacción
    version_prompts: str = "2026.12.2"
    # Recordatorios del seguimiento diario (hora local, HH:MM): metas del día, pregunta de
    # cierre («¿lo lograste?») y último aviso antes de que termine el día.
    recordatorio_inicio: str = "09:00"
    recordatorio_cierre: str = "17:30"
    recordatorio_ultimo: str = "20:30"
    umbral_a: float = 85.0
    umbral_b: float = 70.0

    @property
    def lista_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origins.split(",") if origen.strip()]


@lru_cache
def get_settings() -> Settings:
    """Devuelve una única instancia de configuración (se crea la primera vez que se llama)."""
    return Settings()
