"""Esquemas Pydantic: validan lo que entra y sale de la API."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from .services.competencias import DICCIONARIO


class CrearCuentaIn(BaseModel):
    """Alta de cuenta: la matrícula y el correo deben coincidir con la lista de RR. HH."""

    matricula: str = Field(min_length=3, max_length=20)
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    token: str


class PerfilOut(BaseModel):
    matricula: str
    email: str
    nombre: str
    nivel: str
    rol: str
    tc_vigentes: bool
    version_tc: str


class AceptarTCIn(BaseModel):
    aceptado: bool


class PlanIn(BaseModel):
    ruta: str | None = Field(default=None, pattern="^(lateral|ascendente)$")
    respuestas_diagnostico: list[str] = Field(default_factory=list, max_length=20)


class PlanOut(BaseModel):
    id: int
    ruta: str
    contenido: dict
    interaccion_id: int | None
    creado_en: datetime


class FeedbackIn(BaseModel):
    """Calificación que dio el jefe: puntajes 1-5 por competencia, letra general y comentarios."""

    texto: str | None = Field(default=None, max_length=4000)
    puntajes: dict[str, int] = Field(min_length=1)
    calificacion: str | None = Field(default=None, pattern="^[A-E]$")

    @field_validator("puntajes")
    @classmethod
    def _puntajes_validos(cls, puntajes: dict[str, int]) -> dict[str, int]:
        """Un valor fuera de rango rompería el estimado (0-100) al guardarlo: se rechaza con 422."""
        for codigo, valor in puntajes.items():
            if codigo not in DICCIONARIO:
                raise ValueError(f"Competencia desconocida: {codigo}")
            if not 1 <= valor <= 5:
                raise ValueError(f"El puntaje de {DICCIONARIO[codigo]} debe estar entre 1 y 5 (llegó {valor})")
        return puntajes


class FeedbackOut(BaseModel):
    porcentaje_estimado: float
    rango_estimado: str
    promedio: float | None = None
    calificacion: str | None = None
    sugerencia: str | None
    plan_actualizado: bool = False
    cambios: list[str] = Field(default_factory=list)
    interaccion_id: int | None
    aviso: str = "Estimado no oficial; la calificación oficial la define la evaluación de desempeño."


class CalificacionOut(BaseModel):
    fecha: datetime
    porcentaje: float
    rango: str


class AvanceOut(BaseModel):
    rango_actual: str | None
    porcentaje_actual: float | None
    meta_rango: str = "A"
    historico: list[CalificacionOut]


class MensajeIn(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class MensajeOut(BaseModel):
    id: int
    rol: str
    tipo: str
    contenido: str
    interaccion_id: int | None
    creado_en: datetime


class ConversacionOut(BaseModel):
    mensajes: list[MensajeOut]
    tiene_plan: bool
    aviso: str | None = None


class ValoracionIn(BaseModel):
    """Valoración de una respuesta del agente: útil o no útil, con comentario opcional."""

    interaccion_id: int
    util: bool
    comentario: str | None = Field(default=None, max_length=1000)
