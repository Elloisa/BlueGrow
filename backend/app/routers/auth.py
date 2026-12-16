"""Cuentas y sesiones: crear cuenta, iniciar y cerrar sesión, consultar el perfil.

Cada login crea una fila en "sesiones" (para KPIs de uso y costo por sesión) y su id viaja
dentro del token. Cerrar sesión marca la sesión como terminada y el token deja de servir.
"""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import Contexto, contexto_actual, tc_vigentes_aceptados
from ..models import ColaboradorAutorizado, Sesion, Usuario
from ..schemas import CrearCuentaIn, LoginIn, PerfilOut, TokenOut
from ..services.auth import crear_token, hashear_password, verificar_password
from ..services.telemetria import iniciar_sesion, registrar_evento

router = APIRouter(prefix="/api/auth", tags=["autenticación"])


def _abrir_sesion(db: Session, usuario_id: int, evento: str, navegador: str | None) -> TokenOut:
    sesion_id = iniciar_sesion(db, usuario_id, navegador)
    registrar_evento(db, evento, usuario_id=usuario_id, sesion_id=sesion_id)
    return TokenOut(token=crear_token(usuario_id, sesion_id))


@router.post("/crear-cuenta", response_model=TokenOut, status_code=201)
def crear_cuenta(
    datos: CrearCuentaIn,
    db: Session = Depends(get_db),
    user_agent: str | None = Header(default=None),
) -> TokenOut:
    email = datos.email.strip().lower()
    dominio = get_settings().dominio_permitido
    if dominio and not email.endswith(f"@{dominio}"):
        raise HTTPException(status_code=403, detail="Usa tu correo corporativo")

    autorizado = db.get(ColaboradorAutorizado, datos.matricula.strip().upper())
    if autorizado is None or autorizado.email.lower() != email:
        raise HTTPException(status_code=403, detail="Matrícula y correo no autorizados")

    existe = db.scalar(
        select(Usuario.id).where(
            (Usuario.matricula == autorizado.matricula) | (func.lower(Usuario.email) == email)
        )
    )
    if existe:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta para esta matrícula")

    usuario = Usuario(
        matricula=autorizado.matricula, email=email, password_hash=hashear_password(datos.password)
    )
    db.add(usuario)
    db.commit()
    return _abrir_sesion(db, usuario.id, "crear_cuenta", user_agent)


@router.post("/login", response_model=TokenOut)
def login(
    datos: LoginIn,
    db: Session = Depends(get_db),
    user_agent: str | None = Header(default=None),
) -> TokenOut:
    email = datos.email.strip().lower()
    usuario = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email))
    if usuario is None or not verificar_password(datos.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    return _abrir_sesion(db, usuario.id, "login", user_agent)


@router.post("/logout", status_code=204)
def logout(ctx: Contexto = Depends(contexto_actual), db: Session = Depends(get_db)) -> None:
    db.execute(
        update(Sesion).where(Sesion.id == ctx.sesion_id).values(fin=func.now(), motivo_fin="logout")
    )
    db.commit()
    registrar_evento(db, "logout", usuario_id=ctx.usuario.id, sesion_id=ctx.sesion_id)


@router.get("/perfil", response_model=PerfilOut)
def perfil(ctx: Contexto = Depends(contexto_actual), db: Session = Depends(get_db)) -> PerfilOut:
    autorizado = db.get(ColaboradorAutorizado, ctx.usuario.matricula)
    return PerfilOut(
        matricula=ctx.usuario.matricula,
        email=ctx.usuario.email,
        nombre=autorizado.nombre,
        nivel=autorizado.nivel,
        rol=autorizado.rol,
        tc_vigentes=tc_vigentes_aceptados(db, ctx.usuario.id),
        version_tc=get_settings().version_tc,
    )
