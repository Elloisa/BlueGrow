"""Mis logros: línea de tiempo y evaluación del agente frente a la del jefe.

- GET  /api/logros: resumen de logros por semana (evidencias del commit, metas diarias
  cumplidas e iniciativas propias), hitos importantes, última calificación del jefe y
  última evaluación del agente.
- POST /api/logros/evaluar: a pedido del colaborador, el agente estima su nivel de 1 a 5 en
  cada competencia del diccionario usando SOLO su evidencia. Se compara con la última
  calificación del jefe, competencia por competencia, y se indica si avanzó o no.

La evaluación del agente es una referencia para el propio colaborador: no reemplaza ni
modifica la evaluación de desempeño oficial (Política de Uso de IA).
"""

import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import CompromisoDiario, EvaluacionAgente, Evidencia, Feedback, Plan
from ..services import agente, rag, reloj
from ..services.carrera import comparar_evaluacion, linea_tiempo, promedio
from ..services.competencias import DICCIONARIO, NIVELES
from ..services.formato import leer_json
from ..services.telemetria import registrar_evento
from .commit import COMPETENCIAS as COMPETENCIAS_COMMIT
from .plan import plan_activo

router = APIRouter(prefix="/api/logros", tags=["logros"])

_SEMANAS = 26

INSTRUCCIONES_EVALUACION = (
    "Eres el agente evaluador de BlueGrow (Bluetab). Con la evidencia que registró el colaborador "
    "(logros semanales, metas diarias cumplidas e iniciativas propias) y el diccionario de "
    "competencias (contexto oficial), estima su nivel de dominio actual de 1 a 5 en cada "
    "competencia: 1 No lo describe, 2 Requiere desarrollo, 3 Lo describe, 4 Sobresaliente, "
    "5 Referente. Básate SOLO en la evidencia: si una competencia no tiene evidencia, no la "
    "puntúes. No inventes logros. Es una referencia para el colaborador, no una calificación "
    "oficial. Responde SOLO con JSON: {\"puntajes\": {\"<código>\": <1-5>}, \"justificacion\": "
    "{\"<código>\": \"<1 frase>\"}, \"resumen\": \"<2 frases>\"}. Códigos válidos: "
    + ", ".join(DICCIONARIO)
)

MENSAJES_VEREDICTO = {
    "avanzaste": "¡Avanzaste! Según tu evidencia, hoy estás por encima de tu última calificación.",
    "no_avanzaste": "Aún no se ve un avance frente a tu última calificación. Revisa las competencias con diferencia negativa o en cero y enfoca ahí tus próximas metas.",
    "sin_referencia": "Registra la calificación de tu jefe en «Feedback» para poder compararla con la del agente.",
}


def _validar_evaluacion(texto: str) -> str | None:
    datos = leer_json(texto)
    if datos is None:
        return "La respuesta no es un objeto JSON válido"
    puntajes = datos.get("puntajes")
    if not isinstance(puntajes, dict) or not puntajes:
        return "Falta el objeto 'puntajes'"
    for codigo, valor in puntajes.items():
        if codigo not in DICCIONARIO:
            return f"Competencia no válida: {codigo}"
        if not isinstance(valor, (int, float)) or not 1 <= valor <= 5:
            return f"Puntaje fuera de escala: {codigo}={valor}"
    return None


def _fecha(valor) -> date | None:
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


def _ultimo_feedback(db: Session, usuario_id: int) -> Feedback | None:
    return db.scalar(
        select(Feedback).where(Feedback.usuario_id == usuario_id).order_by(Feedback.fecha.desc(), Feedback.id.desc())
    )


def _calificacion_salida(f: Feedback | None) -> dict | None:
    if f is None:
        return None
    return {"fecha": f.fecha, "calificacion": f.calificacion, "promedio": promedio(f.puntajes), "puntajes": f.puntajes}


def _evaluacion_salida(e: EvaluacionAgente | None) -> dict | None:
    if e is None:
        return None
    return {
        "fecha": e.creado_en, **e.comparacion, "veredicto": e.veredicto,
        "mensaje": MENSAJES_VEREDICTO[e.veredicto], "resumen": e.resumen, "interaccion_id": e.interaccion_id,
    }


def _iniciativas(plan: Plan | None) -> list[tuple[date, str]]:
    salida = []
    for i in (plan.contenido.get("iniciativas", []) if plan else []):
        if isinstance(i, dict) and i.get("texto") and _fecha(i.get("fecha")):
            salida.append((_fecha(i["fecha"]), str(i["texto"])))
    return salida


@router.get("")
def mis_logros(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    usuario_id = ctx.usuario.id
    evidencias = db.execute(
        select(Evidencia.fecha_dia, Evidencia.competencia, Evidencia.resumen, Evidencia.tipo)
        .where(Evidencia.usuario_id == usuario_id)
    ).all()
    metas = db.scalars(
        select(CompromisoDiario.fecha_dia).where(
            CompromisoDiario.usuario_id == usuario_id, CompromisoDiario.estado == "logrado"
        )
    ).all()
    feedbacks = db.scalars(select(Feedback).where(Feedback.usuario_id == usuario_id)).all()
    planes = db.scalars(select(Plan).where(Plan.usuario_id == usuario_id)).all()
    ultima_eval = db.scalar(
        select(EvaluacionAgente).where(EvaluacionAgente.usuario_id == usuario_id)
        .order_by(EvaluacionAgente.creado_en.desc(), EvaluacionAgente.id.desc())
    )

    tiempo = linea_tiempo(
        [(e.fecha_dia, COMPETENCIAS_COMMIT.get(e.competencia, e.competencia), e.resumen, e.tipo) for e in evidencias],
        list(metas),
        _iniciativas(plan_activo(db, usuario_id)),
        [(f.fecha.date(), f.calificacion, promedio(f.puntajes)) for f in feedbacks if f.fecha],
        [(p.creado_en.date(), p.contenido.get("posicion_futura")) for p in planes if p.creado_en],
    )
    registrar_evento(db, "ver_logros", usuario_id=usuario_id, sesion_id=ctx.sesion_id)
    return {
        **tiempo,
        "ultima_calificacion": _calificacion_salida(_ultimo_feedback(db, usuario_id)),
        "ultima_evaluacion": _evaluacion_salida(ultima_eval),
        "niveles": NIVELES,
    }


@router.post("/evaluar")
def evaluar(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    usuario_id = ctx.usuario.id
    hoy = reloj.hoy()
    desde = hoy - timedelta(weeks=_SEMANAS)
    evidencias = db.scalars(
        select(Evidencia).where(Evidencia.usuario_id == usuario_id, Evidencia.fecha_dia >= desde)
        .order_by(Evidencia.fecha_dia)
    ).all()
    metas = db.scalars(
        select(CompromisoDiario.descripcion).where(
            CompromisoDiario.usuario_id == usuario_id, CompromisoDiario.estado == "logrado",
            CompromisoDiario.fecha_dia >= desde,
        )
    ).all()
    plan = plan_activo(db, usuario_id)
    iniciativas = [texto for _, texto in _iniciativas(plan)]
    if not evidencias and not metas and not iniciativas:
        raise HTTPException(status_code=409, detail="Aún no hay logros para evaluar. Registra tu semana o tus metas primero.")

    por_competencia: dict[str, list[str]] = {}
    for e in evidencias:
        por_competencia.setdefault(COMPETENCIAS_COMMIT.get(e.competencia, e.competencia), []).append(e.resumen)
    fragmentos = rag.buscar(db, "diccionario de competencias niveles de dominio conductas esperadas", k=4)

    mensajes = [
        {"role": "system", "content": INSTRUCCIONES_EVALUACION},
        {"role": "user", "content": json.dumps({
            "posicion_actual": (plan.contenido.get("posicion_actual") if plan else None),
            "posicion_futura": (plan.contenido.get("posicion_futura") if plan else None),
            "logros_por_competencia": por_competencia,
            "metas_diarias_cumplidas": {"total": len(metas), "ejemplos": list(dict.fromkeys(metas))[:15]},
            "iniciativas": iniciativas,
            "contexto_oficial": [
                {"documento": f.documento, "ubicacion": f.ubicacion, "texto": f.texto} for f in fragmentos
            ],
        }, ensure_ascii=False)},
    ]
    r = agente.ejecutar(
        db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
        agente="agente_evaluacion", operacion="evaluar_logros",
        mensajes=mensajes, fragmentos_usados=[f.id for f in fragmentos], validar=_validar_evaluacion,
    )
    if not r.valido:
        raise HTTPException(status_code=502, detail="El agente no pudo evaluar tus logros. Intenta de nuevo.")

    respuesta = leer_json(r.texto)
    puntajes = {c: int(round(v)) for c, v in respuesta["puntajes"].items()}
    jefe = _ultimo_feedback(db, usuario_id)
    comparacion = comparar_evaluacion(puntajes, jefe.puntajes if jefe else None)
    justificacion = respuesta.get("justificacion") if isinstance(respuesta.get("justificacion"), dict) else {}
    for fila in comparacion["filas"]:
        fila["justificacion"] = str(justificacion.get(fila["codigo"]) or "").strip() or None

    evaluacion = EvaluacionAgente(
        usuario_id=usuario_id, puntajes=puntajes,
        comparacion={k: v for k, v in comparacion.items() if k != "veredicto"},
        veredicto=comparacion["veredicto"], resumen=str(respuesta.get("resumen") or "").strip() or None,
        interaccion_id=r.interaccion_id,
    )
    db.add(evaluacion)
    db.commit()
    db.refresh(evaluacion)
    registrar_evento(
        db, "evaluar_logros", usuario_id=usuario_id, sesion_id=ctx.sesion_id,
        detalle={"veredicto": evaluacion.veredicto},
    )
    return {**_evaluacion_salida(evaluacion), "ultima_calificacion": _calificacion_salida(jefe)}
