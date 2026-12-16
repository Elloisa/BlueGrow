"""Generación y consulta del plan de carrera.

El agente de plan recibe el nivel del colaborador, las respuestas del diagnóstico y los
fragmentos más relevantes de la base de conocimiento (RAG). Devuelve un JSON con la ruta,
el PDI, el FODA, las competencias y las acciones. El backend agrega las fuentes usadas.
"""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import ColaboradorAutorizado, Plan
from ..schemas import PlanIn, PlanOut
from ..services import agente, rag
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/plan", tags=["plan"])

INSTRUCCIONES_PLAN = (
    "Eres el agente de planes de carrera de BlueGrow. Con base en el nivel del colaborador, "
    "su diagnóstico y el contexto oficial (fragmentos de la base de conocimiento), propone una "
    "ruta (lateral o ascendente), un PDI, un FODA y acciones concretas. Usa SOLO el contexto "
    "oficial para requisitos, competencias y cursos; si falta información, dilo. Responde SOLO "
    "con JSON con las claves: ruta, resumen, pdi, foda, competencias_requeridas, acciones."
)


def _validar_plan(texto: str) -> str | None:
    """Devuelve un mensaje de error si la respuesta no es un plan válido."""
    try:
        contenido = json.loads(texto)
    except json.JSONDecodeError:
        return "La respuesta no es JSON válido"
    if not isinstance(contenido, dict):
        return "La respuesta no es un objeto JSON"
    if contenido.get("ruta") not in (None, "lateral", "ascendente"):
        return f"Ruta no válida: {contenido.get('ruta')}"
    return None


@router.post("/generar", response_model=PlanOut, status_code=201)
def generar_plan(
    datos: PlanIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> Plan:
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)

    consulta = (
        f"plan de carrera nivel {autorizado.nivel} ruta {datos.ruta or 'ascendente lateral'} "
        f"competencias requisitos formación evaluación {' '.join(datos.respuestas_diagnostico)}"
    )
    fragmentos = rag.buscar(db, consulta, k=6)
    contexto = [
        {"documento": f.documento, "ubicacion": f.ubicacion, "texto": f.texto} for f in fragmentos
    ]

    mensajes = [
        {"role": "system", "content": INSTRUCCIONES_PLAN},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "nivel_actual": autorizado.nivel,
                    "ruta_solicitada": datos.ruta,
                    "respuestas_diagnostico": datos.respuestas_diagnostico,
                    "contexto_oficial": contexto,
                },
                ensure_ascii=False,
            ),
        },
    ]
    resultado = agente.ejecutar(
        db,
        usuario_id=ctx.usuario.id,
        sesion_id=ctx.sesion_id,
        agente="agente_plan",
        operacion="generar_plan",
        mensajes=mensajes,
        fragmentos_usados=[f.id for f in fragmentos],
        validar=_validar_plan,
    )
    if not resultado.valido:
        # No se guarda un plan a medias; el error queda auditado en interacciones_agente
        raise HTTPException(status_code=502, detail="El agente devolvió una respuesta no válida")

    contenido = json.loads(resultado.texto)
    ruta = contenido.get("ruta") or datos.ruta or "lateral"
    # Trazabilidad: documentos oficiales que se usaron como contexto (sin duplicados)
    fuentes = {}
    for f in fragmentos:
        fuentes.setdefault(f.documento, {"documento": f.documento, "url": f.url, "ubicaciones": []})
        if f.ubicacion and f.ubicacion not in fuentes[f.documento]["ubicaciones"]:
            fuentes[f.documento]["ubicaciones"].append(f.ubicacion)
    contenido["fuentes"] = list(fuentes.values())

    db.execute(update(Plan).where(Plan.usuario_id == ctx.usuario.id).values(activo=False))
    plan = Plan(
        usuario_id=ctx.usuario.id,
        ruta=ruta,
        contenido=contenido,
        activo=True,
        interaccion_id=resultado.interaccion_id,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    registrar_evento(
        db, "generar_plan", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"ruta": ruta, "fragmentos": len(fragmentos)},
    )
    return plan


@router.get("/actual", response_model=PlanOut)
def plan_actual(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> Plan:
    plan = db.scalar(select(Plan).where(Plan.usuario_id == ctx.usuario.id, Plan.activo.is_(True)))
    registrar_evento(db, "ver_plan", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Aún no tienes un plan activo")
    return plan
