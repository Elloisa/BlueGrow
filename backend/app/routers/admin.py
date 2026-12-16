"""Administración: reporte de seguimiento del agente y base de conocimiento.

Solo para usuarios con rol "admin" (colaboradores_autorizados.rol).
"""

import csv
import io
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_admin
from ..ingesta.sincronizador import sincronizar
from ..models import DocumentoConocimiento, SincronizacionConocimiento
from ..services import reportes
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/admin", tags=["administración"])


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
        f"{s.sharepoint_sitio.rstrip('/')}/{s.sharepoint_biblioteca}/{s.sharepoint_carpeta}"
        if s.fuente_conocimiento == "sharepoint"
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
