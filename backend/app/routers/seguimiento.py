"""Seguimiento diario: metas del día, cierre del día y conversación con el bot.

- GET  /api/seguimiento/hoy: metas de hoy, tomadas del cronograma del plan (se crean la
  primera vez que se consultan en el día) y horarios de los recordatorios.
- POST /api/seguimiento/metas/{id}: el colaborador indica si logró la meta, si no, o si
  necesita más tiempo (pasa al día siguiente). Al marcar todas, el bot cierra el día.
- GET  /api/seguimiento: la conversación. Si hay plan activo y aún no hay mensaje de hoy,
  el agente lo genera recordando las metas del día (uno por día).
- POST /api/seguimiento/mensaje: el colaborador pregunta algo y el agente responde con su
  plan (acciones actualizadas), sus metas, su última calificación y la base de conocimiento.

Cada respuesta del bot queda enlazada a su registro en interacciones_agente (auditoría) y
el colaborador puede valorarla como útil o no útil.
"""

import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import CompromisoDiario, Feedback, MensajeSeguimiento, Plan
from ..schemas import ConversacionOut, MensajeIn, MensajeOut
from ..services import agente, rag, reloj
from ..services.carrera import elegir_metas, mensaje_cierre, normalizar_cronograma, promedio
from ..services.ica_client import ICANoDisponible
from ..services.telemetria import registrar_evento
from .plan import acciones_logradas, plan_activo

router = APIRouter(prefix="/api/seguimiento", tags=["seguimiento"])

_LIMITE_HISTORIAL = 50
_CONTEXTO_AGENTE = 10

INSTRUCCIONES = (
    "Eres el agente de seguimiento de BlueGrow y conversas con un colaborador dentro de la "
    "aplicación web. Si tipo es 'diario', escribe un saludo breve, recuerda en viñetas las "
    "metas de metas_hoy (ya elegidas del cronograma de su plan) y pídele que al final del día "
    "marque si las logró o si necesita más tiempo. Si tipo es 'respuesta', responde su "
    "pregunta de forma breve y práctica, alineada a su plan y al contexto oficial. Si cuenta "
    "una iniciativa que no está en su plan, sugiérele registrarla como iniciativa. No "
    "compartas datos de otros colaboradores."
)


class MetaIn(BaseModel):
    estado: str = Field(pattern="^(logrado|no_logrado|mas_tiempo)$")
    comentario: str | None = Field(default=None, max_length=1000)


def cronograma_de(plan: Plan) -> list[dict]:
    """Cronograma del plan; los planes anteriores a esta versión no lo traían."""
    c = plan.contenido or {}
    acciones = [a for a in c.get("acciones", []) if isinstance(a, str)]
    inicio = plan.creado_en.date() if plan.creado_en else reloj.hoy()
    return normalizar_cronograma(c.get("cronograma"), acciones, inicio)


def _metas_del_dia(db: Session, usuario_id: int, dia: date) -> list[CompromisoDiario]:
    return list(db.scalars(
        select(CompromisoDiario)
        .where(CompromisoDiario.usuario_id == usuario_id, CompromisoDiario.fecha_dia == dia)
        .order_by(CompromisoDiario.id)
    ).all())


def asegurar_metas(db: Session, usuario_id: int, plan: Plan, dia: date) -> list[CompromisoDiario]:
    """Devuelve las metas de hoy; si aún no existen, las elige del cronograma y las guarda."""
    existentes = _metas_del_dia(db, usuario_id, dia)
    if existentes:
        return existentes

    acciones = set(plan.contenido.get("acciones", []))
    ultimo_dia = db.scalar(
        select(func.max(CompromisoDiario.fecha_dia)).where(
            CompromisoDiario.usuario_id == usuario_id, CompromisoDiario.fecha_dia < dia
        )
    )
    arrastradas = [
        m.descripcion for m in (_metas_del_dia(db, usuario_id, ultimo_dia) if ultimo_dia else [])
        if m.estado in ("pendiente", "mas_tiempo") and m.descripcion in acciones
    ]
    elegidas = elegir_metas(cronograma_de(plan), acciones_logradas(db, usuario_id), arrastradas, dia)
    for descripcion in elegidas:
        db.add(CompromisoDiario(usuario_id=usuario_id, plan_id=plan.id, fecha_dia=dia, descripcion=descripcion))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # otra solicitud simultánea ya creó las metas de hoy
    return _metas_del_dia(db, usuario_id, dia)


def _meta_salida(m: CompromisoDiario) -> dict:
    return {"id": m.id, "descripcion": m.descripcion, "estado": m.estado, "comentario": m.comentario}


@router.get("/hoy")
def metas_de_hoy(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    s = get_settings()
    hoy = reloj.hoy()
    plan = plan_activo(db, ctx.usuario.id)
    metas = asegurar_metas(db, ctx.usuario.id, plan, hoy) if plan else []
    return {
        "fecha": hoy.isoformat(),
        "tiene_plan": plan is not None,
        "metas": [_meta_salida(m) for m in metas],
        "pendientes": sum(1 for m in metas if m.estado == "pendiente"),
        "recordatorios": {
            "inicio": s.recordatorio_inicio,
            "cierre": s.recordatorio_cierre,
            "ultimo": s.recordatorio_ultimo,
        },
    }


@router.post("/metas/{meta_id}")
def responder_meta(
    meta_id: int,
    datos: MetaIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> dict:
    meta = db.get(CompromisoDiario, meta_id)
    if meta is None or meta.usuario_id != ctx.usuario.id:
        raise HTTPException(status_code=404, detail="Meta no encontrada")
    if meta.fecha_dia != reloj.hoy():
        raise HTTPException(status_code=409, detail="Solo puedes actualizar las metas de hoy")
    meta.estado = datos.estado
    meta.comentario = (datos.comentario or "").strip() or None
    meta.actualizado_en = func.now()
    db.commit()
    registrar_evento(
        db, "actualizar_meta", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"estado": datos.estado},
    )
    metas = _metas_del_dia(db, ctx.usuario.id, meta.fecha_dia)
    estados = [m.estado for m in metas]
    mensaje = None
    if "pendiente" not in estados:
        manana = [m.descripcion for m in metas if m.estado == "mas_tiempo"]
        mensaje = mensaje_cierre(estados, manana)
    return {"meta": _meta_salida(meta), "metas": [_meta_salida(m) for m in metas], "mensaje": mensaje}


@router.get("", response_model=ConversacionOut)
def conversacion(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> ConversacionOut:
    usuario_id = ctx.usuario.id
    registrar_evento(db, "abrir_seguimiento", usuario_id=usuario_id, sesion_id=ctx.sesion_id)
    plan = plan_activo(db, usuario_id)
    aviso = None
    hoy = reloj.hoy()

    if plan is None:
        aviso = "Genera tu plan en «Plan de carrera» para empezar a recibir metas diarias."
    elif not _tiene_diario(db, usuario_id, hoy):
        metas = [m.descripcion for m in asegurar_metas(db, usuario_id, plan, hoy)]
        try:
            r = agente.ejecutar(
                db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
                agente="agente_seguimiento", operacion="seguimiento_diario",
                mensajes=_mensajes_agente(db, usuario_id, plan, "diario", metas=metas),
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
    plan = plan_activo(db, usuario_id)
    if plan is None:
        raise HTTPException(status_code=409, detail="Primero genera tu plan de carrera")

    texto = datos.texto.strip()
    pregunta = _guardar(db, usuario_id, "colaborador", "pregunta", texto, None)
    registrar_evento(db, "enviar_mensaje", usuario_id=usuario_id, sesion_id=ctx.sesion_id)

    metas = [m.descripcion for m in _metas_del_dia(db, usuario_id, reloj.hoy())]
    fragmentos = rag.buscar(db, texto, k=3)
    # Si el agente falla, el manejador global devuelve 503; la pregunta queda guardada.
    r = agente.ejecutar(
        db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
        agente="agente_seguimiento", operacion="seguimiento_respuesta",
        mensajes=_mensajes_agente(db, usuario_id, plan, "respuesta", pregunta=texto,
                                  fragmentos=fragmentos, metas=metas),
        fragmentos_usados=[f.id for f in fragmentos],
    )
    respuesta = _guardar(db, usuario_id, "bot", "respuesta", r.texto, r.interaccion_id)
    return [pregunta, respuesta]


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
        fecha_dia=reloj.hoy(), interaccion_id=interaccion_id,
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
    metas: list[str] | None = None,
) -> list[dict]:
    ultimo = db.scalar(
        select(Feedback).where(Feedback.usuario_id == usuario_id).order_by(Feedback.fecha.desc(), Feedback.id.desc())
    )
    datos = {
        "tipo": tipo,
        "fecha": reloj.hoy().isoformat(),
        "plan": plan.contenido,
        "metas_hoy": metas or [],
        "ultima_calificacion": (
            {"calificacion": ultimo.calificacion, "promedio": promedio(ultimo.puntajes)} if ultimo else None
        ),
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
