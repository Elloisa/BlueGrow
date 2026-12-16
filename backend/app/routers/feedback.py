"""Feedback, estimado de calificación y avance del colaborador.

Al registrar feedback:
1. Se guarda con sus puntajes.
2. Se calcula un porcentaje y un rango ESTIMADOS (no oficiales).
3. El agente sugiere ajustes a la ruta; si no responde, se devuelve el estimado igual.
"""

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import CalificacionEstimada, Feedback, Plan
from ..schemas import AvanceOut, CalificacionOut, FeedbackIn, FeedbackOut
from ..services import agente
from ..services.estimador import asignar_rango, calcular_porcentaje
from ..services.ica_client import ICANoDisponible
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api", tags=["feedback"])


@router.post("/feedback", response_model=FeedbackOut, status_code=201)
def registrar_feedback(
    datos: FeedbackIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> FeedbackOut:
    db.add(Feedback(usuario_id=ctx.usuario.id, texto=datos.texto, puntajes=datos.puntajes))

    # TODO: sustituir por la fórmula oficial y los pesos reales por competencia
    porcentaje = calcular_porcentaje(datos.puntajes)
    rango = asignar_rango(porcentaje)
    db.add(CalificacionEstimada(usuario_id=ctx.usuario.id, porcentaje=porcentaje, rango=rango))
    db.commit()
    registrar_evento(
        db, "registrar_feedback", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"rango_estimado": rango},
    )

    sugerencia, interaccion_id = _sugerir_ajuste(db, ctx, datos, porcentaje, rango)
    return FeedbackOut(
        porcentaje_estimado=porcentaje,
        rango_estimado=rango,
        sugerencia=sugerencia,
        interaccion_id=interaccion_id,
    )


def _sugerir_ajuste(db: Session, ctx: Contexto, datos: FeedbackIn, porcentaje: float, rango: str):
    """Pide al agente una sugerencia. Devuelve (None, None) si no hay plan o el agente falla."""
    plan = db.scalar(select(Plan).where(Plan.usuario_id == ctx.usuario.id, Plan.activo.is_(True)))
    if plan is None:
        return None, None

    mensajes = [
        {
            "role": "system",
            "content": (
                "Eres el agente de feedback de BlueGrow. Con el feedback y el plan del "
                "colaborador, sugiere un ajuste breve de la ruta. No prometas una calificación."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "plan_actual": plan.contenido,
                    "feedback": datos.texto,
                    "puntajes": datos.puntajes,
                    "porcentaje_estimado": porcentaje,
                    "rango_estimado": rango,
                },
                ensure_ascii=False,
            ),
        },
    ]
    try:
        r = agente.ejecutar(
            db, usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
            agente="agente_feedback", operacion="sugerir_feedback", mensajes=mensajes,
        )
        return r.texto, r.interaccion_id
    except ICANoDisponible:
        return None, None


@router.get("/avance", response_model=AvanceOut)
def avance(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> AvanceOut:
    historico = db.scalars(
        select(CalificacionEstimada)
        .where(CalificacionEstimada.usuario_id == ctx.usuario.id)
        .order_by(CalificacionEstimada.creado_en)
    ).all()
    registrar_evento(db, "ver_avance", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)

    ultimo = historico[-1] if historico else None
    return AvanceOut(
        rango_actual=ultimo.rango if ultimo else None,
        porcentaje_actual=ultimo.porcentaje if ultimo else None,
        historico=[
            CalificacionOut(fecha=c.creado_en, porcentaje=c.porcentaje, rango=c.rango) for c in historico
        ],
    )
