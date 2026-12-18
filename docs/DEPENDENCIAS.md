# Dependencias del proyecto BlueGrow

Listado de dependencias, su propósito y dónde se declaran. Las versiones en los archivos son
rangos mínimos: antes de desplegar, fijarlas con `pip freeze > requirements.lock` y
`npm install` (que genera `package-lock.json`).

## Backend (Python 3.11+)

Declaradas en `backend/requirements.txt` (producción) y `backend/requirements-dev.txt` (desarrollo).

| Paquete | Versión mínima | Propósito en el proyecto |
|---|---|---|
| fastapi | 0.115 | API REST y documentación automática en `/docs` |
| uvicorn[standard] | 0.30 | Servidor ASGI |
| pydantic / pydantic-settings | 2.7 / 2.4 | Validación de datos y lectura de `.env` |
| sqlalchemy | 2.0.30 | ORM y conexión a PostgreSQL |
| psycopg[binary] | 3.2 | Driver de PostgreSQL |
| pgvector | 0.3 | Tipo `Vector` y distancia coseno para el RAG |
| httpx | 0.27 | Llamadas a ICA y a la API de Google Drive |
| PyJWT[crypto] | 2.8 | Tokens de sesión; firma de la cuenta de servicio de Google |
| tzdata | 2024.1 | Zonas horarias (necesaria en Windows) |
| pypdf | 5.0 | Extracción de texto de PDF |
| python-docx | 1.1 | Extracción de texto de Word |
| python-pptx | 1.0 | Extracción de texto de PowerPoint |
| openpyxl | 3.1 | Extracción de datos de Excel |
| fastembed | 0.4 | Embeddings locales con ONNX (modelo `paraphrase-multilingual-MiniLM-L12-v2`) |
| pytest | 8.0 | Pruebas (solo desarrollo) |
| fpdf2 | 2.7 | Genera el PDF sintético de la base de conocimiento (solo desarrollo) |

El hash de contraseñas usa `hashlib.pbkdf2_hmac` de la biblioteca estándar.

## Frontend (Node.js 20+)

| Paquete | Versión mínima | Tipo | Propósito |
|---|---|---|---|
| react / react-dom | 18.3 | Producción | Interfaz de usuario |
| vite | 5.4 | Desarrollo | Servidor de desarrollo y compilación |
| @vitejs/plugin-react | 4.3 | Desarrollo | Soporte de React en Vite |

El reporte y su gráfico se construyen con HTML y CSS, sin librerías de gráficos.

## Servicios

| Servicio | Uso |
|---|---|
| PostgreSQL 16 + pgvector (imagen `pgvector/pgvector:pg16`) | Datos, vectores del RAG, auditoría y vistas de analítica |
| nginx 1.27 | Sirve el frontend compilado |
| ICA de IBM | Runtime obligatorio de los agentes (contrato pendiente de confirmar) |
| Google Drive API | Fuente de la base de conocimiento (solo lectura, permiso `drive.readonly`) |
| Hugging Face | Descarga única del modelo de embeddings (~220 MB) |

## Herramientas locales

| Herramienta | Versión | Uso |
|---|---|---|
| Docker Desktop | reciente | Ejecutar la aplicación completa o solo PostgreSQL |
| Python | 3.11+ | Backend y scripts |
| Node.js | 20+ | Frontend (desarrollo local) |
