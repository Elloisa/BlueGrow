"""Modelos ORM. Reflejan las tablas de sql/001_schema.sql.

Bloques:
- Negocio: colaboradores, usuarios, consentimientos, planes, feedback, estimados, seguimiento.
- Base de conocimiento: documentos, fragmentos (con embedding) y sincronizaciones.
- Analítica y auditoría: sesiones, interacciones con el agente, valoraciones y eventos de uso.
"""

import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# ---------------------------------------------------------------- Negocio


class ColaboradorAutorizado(Base):
    """Matrículas cargadas desde RR. HH. Sin registro aquí no se puede crear cuenta."""

    __tablename__ = "colaboradores_autorizados"

    matricula: Mapped[str] = mapped_column(String(20), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    nombre: Mapped[str] = mapped_column(String(150))
    nivel: Mapped[str] = mapped_column(String(50))
    rol: Mapped[str] = mapped_column(String(20), default="colaborador")  # o "admin"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    matricula: Mapped[str] = mapped_column(
        ForeignKey("colaboradores_autorizados.matricula"), unique=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Consentimiento(Base):
    __tablename__ = "consentimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    version_tc: Mapped[str] = mapped_column(String(20))
    aceptado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Plan(Base):
    __tablename__ = "planes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    ruta: Mapped[str] = mapped_column(String(20))
    contenido: Mapped[dict] = mapped_column(JSON)
    activo: Mapped[bool] = mapped_column(default=True)
    interaccion_id: Mapped[int | None] = mapped_column(ForeignKey("interacciones_agente.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Feedback(Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    texto: Mapped[str | None] = mapped_column(String(4000))
    puntajes: Mapped[dict] = mapped_column(JSON)
    calificacion: Mapped[str | None] = mapped_column(String(1))  # la que dio el jefe (A-E)


class CalificacionEstimada(Base):
    __tablename__ = "calificaciones_estimadas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    porcentaje: Mapped[float] = mapped_column(Float)
    rango: Mapped[str] = mapped_column(String(1))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class MensajeSeguimiento(Base):
    """Conversación con el bot de seguimiento (tipo: diario, pregunta o respuesta)."""

    __tablename__ = "mensajes_seguimiento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    rol: Mapped[str] = mapped_column(String(15))
    tipo: Mapped[str] = mapped_column(String(15))
    contenido: Mapped[str] = mapped_column(Text)
    fecha_dia: Mapped[date] = mapped_column(Date)
    interaccion_id: Mapped[int | None] = mapped_column(ForeignKey("interacciones_agente.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Evidencia(Base):
    """Logro semanal clasificado por competencia (commit semanal). Ver sql/004_commit.sql."""

    __tablename__ = "evidencias"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    competencia: Mapped[str] = mapped_column(String(40))
    resumen: Mapped[str] = mapped_column(String(500))
    tipo: Mapped[str] = mapped_column(String(20), default="logro")
    fecha_dia: Mapped[date] = mapped_column(Date)
    interaccion_id: Mapped[int | None] = mapped_column(ForeignKey("interacciones_agente.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Pausa(Base):
    """Semana de vacaciones (lunes). Protege la racha."""

    __tablename__ = "pausas"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), primary_key=True)
    semana: Mapped[date] = mapped_column(Date, primary_key=True)


class FormularioPlan(Base):
    """PDI y respuestas del FODA que llena el colaborador. Ver sql/006."""

    __tablename__ = "formularios_plan"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), primary_key=True)
    pdi: Mapped[dict] = mapped_column(JSON, default=dict)
    foda: Mapped[dict] = mapped_column(JSON, default=dict)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CompromisoDiario(Base):
    """Meta del día tomada del cronograma del plan y lo que respondió el colaborador."""

    __tablename__ = "compromisos_diarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("planes.id"))
    fecha_dia: Mapped[date] = mapped_column(Date)
    descripcion: Mapped[str] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(15), default="pendiente")
    comentario: Mapped[str | None] = mapped_column(String(1000))
    actualizado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class EvaluacionAgente(Base):
    """Evaluación referencial de los logros hecha por el agente y su comparación con el jefe."""

    __tablename__ = "evaluaciones_agente"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    puntajes: Mapped[dict] = mapped_column(JSON)
    comparacion: Mapped[dict] = mapped_column(JSON)
    veredicto: Mapped[str] = mapped_column(String(20))
    resumen: Mapped[str | None] = mapped_column(Text)
    interaccion_id: Mapped[int | None] = mapped_column(ForeignKey("interacciones_agente.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ---------------------------------------------------------------- Base de conocimiento


class DocumentoConocimiento(Base):
    """Archivo de la base de conocimiento (SharePoint o carpeta local)."""

    __tablename__ = "documentos_conocimiento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fuente: Mapped[str] = mapped_column(String(20))  # "sharepoint" o "local"
    id_externo: Mapped[str] = mapped_column(String(500))  # id del ítem en SharePoint o ruta
    nombre: Mapped[str] = mapped_column(String(300))
    ruta: Mapped[str] = mapped_column(String(1000))
    url: Mapped[str | None] = mapped_column(String(2000))
    tipo: Mapped[str] = mapped_column(String(10))  # pdf, docx, pptx, xlsx
    version_origen: Mapped[str] = mapped_column(String(200))  # eTag de SharePoint o hash
    modificado_en: Mapped[datetime | None] = mapped_column(DateTime)
    num_fragmentos: Mapped[int] = mapped_column(Integer, default=0)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str | None] = mapped_column(Text)
    sincronizado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class FragmentoRAG(Base):
    """Fragmento de un documento con su embedding. La columna tsvector se calcula en SQL."""

    __tablename__ = "fragmentos_rag"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos_conocimiento.id", ondelete="CASCADE"))
    posicion: Mapped[int] = mapped_column(Integer)
    ubicacion: Mapped[str | None] = mapped_column(String(200))  # "Diapositiva 3", "Página 2"…
    texto: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384))
    modelo_embedding: Mapped[str | None] = mapped_column(String(200))


class SincronizacionConocimiento(Base):
    __tablename__ = "sincronizaciones_conocimiento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fuente: Mapped[str] = mapped_column(String(20))
    origen: Mapped[str] = mapped_column(String(1000))
    iniciado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    fin: Mapped[datetime | None] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(20), default="en_curso")
    archivos_nuevos: Mapped[int] = mapped_column(Integer, default=0)
    archivos_actualizados: Mapped[int] = mapped_column(Integer, default=0)
    archivos_sin_cambios: Mapped[int] = mapped_column(Integer, default=0)
    archivos_eliminados: Mapped[int] = mapped_column(Integer, default=0)
    archivos_con_error: Mapped[int] = mapped_column(Integer, default=0)
    fragmentos_generados: Mapped[int] = mapped_column(Integer, default=0)
    detalle: Mapped[str | None] = mapped_column(Text)


# ---------------------------------------------------------------- Analítica y auditoría


class Sesion(Base):
    """Sesión de uso: desde el login hasta el logout o el vencimiento del token."""

    __tablename__ = "sesiones"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    ultimo_evento: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    fin: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_fin: Mapped[str | None] = mapped_column(String(20))  # "logout"
    agente_usuario: Mapped[str | None] = mapped_column(String(300))  # navegador (sin IP)


class InteraccionAgente(Base):
    """Registro de auditoría de cada llamada a un agente. Solo inserción (trigger en SQL)."""

    __tablename__ = "interacciones_agente"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sesion_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sesiones.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    agente: Mapped[str] = mapped_column(String(50))
    operacion: Mapped[str] = mapped_column(String(40))
    proveedor: Mapped[str] = mapped_column(String(20))  # "ica" o "demo"
    modelo: Mapped[str | None] = mapped_column(String(100))
    version_prompt: Mapped[str] = mapped_column(String(30))
    mensajes_entrada: Mapped[list] = mapped_column(JSON)
    respuesta: Mapped[str | None] = mapped_column(Text)
    fragmentos_usados: Mapped[list] = mapped_column(JSON, default=list)
    tokens_entrada: Mapped[int] = mapped_column(Integer, default=0)
    tokens_salida: Mapped[int] = mapped_column(Integer, default=0)
    tokens_estimados: Mapped[bool] = mapped_column(Boolean, default=False)
    costo_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0)
    latencia_ms: Mapped[int] = mapped_column(Integer, default=0)
    estado: Mapped[str] = mapped_column(String(25))  # ok, error, respuesta_invalida
    detalle_error: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ValoracionInteraccion(Base):
    """Valoración del colaborador sobre una respuesta del agente (útil / no útil)."""

    __tablename__ = "valoraciones_interaccion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interaccion_id: Mapped[int] = mapped_column(ForeignKey("interacciones_agente.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    util: Mapped[bool] = mapped_column(Boolean)
    comentario: Mapped[str | None] = mapped_column(String(1000))
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class EventoUso(Base):
    """Evento de uso de la herramienta (login, generar_plan, enviar_mensaje…). Solo inserción."""

    __tablename__ = "eventos_uso"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sesion_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sesiones.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    evento: Mapped[str] = mapped_column(String(50))
    detalle: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
