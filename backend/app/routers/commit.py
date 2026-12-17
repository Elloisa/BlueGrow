"""Commit semanal de BlueGrow: registro semanal de logros y estado del juego.

- POST /api/commit: el colaborador cuenta su semana en texto libre. El agente de ICA la
  clasifica por competencia y redacta cada logro en una frase, sin datos del cliente.
  Cada logro queda guardado como evidencia, enlazado a su interacción auditada.
- GET  /api/juego: racha, XP, celdas por semana y competencias completas del semestre.
- GET  /api/commit: las evidencias del colaborador, más recientes primero.

Los puntos y la racha son para el propio colaborador: no se usan para evaluar desempeño
(Política de Uso de IA de Bluetab, punto 7).
"""

import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import Evidencia, Pausa, Usuario
from ..services import agente
from ..services.formato import leer_json
from ..services.juego import calcular_juego, lunes
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api", tags=["commit"])

COMPETENCIAS = {
    "excelencia_tecnica": "Excelencia técnica",
    "trabajo_en_equipo": "Trabajo en equipo",
    "orientacion_cliente": "Orientación al cliente",
    "comunicacion": "Comunicación",
    "liderazgo": "Liderazgo",
}
_MAX_EVIDENCIAS = 3

INSTRUCCIONES_COMMIT = (
    "Eres el agente BlueGrow de Bluetab. Un colaborador te cuenta lo que hizo esta semana. "
    "Identifica como máximo 3 logros y clasifica cada uno en UNA de estas competencias: "
    + ", ".join(COMPETENCIAS)
    + ". Redacta cada logro en una frase en primera persona, en pasado y sin nombres de "
    "clientes, personas ni datos confidenciales. Si un logro no encaja en ninguna competencia, "
    "omítelo. No inventes logros que el colaborador no mencionó. Responde SOLO con JSON: "
    '{"evidencias": [{"competencia": "<código>", "resumen": "<frase>"}], '
    '"respuesta": "<1 o 2 frases para el colaborador>"}'
)


class CommitIn(BaseModel):
    texto: str = Field(min_length=3, max_length=2000)


class EvidenciaOut(BaseModel):
    id: int
    competencia: str
    competencia_nombre: str
    resumen: str
    fecha_dia: date


class CommitOut(BaseModel):
    evidencias: list[EvidenciaOut]
    respuesta: str
    interaccion_id: int


def _hoy() -> date:
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).date()


def _validar_commit(texto: str) -> str | None:
    datos = leer_json(texto)
    if datos is None:
        return "La respuesta no es un objeto JSON válido"
    evidencias = datos.get("evidencias")
    if not isinstance(evidencias, list):
        return "Falta la lista 'evidencias'"
    for e in evidencias:
        if not isinstance(e, dict) or e.get("competencia") not in COMPETENCIAS:
            return f"Competencia no válida: {e}"
        if not str(e.get("resumen") or "").strip():
            return "Evidencia sin resumen"
    return None


def _a_salida(e: Evidencia) -> EvidenciaOut:
    return EvidenciaOut(
        id=e.id, competencia=e.competencia, competencia_nombre=COMPETENCIAS.get(e.competencia, e.competencia),
        resumen=e.resumen, fecha_dia=e.fecha_dia,
    )


@router.post("/commit", response_model=CommitOut, status_code=201)
def registrar_commit(
    datos: CommitIn,
    ctx: Contexto = Depends(contexto_con_tc),
    db: Session = Depends(get_db),
) -> CommitOut:
    mensajes = [
        {"role": "system", "content": INSTRUCCIONES_COMMIT},
        {"role": "user", "content": json.dumps({"semana": datos.texto.strip()}, ensure_ascii=False)},
    ]
    r = agente.ejecutar(
        db, usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        agente="agente_commit", operacion="registrar_commit",
        mensajes=mensajes, validar=_validar_commit,
    )
    if not r.valido:
        raise HTTPException(status_code=502, detail="El agente no pudo clasificar tu semana. Intenta de nuevo.")

    contenido = leer_json(r.texto) or {}
    hoy = _hoy()
    guardadas = []
    for e in contenido.get("evidencias", [])[:_MAX_EVIDENCIAS]:
        evidencia = Evidencia(
            usuario_id=ctx.usuario.id, competencia=e["competencia"],
            resumen=str(e["resumen"]).strip()[:500], fecha_dia=hoy, interaccion_id=r.interaccion_id,
        )
        db.add(evidencia)
        guardadas.append(evidencia)
    db.commit()
    for e in guardadas:
        db.refresh(e)
    registrar_evento(db, "registrar_commit", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
                     detalle={"evidencias": len(guardadas)})
    respuesta = str(contenido.get("respuesta") or "Commit registrado.").strip()
    return CommitOut(evidencias=[_a_salida(e) for e in guardadas], respuesta=respuesta, interaccion_id=r.interaccion_id)


@router.get("/commit", response_model=list[EvidenciaOut])
def mis_evidencias(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> list[EvidenciaOut]:
    filas = db.scalars(
        select(Evidencia).where(Evidencia.usuario_id == ctx.usuario.id).order_by(Evidencia.id.desc()).limit(100)
    ).all()
    return [_a_salida(e) for e in filas]


@router.get("/juego")
def estado_juego(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    usuario_id = ctx.usuario.id
    hoy = _hoy()
    filas = db.execute(
        select(Evidencia.fecha_dia, Evidencia.competencia, Evidencia.tipo, Evidencia.resumen)
        .where(Evidencia.usuario_id == usuario_id)
    ).all()
    logros = [(f.fecha_dia, f.competencia) for f in filas if f.tipo != "certificacion"]
    tags = [(f.fecha_dia, f.resumen) for f in filas if f.tipo == "certificacion"]
    vacaciones = set(db.scalars(select(Pausa.semana).where(Pausa.usuario_id == usuario_id)).all())

    # Squad: solo conteos agregados, nunca quién hizo commit.
    personas = db.scalar(select(func.count(Usuario.id))) or 0
    con_commit = db.scalar(
        select(func.count(func.distinct(Evidencia.usuario_id))).where(Evidencia.fecha_dia >= lunes(hoy))
    ) or 0

    juego = calcular_juego(
        logros, hoy, vacaciones=vacaciones, tags=tags,
        squad_con_commit=con_commit, squad_personas=personas,
    )
    for c in juego["competencias"]:
        c["codigo"] = c["nombre"]
        c["nombre"] = COMPETENCIAS.get(c["nombre"], c["nombre"])
    registrar_evento(db, "ver_juego", usuario_id=usuario_id, sesion_id=ctx.sesion_id)
    return juego
