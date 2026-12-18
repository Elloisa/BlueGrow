"""Administración: reporte del agente, reporte de colaboradores y base de conocimiento.

Solo para usuarios con rol "admin" (colaboradores_autorizados.rol).
"""

import csv
import io
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_admin
from ..ingesta.fuentes import id_carpeta
from ..ingesta.sincronizador import sincronizar
from ..models import (
    ColaboradorAutorizado, CompromisoDiario, DocumentoConocimiento, EvaluacionAgente, Evidencia, Feedback,
    FormularioPlan, Plan, SincronizacionConocimiento, Usuario,
)
from ..services import reportes
from ..services.carrera import avance_plan, palabras_clave, promedio
from ..services.juego import EVIDENCIAS_POR_COMPETENCIA
from ..services.telemetria import registrar_evento
from .commit import COMPETENCIAS as COMPETENCIAS_COMMIT
from .plan import posicion_futura

router = APIRouter(prefix="/api/admin", tags=["administración"])


def _fila_colaborador(db: Session, autorizado: ColaboradorAutorizado, usuario: Usuario | None) -> dict:
    """Resumen de un colaborador para el reporte del administrador."""
    fila = {
        "matricula": autorizado.matricula, "nombre": autorizado.nombre, "tiene_cuenta": usuario is not None,
        "posicion_actual": autorizado.nivel, "posicion_futura": None, "ruta": None,
        "avance_plan": None, "ultima_calificacion": None, "evaluacion_agente": None,
        "logros": {"evidencias": 0, "competencias_completas": 0, "metas_logradas": 0, "iniciativas": 0,
                   "resumen": "Sin cuenta creada.", "palabras_clave": []},
    }
    if usuario is None:
        return fila

    plan = db.scalar(select(Plan).where(Plan.usuario_id == usuario.id, Plan.activo.is_(True)))
    formulario = db.get(FormularioPlan, usuario.id)
    logradas = set(db.scalars(select(CompromisoDiario.descripcion).where(
        CompromisoDiario.usuario_id == usuario.id, CompromisoDiario.estado == "logrado")).all())
    contenido = plan.contenido if plan else {}
    fila["posicion_actual"] = contenido.get("posicion_actual") or autorizado.nivel
    fila["posicion_futura"] = posicion_futura(contenido, formulario.pdi if formulario else None)
    fila["ruta"] = plan.ruta if plan else None
    if plan:
        fila["avance_plan"] = avance_plan([a for a in contenido.get("acciones", []) if isinstance(a, str)], logradas)

    jefe = db.scalar(select(Feedback).where(Feedback.usuario_id == usuario.id)
                     .order_by(Feedback.fecha.desc(), Feedback.id.desc()))
    if jefe:
        fila["ultima_calificacion"] = {"fecha": jefe.fecha, "calificacion": jefe.calificacion, "promedio": promedio(jefe.puntajes)}
    evaluacion = db.scalar(select(EvaluacionAgente).where(EvaluacionAgente.usuario_id == usuario.id)
                           .order_by(EvaluacionAgente.creado_en.desc(), EvaluacionAgente.id.desc()))
    if evaluacion:
        fila["evaluacion_agente"] = {"fecha": evaluacion.creado_en, "veredicto": evaluacion.veredicto,
                                     "promedio": promedio(evaluacion.puntajes)}

    evidencias = db.execute(select(Evidencia.competencia, Evidencia.resumen).where(Evidencia.usuario_id == usuario.id)).all()
    por_competencia = Counter(COMPETENCIAS_COMMIT.get(e.competencia, e.competencia) for e in evidencias)
    iniciativas = [i.get("texto", "") for i in contenido.get("iniciativas", []) if isinstance(i, dict)]
    metas = db.scalar(select(func.count(CompromisoDiario.id)).where(
        CompromisoDiario.usuario_id == usuario.id, CompromisoDiario.estado == "logrado")) or 0
    partes = [f"{n} en {c}" for c, n in por_competencia.most_common(3)]
    resumen = (f"{len(evidencias)} logro(s): " + ", ".join(partes)) if evidencias else "Sin logros registrados"
    if metas:
        resumen += f" · {metas} meta(s) diaria(s) cumplida(s)"
    if iniciativas:
        resumen += f" · {len(iniciativas)} iniciativa(s) propia(s)"
    fila["logros"] = {
        "evidencias": len(evidencias),
        "competencias_completas": sum(1 for n in por_competencia.values() if n >= EVIDENCIAS_POR_COMPETENCIA),
        "metas_logradas": metas,
        "iniciativas": len(iniciativas),
        "resumen": resumen + ".",
        "palabras_clave": palabras_clave([e.resumen for e in evidencias] + iniciativas),
    }
    return fila


@router.get("/colaboradores")
def colaboradores(ctx: Contexto = Depends(contexto_admin), db: Session = Depends(get_db)) -> dict:
    """Colaboradores de la plataforma con su avance, posiciones, calificación y logros."""
    filas = db.execute(
        select(ColaboradorAutorizado, Usuario)
        .outerjoin(Usuario, Usuario.matricula == ColaboradorAutorizado.matricula)
        .where(ColaboradorAutorizado.rol == "colaborador")
        .order_by(ColaboradorAutorizado.nombre)
    ).all()
    registrar_evento(db, "ver_colaboradores", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    colaboradores = [_fila_colaborador(db, autorizado, usuario) for autorizado, usuario in filas]
    con_plan = [c for c in colaboradores if c["avance_plan"]]
    return {
        "colaboradores": colaboradores,
        "totales": {
            "colaboradores": len(colaboradores),
            "con_cuenta": sum(1 for c in colaboradores if c["tiene_cuenta"]),
            "con_plan": len(con_plan),
            "avance_medio_pct": round(sum(c["avance_plan"]["porcentaje"] for c in con_plan) / len(con_plan)) if con_plan else None,
        },
    }


def _periodo(desde: date | None, hasta: date | None) -> tuple[date, date]:
    hasta = hasta or datetime.now(ZoneInfo(get_settings().zona_horaria)).date()
    desde = desde or hasta - timedelta(days=29)
    if desde > hasta:
        raise HTTPException(status_code=400, detail="La fecha inicial es posterior a la final")
    return desde, hasta


@router.get("/reporte")
def reporte(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    ctx: Contexto = Depends(contexto_admin),
    db: Session = Depends(get_db),
) -> dict:
    """KPIs del agente, de uso y de costos del periodo (por defecto, últimos 30 días)."""
    desde, hasta = _periodo(desde, hasta)
    registrar_evento(db, "ver_reporte", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)
    return reportes.generar(db, desde, hasta)


@router.get("/reporte/costos-por-sesion.csv")
def costos_csv(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    _: Contexto = Depends(contexto_admin),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Costo por sesión de cada usuario en CSV (separador ';' para Excel en español)."""
    desde, hasta = _periodo(desde, hasta)
    filas = reportes.sesiones_periodo(db, {"desde": desde, "hasta": hasta + timedelta(days=1)})
    salida = io.StringIO()
    columnas = ["sesion_id", "matricula", "nombre", "nivel", "inicio", "fin", "duracion_min",
                "interacciones", "tokens_entrada", "tokens_salida", "costo_usd"]
    escritor = csv.DictWriter(salida, fieldnames=columnas, delimiter=";")
    escritor.writeheader()
    escritor.writerows(filas)
    nombre = f"costos_por_sesion_{desde}_{hasta}.csv"
    return StreamingResponse(
        iter(["﻿" + salida.getvalue()]),  # BOM para que Excel lea los acentos
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/conocimiento")
def estado_conocimiento(_: Contexto = Depends(contexto_admin), db: Session = Depends(get_db)) -> dict:
    s = get_settings()
    documentos = db.scalars(select(DocumentoConocimiento).order_by(DocumentoConocimiento.nombre)).all()
    sincronizaciones = db.scalars(
        select(SincronizacionConocimiento).order_by(SincronizacionConocimiento.id.desc()).limit(10)
    ).all()
    origen = (
        f"https://drive.google.com/drive/folders/{id_carpeta(s.drive_carpeta)}"
        if s.fuente_conocimiento == "drive"
        else s.carpeta_conocimiento_local
    )
    return {
        "configuracion": {
            "fuente": s.fuente_conocimiento,
            "origen": origen,
            "embeddings_proveedor": s.embeddings_proveedor,
            "embeddings_modelo": s.embeddings_modelo if s.embeddings_proveedor != "ninguno" else None,
            "fragmento_tamano": s.fragmento_tamano,
            "fragmento_solape": s.fragmento_solape,
        },
        "documentos": [
            {
                "id": d.id, "nombre": d.nombre, "ruta": d.ruta, "url": d.url, "tipo": d.tipo,
                "activo": d.activo, "num_fragmentos": d.num_fragmentos, "error": d.error,
                "modificado_en": d.modificado_en, "sincronizado_en": d.sincronizado_en,
            }
            for d in documentos
        ],
        "sincronizaciones": [
            {
                "id": x.id, "fuente": x.fuente, "inicio": x.inicio, "fin": x.fin, "estado": x.estado,
                "nuevos": x.archivos_nuevos, "actualizados": x.archivos_actualizados,
                "sin_cambios": x.archivos_sin_cambios, "eliminados": x.archivos_eliminados,
                "con_error": x.archivos_con_error, "fragmentos": x.fragmentos_generados,
                "detalle": x.detalle,
            }
            for x in sincronizaciones
        ],
    }


@router.post("/conocimiento/sincronizar")
def sincronizar_conocimiento(ctx: Contexto = Depends(contexto_admin), db: Session = Depends(get_db)) -> dict:
    """Lee la fuente y actualiza documentos, fragmentos y embeddings. Solo procesa cambios."""
    r = sincronizar(db, iniciado_por=ctx.usuario.id)
    registrar_evento(
        db, "sincronizar_conocimiento", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id,
        detalle={"estado": r.estado, "fragmentos": r.fragmentos_generados},
    )
    return {
        "estado": r.estado, "nuevos": r.archivos_nuevos, "actualizados": r.archivos_actualizados,
        "sin_cambios": r.archivos_sin_cambios, "eliminados": r.archivos_eliminados,
        "con_error": r.archivos_con_error, "fragmentos": r.fragmentos_generados, "detalle": r.detalle,
    }
