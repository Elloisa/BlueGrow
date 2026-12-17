"""Plan de carrera: formularios (PDI y FODA), generación del plan e iniciativas.

Flujo del colaborador:
1. Llena su PDI (basado en «Mi PDI 2025.xlsx») y responde las preguntas del FODA.
   Se guardan en formularios_plan (POST /api/plan/formulario).
2. El agente de plan recibe esos formularios, su posición actual y los fragmentos más
   relevantes de la base de conocimiento (RAG). Devuelve el FODA, las competencias
   requeridas para la posición futura, las acciones y su cronograma. El backend completa
   el cronograma si falta y agrega las fuentes usadas.
3. Las iniciativas que el colaborador propone por su cuenta se suman al plan como acciones
   (POST /api/plan/iniciativa) y el seguimiento diario las toma desde ese momento.
"""

import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import ColaboradorAutorizado, CompromisoDiario, FormularioPlan, Plan
from ..schemas import PlanIn, PlanOut
from ..services import agente, rag, reloj
from ..services.carrera import avance_plan, normalizar_plan
from ..services.competencias import DICCIONARIO, NIVELES
from ..services.formato import leer_json
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/plan", tags=["plan"])

_MAX_FORMULARIO = 40_000  # caracteres del JSON del PDI + FODA

INSTRUCCIONES_PLAN = (
    "Eres el agente de planes de carrera de BlueGrow (Bluetab). Recibes la posición actual del "
    "colaborador, su PDI (propósito, sueño profesional, hitos, autodiagnóstico de competencias y "
    "objetivos), sus respuestas a las preguntas del FODA y el contexto oficial (fragmentos de la "
    "base de conocimiento). Con eso: 1) redacta su FODA a partir de sus respuestas; 2) indica las "
    "competencias requeridas para la posición futura con el nivel de dominio actual y requerido "
    "(1 a 5) según el diccionario de competencias; 3) propone de 4 a 8 acciones concretas y "
    "medibles con el modelo 70/20/10; 4) arma un cronograma con fecha de inicio y fin "
    "(AAAA-MM-DD) para cada acción a partir de fecha_hoy; 5) completa el PDI. Usa SOLO el "
    "contexto oficial para requisitos, competencias y cursos; si falta información, dilo. No "
    "prometas ascensos. Responde SOLO con JSON con las claves: ruta (lateral o ascendente), "
    "resumen, posicion_actual, posicion_futura, foda {fortalezas, oportunidades, debilidades, "
    "amenazas} (listas de frases), competencias_requeridas [{competencia, nivel_actual, "
    "nivel_requerido}], pdi [{competencia, accion, como_70_20_10, recursos, entregable, "
    "indicador, fecha}], acciones [texto], cronograma [{accion, inicio, fin}]."
)


class FormularioIn(BaseModel):
    pdi: dict = Field(default_factory=dict)
    foda: dict = Field(default_factory=dict)


class IniciativaIn(BaseModel):
    texto: str = Field(min_length=3, max_length=500)


def _validar_plan(texto: str) -> str | None:
    """Devuelve un mensaje de error si la respuesta no es un plan válido."""
    contenido = leer_json(texto)
    if contenido is None:
        return "La respuesta no es un objeto JSON válido"
    if contenido.get("ruta") not in (None, "lateral", "ascendente"):
        return f"Ruta no válida: {contenido.get('ruta')}"
    if not isinstance(contenido.get("acciones"), list) or not contenido["acciones"]:
        return "Falta la lista 'acciones'"
    return None


def plan_activo(db: Session, usuario_id: int) -> Plan | None:
    return db.scalar(select(Plan).where(Plan.usuario_id == usuario_id, Plan.activo.is_(True)))


def acciones_logradas(db: Session, usuario_id: int) -> set[str]:
    """Acciones que el colaborador marcó como logradas al menos una vez en sus metas diarias."""
    return set(db.scalars(
        select(CompromisoDiario.descripcion).where(
            CompromisoDiario.usuario_id == usuario_id, CompromisoDiario.estado == "logrado"
        )
    ).all())


def _formulario(db: Session, usuario_id: int) -> FormularioPlan | None:
    return db.get(FormularioPlan, usuario_id)


def posicion_futura(contenido: dict | None, pdi: dict | None) -> str | None:
    """Posición a la que apunta el colaborador: la del plan o, si no hay plan, la del PDI."""
    for valor in ((contenido or {}).get("posicion_futura"), (pdi or {}).get("categoria_deseada"),
                  (pdi or {}).get("sueno")):
        if valor and str(valor).strip():
            return str(valor).strip()
    return None


@router.get("/formulario")
def ver_formulario(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    f = _formulario(db, ctx.usuario.id)
    return {
        "pdi": f.pdi if f else {},
        "foda": f.foda if f else {},
        "actualizado_en": f.actualizado_en if f else None,
        "competencias": [{"codigo": c, "nombre": n} for c, n in DICCIONARIO.items()],
        "niveles": NIVELES,
    }


@router.post("/formulario")
def guardar_formulario(
    datos: FormularioIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> dict:
    if len(json.dumps(datos.model_dump(), ensure_ascii=False)) > _MAX_FORMULARIO:
        raise HTTPException(status_code=413, detail="El formulario es demasiado largo")
    f = _formulario(db, ctx.usuario.id)
    if f is None:
        f = FormularioPlan(usuario_id=ctx.usuario.id)
        db.add(f)
    f.pdi = datos.pdi
    f.foda = datos.foda
    f.actualizado_en = func.now()
    db.commit()
    registrar_evento(db, "guardar_formulario", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    return ver_formulario(ctx, db)


@router.post("/generar", response_model=PlanOut, status_code=201)
def generar_plan(
    datos: PlanIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> Plan:
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)
    formulario = _formulario(db, ctx.usuario.id)
    pdi = formulario.pdi if formulario else {}
    foda = formulario.foda if formulario else {}
    hoy = reloj.hoy()

    destino = posicion_futura(None, pdi) or ""
    consulta = (
        f"plan de carrera nivel {autorizado.nivel} {destino} ruta {datos.ruta or 'ascendente lateral'} "
        f"competencias requisitos criterios cambio de categoría formación "
        f"{' '.join(datos.respuestas_diagnostico)}"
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
                    "fecha_hoy": hoy.isoformat(),
                    "nivel_actual": autorizado.nivel,
                    "ruta_solicitada": datos.ruta,
                    "pdi": pdi,
                    "respuestas_foda": foda,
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

    contenido = normalizar_plan(leer_json(resultado.texto), hoy)
    ruta = contenido.get("ruta") or datos.ruta or "ascendente"
    contenido["ruta"] = ruta
    contenido["posicion_actual"] = contenido.get("posicion_actual") or autorizado.nivel
    contenido["posicion_futura"] = posicion_futura(contenido, pdi)
    # Trazabilidad: documentos oficiales que se usaron como contexto (sin duplicados)
    fuentes = {}
    for f in fragmentos:
        fuentes.setdefault(f.documento, {"documento": f.documento, "url": f.url, "ubicaciones": []})
        if f.ubicacion and f.ubicacion not in fuentes[f.documento]["ubicaciones"]:
            fuentes[f.documento]["ubicaciones"].append(f.ubicacion)
    contenido["fuentes"] = list(fuentes.values())

    # Las iniciativas propias siguen siendo logros aunque cambie el plan
    anterior = plan_activo(db, ctx.usuario.id)
    if anterior and anterior.contenido.get("iniciativas"):
        contenido["iniciativas"] = anterior.contenido["iniciativas"]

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
def ver_plan_actual(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> Plan:
    plan = plan_activo(db, ctx.usuario.id)
    registrar_evento(db, "ver_plan", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Aún no tienes un plan activo")
    return plan


@router.get("/avance")
def ver_avance_plan(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    """Posición actual y futura y porcentaje de acciones del plan logradas."""
    plan = plan_activo(db, ctx.usuario.id)
    formulario = _formulario(db, ctx.usuario.id)
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)
    contenido = plan.contenido if plan else {}
    acciones = [a for a in contenido.get("acciones", []) if isinstance(a, str)]
    return {
        "tiene_plan": plan is not None,
        "ruta": plan.ruta if plan else None,
        "posicion_actual": contenido.get("posicion_actual") or autorizado.nivel,
        "posicion_futura": posicion_futura(contenido, formulario.pdi if formulario else None),
        "avance": avance_plan(acciones, acciones_logradas(db, ctx.usuario.id)),
    }


@router.post("/iniciativa", response_model=PlanOut, status_code=201)
def registrar_iniciativa(
    datos: IniciativaIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> Plan:
    """Suma al plan una iniciativa propia que no estaba entre las acciones."""
    plan = plan_activo(db, ctx.usuario.id)
    if plan is None:
        raise HTTPException(status_code=409, detail="Primero genera tu plan de carrera")
    texto = " ".join(datos.texto.split())
    hoy = reloj.hoy()
    contenido = dict(plan.contenido)
    accion = f"Iniciativa propia: {texto}"
    contenido["iniciativas"] = [*contenido.get("iniciativas", []), {"texto": texto, "fecha": hoy.isoformat()}]
    if accion not in contenido.get("acciones", []):
        contenido["acciones"] = [*contenido.get("acciones", []), accion]
        contenido["cronograma"] = [
            *contenido.get("cronograma", []),
            {"accion": accion, "inicio": hoy.isoformat(), "fin": (hoy + timedelta(days=13)).isoformat(),
             "origen": "iniciativa"},
        ]
    contenido["ajustes"] = [
        *contenido.get("ajustes", []),
        {"fecha": hoy.isoformat(), "origen": "iniciativa", "cambios": [f"Se agregó tu iniciativa: {texto}"]},
    ]
    plan.contenido = normalizar_plan(contenido, plan.creado_en.date() if plan.creado_en else hoy)
    db.commit()
    db.refresh(plan)
    registrar_evento(db, "registrar_iniciativa", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    return plan
