"""Aceptación de términos y condiciones (T&C).

POST /api/registro/aceptar-tc guarda la aceptación de la versión vigente con su fecha.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_actual, tc_vigentes_aceptados
from ..models import Consentimiento
from ..schemas import AceptarTCIn
from ..services.telemetria import registrar_evento

router = APIRouter(prefix="/api/registro", tags=["registro"])


@router.post("/aceptar-tc", status_code=201)
def aceptar_tc(
    datos: AceptarTCIn,
    ctx: Contexto = Depends(contexto_actual),
    db: Session = Depends(get_db),
) -> dict:
    """No hay aceptación implícita: se rechaza si el colaborador no marca la casilla."""
    if not datos.aceptado:
        raise HTTPException(status_code=400, detail="Debes aceptar los T&C para continuar")

    version = get_settings().version_tc
    if not tc_vigentes_aceptados(db, ctx.usuario.id):
        db.add(Consentimiento(usuario_id=ctx.usuario.id, version_tc=version))
        db.commit()
        registrar_evento(
            db, "aceptar_tc", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id, detalle={"version": version}
        )
    return {"version_tc": version, "estado": "aceptado"}
