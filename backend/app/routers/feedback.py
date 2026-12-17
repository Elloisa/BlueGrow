"""Feedback del jefe, replanteamiento del plan y avance del colaborador.

Al registrar feedback (POST /api/feedback):
1. Se guarda la calificación que dio el jefe: puntaje de 1 a 5 por competencia del
   diccionario y, si la hay, la calificación general (A-E), con los comentarios recibidos.
2. Se calcula además el estimado no oficial de siempre (histórico de «Mi avance»).
3. Si hay plan activo, el agente replantea las acciones y el cronograma con esos
   comentarios. El plan se actualiza y las metas pendientes de hoy se vuelven a elegir, así
   el seguimiento toma desde ya las actividades nuevas. Si el agente falla, el feedback
   queda guardado igual y el plan no cambia.
"""

import json

from fastapi import APIRouter, Depends
from pydantic import field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import CalificacionEstimada, CompromisoDiario, Feedback, Plan
from ..schemas import AvanceOut, CalificacionOut, FeedbackIn, FeedbackOut
from ..services import agente, reloj
from ..services.carrera import normalizar_plan, promedio
from ..services.competencias import DICCIONARIO
from ..services.estimador import asignar_rango, calcular_porcentaje
from ..services.formato import leer_json
from ..services.ica_client import ICANoDisponible
from ..services.telemetria import registrar_evento
from .plan import plan_activo

router = APIRouter(prefix="/api", tags=["feedback"])

INSTRUCCIONES_REPLANTEO = (
    "Eres el agente de feedback de BlueGrow (Bluetab). El colaborador registró la calificación y "
    "los comentarios que recibió de su jefe. Replantea su plan: conserva las acciones que siguen "
    "teniendo sentido, ajusta o agrega acciones que respondan a los comentarios y a las "
    "competencias con menor puntaje (escala 1 a 5 del diccionario de competencias), y arma el "
    "cronograma con fechas AAAA-MM-DD desde fecha_hoy. Máximo 8 acciones. No prometas una "
    "calificación ni un ascenso. Responde SOLO con JSON: {\"sugerencia\": \"<2 frases para el "
    "colaborador>\", \"cambios\": [\"<qué cambió y por qué>\"], \"acciones\": [\"<acción>\"], "
    "\"cronograma\": [{\"accion\": \"<acción>\", \"inicio\": \"AAAA-MM-DD\", \"fin\": \"AAAA-MM-DD\"}]}"
)


class FeedbackJefeIn(FeedbackIn):
    @field_validator("puntajes")
    @classmethod
    def _puntajes_validos(cls, puntajes: dict[str, int]) -> dict[str, int]:
        for codigo, valor in puntajes.items():
            if codigo not in DICCIONARIO:
                raise ValueError(f"Competencia desconocida: {codigo}")
            if not 1 <= valor <= 5:
                raise ValueError("Los puntajes van de 1 a 5")
        return puntajes


def _validar_replanteo(texto: str) -> str | None:
    datos = leer_json(texto)
    if datos is None:
        return "La respuesta no es un objeto JSON válido"
    if not isinstance(datos.get("acciones"), list) or not datos["acciones"]:
        return "Falta la lista 'acciones'"
    return None


@router.post("/feedback", response_model=FeedbackOut, status_code=201)
def registrar_feedback(
    datos: FeedbackJefeIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> FeedbackOut:
    texto = (datos.texto or "").strip() or None
    db.add(Feedback(usuario_id=ctx.usuario.id, texto=texto, puntajes=datos.puntajes, calificacion=datos.calificacion))

    # TODO: sustituir por la fórmula oficial y los pesos reales por competencia
    porcentaje = calcular_porcentaje(datos.puntajes)
    rango = asignar_rango(porcentaje)
    db.add(CalificacionEstimada(usuario_id=ctx.usuario.id, porcentaje=porcentaje, rango=rango))
    db.commit()
    registrar_evento(
        db, "registrar_feedback", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"calificacion": datos.calificacion},
    )

    sugerencia, cambios, interaccion_id = _replantear_plan(db, ctx, datos.puntajes, texto, datos.calificacion)
    return FeedbackOut(
        porcentaje_estimado=porcentaje,
        rango_estimado=rango,
        promedio=promedio(datos.puntajes),
        calificacion=datos.calificacion,
        sugerencia=sugerencia,
        plan_actualizado=bool(cambios),
        cambios=cambios,
        interaccion_id=interaccion_id,
    )


def _replantear_plan(db: Session, ctx: Contexto, puntajes: dict, texto: str | None, calificacion: str | None):
    """Pide al agente el plan ajustado y lo guarda. Devuelve (sugerencia, cambios, interacción)."""
    plan: Plan | None = plan_activo(db, ctx.usuario.id)
    if plan is None:
        return None, [], None
    hoy = reloj.hoy()
    mensajes = [
        {"role": "system", "content": INSTRUCCIONES_REPLANTEO},
        {"role": "user", "content": json.dumps({
            "fecha_hoy": hoy.isoformat(),
            "plan_actual": {k: plan.contenido.get(k) for k in (
                "posicion_actual", "posicion_futura", "competencias_requeridas", "acciones", "cronograma")},
            "comentarios_jefe": texto,
            "calificacion_general": calificacion,
            "puntajes": {DICCIONARIO[c]: v for c, v in puntajes.items()},
            "codigos_puntajes": puntajes,
        }, ensure_ascii=False)},
    ]
    try:
        r = agente.ejecutar(
            db, usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
            agente="agente_feedback", operacion="replantear_plan",
            mensajes=mensajes, validar=_validar_replanteo,
        )
    except ICANoDisponible:
        return None, [], None
    if not r.valido:
        return None, [], r.interaccion_id

    respuesta = leer_json(r.texto)
    cambios = [str(c).strip() for c in respuesta.get("cambios") or [] if str(c).strip()] or [
        "Acciones y cronograma ajustados con tu último feedback."
    ]
    contenido = dict(plan.contenido)
    contenido["acciones"] = respuesta["acciones"]
    contenido["cronograma"] = respuesta.get("cronograma")
    contenido = normalizar_plan(contenido, hoy)
    contenido["ajustes"] = [
        *plan.contenido.get("ajustes", []),
        {"fecha": hoy.isoformat(), "origen": "feedback", "cambios": cambios},
    ]
    plan.contenido = contenido
    # Las metas de hoy que aún no se respondieron se vuelven a elegir con el plan nuevo
    db.execute(delete(CompromisoDiario).where(
        CompromisoDiario.usuario_id == ctx.usuario.id,
        CompromisoDiario.fecha_dia == hoy,
        CompromisoDiario.estado == "pendiente",
    ))
    db.commit()
    sugerencia = str(respuesta.get("sugerencia") or "").strip() or None
    return sugerencia, cambios, r.interaccion_id


@router.get("/feedback")
def historial_feedback(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> list[dict]:
    filas = db.scalars(
        select(Feedback).where(Feedback.usuario_id == ctx.usuario.id).order_by(Feedback.fecha.desc(), Feedback.id.desc())
    ).all()
    return [
        {
            "id": f.id, "fecha": f.fecha, "calificacion": f.calificacion, "promedio": promedio(f.puntajes),
            "puntajes": f.puntajes, "texto": f.texto,
        }
        for f in filas
    ]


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
