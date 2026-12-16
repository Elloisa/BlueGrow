"""Bot de seguimiento dentro de la web.

- GET  /api/seguimiento: devuelve la conversación. Si el colaborador tiene plan activo y
  aún no recibió su mensaje de hoy, el agente lo genera en ese momento (uno por día).
- POST /api/seguimiento/mensaje: el colaborador pregunta algo y el agente responde con su
  plan, su último estimado, la conversación reciente y fragmentos de la base de conocimiento.

Cada respuesta del bot queda enlazada a su registro en interacciones_agente (auditoría) y
el colaborador puede valorarla como útil o no útil.
"""

import json
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import CalificacionEstimada, MensajeSeguimiento, Plan
from ..schemas import ConversacionOut, MensajeIn, MensajeOut
from ..services import agente, rag
from ..services.ica_client import ICANoDisponible
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/seguimiento", tags=["seguimiento"])

_LIMITE_HISTORIAL = 50
_CONTEXTO_AGENTE = 10

INSTRUCCIONES = (
    "Eres el agente de seguimiento de BlueGrow y conversas con un colaborador dentro de la "
    "aplicación web. Si tipo es 'diario', escribe un saludo breve con 2 o 3 acciones concretas "
    "para hoy tomadas de su plan. Si tipo es 'respuesta', responde su pregunta de forma breve "
    "y práctica, alineada a su plan y al contexto oficial. Si mencionas el estimado de "
    "calificación, aclara que es no oficial. No compartas datos de otros colaboradores."
)


def _hoy() -> date:
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).date()


@router.get("", response_model=ConversacionOut)
def conversacion(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> ConversacionOut:
    usuario_id = ctx.usuario.id
    registrar_evento(db, "abrir_seguimiento", usuario_id=usuario_id, sesion_id=ctx.sesion_id)
    plan = _plan_activo(db, usuario_id)
    aviso = None

    if plan is None:
        aviso = "Genera tu plan en «Mi plan» para empezar a recibir acciones diarias."
    elif not _tiene_diario(db, usuario_id, _hoy()):
        try:
            r = agente.ejecutar(
                db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
                agente="agente_seguimiento", operacion="seguimiento_diario",
                mensajes=_mensajes_agente(db, usuario_id, plan, "diario"),
            )
            _guardar(db, usuario_id, "bot", "diario", r.texto, r.interaccion_id)
        except ICANoDisponible:
            aviso = "El agente no está disponible en este momento. Intenta más tarde."
        except IntegrityError:
            db.rollback()  # otra solicitud simultánea ya guardó el mensaje de hoy

    mensajes = [MensajeOut.model_validate(m, from_attributes=True) for m in _historial(db, usuario_id)]
    return ConversacionOut(mensajes=mensajes, tiene_plan=plan is not None, aviso=aviso)


@router.post("/mensaje", response_model=list[MensajeOut], status_code=201)
def enviar_mensaje(
    datos: MensajeIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> list[MensajeSeguimiento]:
    usuario_id = ctx.usuario.id
    plan = _plan_activo(db, usuario_id)
    if plan is None:
        raise HTTPException(status_code=409, detail="Primero genera tu plan de carrera")

    texto = datos.texto.strip()
    pregunta = _guardar(db, usuario_id, "colaborador", "pregunta", texto, None)
    registrar_evento(db, "enviar_mensaje", usuario_id=usuario_id, sesion_id=ctx.sesion_id)

    fragmentos = rag.buscar(db, texto, k=3)
    # Si el agente falla, el manejador global devuelve 503; la pregunta queda guardada.
    r = agente.ejecutar(
        db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
        agente="agente_seguimiento", operacion="seguimiento_respuesta",
        mensajes=_mensajes_agente(db, usuario_id, plan, "respuesta", pregunta=texto, fragmentos=fragmentos),
        fragmentos_usados=[f.id for f in fragmentos],
    )
    respuesta = _guardar(db, usuario_id, "bot", "respuesta", r.texto, r.interaccion_id)
    return [pregunta, respuesta]


def _plan_activo(db: Session, usuario_id: int) -> Plan | None:
    return db.scalar(select(Plan).where(Plan.usuario_id == usuario_id, Plan.activo.is_(True)))


def _tiene_diario(db: Session, usuario_id: int, dia: date) -> bool:
    return (
        db.scalar(
            select(MensajeSeguimiento.id).where(
                MensajeSeguimiento.usuario_id == usuario_id,
                MensajeSeguimiento.tipo == "diario",
                MensajeSeguimiento.fecha_dia == dia,
            )
        )
        is not None
    )


def _guardar(
    db: Session, usuario_id: int, rol: str, tipo: str, contenido: str, interaccion_id: int | None
) -> MensajeSeguimiento:
    mensaje = MensajeSeguimiento(
        usuario_id=usuario_id, rol=rol, tipo=tipo, contenido=contenido,
        fecha_dia=_hoy(), interaccion_id=interaccion_id,
    )
    db.add(mensaje)
    db.commit()
    db.refresh(mensaje)
    return mensaje


def _historial(db: Session, usuario_id: int, limite: int = _LIMITE_HISTORIAL) -> list[MensajeSeguimiento]:
    recientes = db.scalars(
        select(MensajeSeguimiento)
        .where(MensajeSeguimiento.usuario_id == usuario_id)
        .order_by(MensajeSeguimiento.id.desc())
        .limit(limite)
    ).all()
    return list(reversed(recientes))


def _mensajes_agente(
    db: Session,
    usuario_id: int,
    plan: Plan,
    tipo: str,
    pregunta: str | None = None,
    fragmentos: list | None = None,
) -> list[dict]:
    ultimo = db.scalar(
        select(CalificacionEstimada)
        .where(CalificacionEstimada.usuario_id == usuario_id)
        .order_by(CalificacionEstimada.creado_en.desc())
    )
    datos = {
        "tipo": tipo,
        "fecha": _hoy().isoformat(),
        "plan": plan.contenido,
        "ultimo_estimado": {"porcentaje": ultimo.porcentaje, "rango": ultimo.rango} if ultimo else None,
        "conversacion_reciente": [
            {"rol": m.rol, "contenido": m.contenido} for m in _historial(db, usuario_id, _CONTEXTO_AGENTE)
        ],
        "pregunta": pregunta,
        "contexto_oficial": [
            {"documento": f.documento, "ubicacion": f.ubicacion, "texto": f.texto} for f in (fragmentos or [])
        ],
    }
    return [
        {"role": "system", "content": INSTRUCCIONES},
        {"role": "user", "content": json.dumps(datos, ensure_ascii=False)},
    ]
