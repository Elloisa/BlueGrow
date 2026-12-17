"""Release del semestre: borrador de autoevaluación, tarjeta de cierre y brief para el líder.

POST /api/release: el agente de ICA redacta, SOLO con las evidencias registradas por el
colaborador, un borrador de autoevaluación por competencia, una frase para la tarjeta y un
brief para la conversación con su líder. No se guarda ni se envía a nadie: el colaborador
lo revisa, lo edita y decide qué compartir (aprobación humana, Política de Uso de IA).
No asigna notas ni rangos (punto 7 de la política).
"""

import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Contexto, contexto_con_tc
from ..models import ColaboradorAutorizado, Evidencia, Pausa
from ..services import agente
from ..services.formato import leer_json
from ..services.juego import EVIDENCIAS_POR_COMPETENCIA, calcular_juego
from ..services.telemetria import registrar_evento
from . import commit as _commit
from .commit import COMPETENCIAS

router = APIRouter(prefix="/api", tags=["release"])

_SEMANAS = 26

INSTRUCCIONES_RELEASE = (
    "Eres el agente BlueGrow de Bluetab. Con las evidencias que el colaborador registró durante "
    "el semestre, redacta el BORRADOR de su autoevaluación. Usa SOLO esas evidencias: no "
    "inventes logros, cifras, certificaciones ni resultados. No pongas notas, puntajes ni "
    "rangos, y no prometas ascensos. Escribe en primera persona. Responde SOLO con JSON: "
    '{"autoevaluacion": [{"competencia": "<código>", "texto": "<2 o 3 frases>"}], '
    '"oportunidad": "<1 frase sobre qué reforzar>", '
    '"frase_tarjeta": "<1 frase corta y positiva que resuma el semestre>", '
    '"brief": {"brecha": "<en qué enfocarse>", "pedido": "<qué pedir al líder>"}}'
)


def _validar_release(texto: str) -> str | None:
    datos = leer_json(texto)
    if datos is None:
        return "La respuesta no es un objeto JSON válido"
    auto = datos.get("autoevaluacion")
    if not isinstance(auto, list) or not auto:
        return "Falta la lista 'autoevaluacion'"
    for bloque in auto:
        if not isinstance(bloque, dict) or bloque.get("competencia") not in COMPETENCIAS:
            return f"Competencia no válida: {bloque}"
        if not str(bloque.get("texto") or "").strip():
            return "Bloque de autoevaluación sin texto"
    return None


@router.post("/release")
def generar_release(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> dict:
    usuario_id = ctx.usuario.id
    hoy = _commit._hoy()
    desde = hoy - timedelta(weeks=_SEMANAS)
    filas = db.scalars(
        select(Evidencia)
        .where(Evidencia.usuario_id == usuario_id, Evidencia.fecha_dia >= desde)
        .order_by(Evidencia.fecha_dia)
    ).all()
    if not filas:
        raise HTTPException(status_code=409, detail="Aún no tienes commits este semestre. Registra tu semana primero.")

    por_competencia: dict[str, list[str]] = {}
    for e in filas:
        por_competencia.setdefault(e.competencia, []).append(e.resumen)
    pendientes = [
        COMPETENCIAS[c] for c in COMPETENCIAS
        if len(por_competencia.get(c, [])) < EVIDENCIAS_POR_COMPETENCIA
    ]
    vacaciones = set(db.scalars(select(Pausa.semana).where(Pausa.usuario_id == usuario_id)).all())
    juego = calcular_juego([(e.fecha_dia, e.competencia) for e in filas], hoy, vacaciones=vacaciones)
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)

    mensajes = [
        {"role": "system", "content": INSTRUCCIONES_RELEASE},
        {"role": "user", "content": json.dumps({
            "nivel_actual": autorizado.nivel if autorizado else None,
            "commits": juego["commits"],
            "racha_max": juego["racha_max"],
            "evidencias_por_competencia": por_competencia,
            "competencias_pendientes": pendientes,
        }, ensure_ascii=False)},
    ]
    r = agente.ejecutar(
        db, usuario_id=usuario_id, sesion_id=ctx.sesion_id,
        agente="agente_release", operacion="generar_release",
        mensajes=mensajes, validar=_validar_release,
    )
    if not r.valido:
        raise HTTPException(status_code=502, detail="El agente no pudo armar el borrador. Intenta de nuevo.")

    contenido = leer_json(r.texto) or {}
    brief = contenido.get("brief") if isinstance(contenido.get("brief"), dict) else {}
    registrar_evento(db, "generar_release", usuario_id=usuario_id, sesion_id=ctx.sesion_id)
    return {
        "autoevaluacion": [
            {
                "competencia": b["competencia"],
                "competencia_nombre": COMPETENCIAS[b["competencia"]],
                "evidencias": len(por_competencia.get(b["competencia"], [])),
                "texto": str(b["texto"]).strip(),
            }
            for b in contenido["autoevaluacion"]
        ],
        "oportunidad": str(contenido.get("oportunidad") or "").strip(),
        "frase_tarjeta": str(contenido.get("frase_tarjeta") or "").strip(),
        "brief": {"brecha": str(brief.get("brecha") or "").strip(), "pedido": str(brief.get("pedido") or "").strip()},
        "tarjeta": {
            "commits": juego["commits"],
            "evidencias": juego["evidencias"],
            "racha_max": juego["racha_max"],
            "competencias_completas": sum(1 for c in juego["competencias"] if c["completa"]),
            "xp": juego["xp"],
        },
        "interaccion_id": r.interaccion_id,
    }
