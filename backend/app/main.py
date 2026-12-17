"""Punto de entrada de la API de BlueGrow.

Arranque local:   uvicorn app.main:app --reload --port 8000   (desde backend/)
Documentación:    http://localhost:8000/docs
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .routers import admin, auth, commit, feedback, logros, plan, registro, release, seguimiento, valoraciones
from .services.ica_client import ICANoDisponible

app = FastAPI(
    title="BlueGrow · Agente de crecimiento",
    version="0.3.0",
    description="API de BlueGrow, el agente de crecimiento de los Bluetabers. Las evaluaciones del agente son referenciales, no oficiales.",
)

# CORS: solo los orígenes de CORS_ORIGINS pueden llamar a la API desde el navegador.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().lista_cors,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(registro.router)
app.include_router(plan.router)
app.include_router(feedback.router)
app.include_router(seguimiento.router)
app.include_router(valoraciones.router)
app.include_router(admin.router)
app.include_router(commit.router)
app.include_router(release.router)
app.include_router(logros.router)


@app.exception_handler(ICANoDisponible)
def ica_no_disponible(_: Request, exc: ICANoDisponible) -> JSONResponse:
    """Si el agente no responde, se devuelve 503 con un mensaje claro en lugar de un 500."""
    return JSONResponse(
        status_code=503,
        content={"detail": "El agente de IA no está disponible. Intenta más tarde."},
    )


@app.get("/healthz", tags=["salud"])
def healthz() -> dict:
    """Verificación de que el servicio responde (usada por Docker y el balanceador)."""
    return {"estado": "ok", "modo_demo": get_settings().modo_demo}
