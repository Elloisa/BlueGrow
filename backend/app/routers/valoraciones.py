"""Valoración de las respuestas del agente (útil / no útil).

Es la señal principal para mejorar el agente: permite comparar versiones de prompts y
detectar respuestas mal valoradas (vista v_dataset_mejora_agente).
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import InteraccionAgente, ValoracionInteraccion
from ..schemas import ValoracionIn
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/agente", tags=["agente"])


@router.post("/valorar", status_code=201)
def valorar(datos: ValoracionIn, ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    """Crea o reemplaza la valoración del colaborador sobre una respuesta propia."""
    interaccion = db.get(InteraccionAgente, datos.interaccion_id)
    # Solo se valoran respuestas dirigidas al propio colaborador
    if interaccion is None or interaccion.usuario_id != ctx.usuario.id:
        raise HTTPException(status_code=404, detail="Respuesta no encontrada")

    valoracion = db.scalar(
        select(ValoracionInteraccion).where(
            ValoracionInteraccion.interaccion_id == datos.interaccion_id,
            ValoracionInteraccion.usuario_id == ctx.usuario.id,
        )
    )
    if valoracion is None:
        valoracion = ValoracionInteraccion(interaccion_id=datos.interaccion_id, usuario_id=ctx.usuario.id)
        db.add(valoracion)
    valoracion.util = datos.util
    valoracion.comentario = datos.comentario
    db.commit()
    registrar_evento(
        db, "valorar_respuesta", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"interaccion_id": datos.interaccion_id, "util": datos.util},
    )
    return {"estado": "registrado"}
