"""Dependencias compartidas: usuario y sesión actuales a partir del token."""

import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import ColaboradorAutorizado, Consentimiento, Sesion, Usuario
from .services.auth import credenciales_desde_header


@dataclass
class Contexto:
    usuario: Usuario
    sesion_id: uuid.UUID


def contexto_actual(
    credenciales: tuple[int, uuid.UUID] = Depends(credenciales_desde_header),
    db: Session = Depends(get_db),
) -> Contexto:
    """Valida que la sesión siga abierta y actualiza su última actividad."""
    usuario_id, sesion_id = credenciales
    sesion = db.get(Sesion, sesion_id)
    if sesion is None or sesion.fin is not None or sesion.usuario_id != usuario_id:
        raise HTTPException(status_code=401, detail="Sesión inválida o vencida")
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=401, detail="Sesión inválida o vencida")
    db.execute(update(Sesion).where(Sesion.id == sesion_id).values(ultimo_evento=func.now()))
    db.commit()
    return Contexto(usuario=usuario, sesion_id=sesion_id)


def tc_vigentes_aceptados(db: Session, usuario_id: int) -> bool:
    version = get_settings().version_tc
    return (
        db.scalar(
            select(Consentimiento.id).where(
                Consentimiento.usuario_id == usuario_id,
                Consentimiento.version_tc == version,
            )
        )
        is not None
    )


def contexto_con_tc(ctx: Contexto = Depends(contexto_actual), db: Session = Depends(get_db)) -> Contexto:
    """Exige haber aceptado la versión vigente de los T&C."""
    if not tc_vigentes_aceptados(db, ctx.usuario.id):
        raise HTTPException(status_code=403, detail="Debes aceptar los T&C vigentes")
    return ctx


def contexto_admin(ctx: Contexto = Depends(contexto_con_tc), db: Session = Depends(get_db)) -> Contexto:
    """Exige rol de administrador (definido en colaboradores_autorizados.rol)."""
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)
    if autorizado is None or autorizado.rol != "admin":
        raise HTTPException(status_code=403, detail="Solo para administradores")
    return ctx
