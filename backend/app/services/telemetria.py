"""Sesiones y eventos de uso de la herramienta (insumo de los KPIs de uso)."""

import uuid

from sqlalchemy.orm import Session

from ..models import EventoUso, Sesion

# Eventos que registra el backend. Mantener esta lista alineada con el README.
EVENTOS = {
    "crear_cuenta",
    "login",
    "logout",
    "aceptar_tc",
    "generar_plan",
    "ver_plan",
    "registrar_feedback",
    "ver_avance",
    "abrir_seguimiento",
    "enviar_mensaje",
    "valorar_respuesta",
    "sincronizar_conocimiento",
    "ver_reporte",
    "registrar_commit",
    "ver_juego",
    "generar_release",
    "guardar_formulario",
    "registrar_iniciativa",
    "actualizar_meta",
    "ver_logros",
    "evaluar_logros",
    "ver_colaboradores",
}


def iniciar_sesion(db: Session, usuario_id: int, agente_usuario: str | None) -> uuid.UUID:
    sesion = Sesion(id=uuid.uuid4(), usuario_id=usuario_id, agente_usuario=(agente_usuario or "")[:300] or None)
    db.add(sesion)
    db.commit()
    return sesion.id


def registrar_evento(
    db: Session,
    evento: str,
    *,
    usuario_id: int | None,
    sesion_id: uuid.UUID | None,
    detalle: dict | None = None,
) -> None:
    if evento not in EVENTOS:
        raise ValueError(f"Evento no registrado: {evento}")
    db.add(EventoUso(evento=evento, usuario_id=usuario_id, sesion_id=sesion_id, detalle=detalle))
    db.commit()
