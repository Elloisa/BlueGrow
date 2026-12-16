"""Autenticación propia de la aplicación (sin proveedores externos).

- Las contraseñas se guardan como hash PBKDF2-SHA256 con sal aleatoria (biblioteca estándar).
- Al iniciar sesión se crea una fila en "sesiones" y se entrega un token JWT firmado con
  SECRET_KEY que incluye el id de usuario (sub) y el id de sesión (sid).
- El frontend envía el token en el encabezado "Authorization: Bearer <token>".
"""

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Header, HTTPException

from ..config import get_settings

_ITERACIONES = 600_000  # recomendación OWASP para PBKDF2-SHA256
_ALGORITMO_JWT = "HS256"


def hashear_password(password: str) -> str:
    """Devuelve 'pbkdf2_sha256$iteraciones$sal$hash' listo para guardar en la base."""
    sal = secrets.token_bytes(16)
    derivado = hashlib.pbkdf2_hmac("sha256", password.encode(), sal, _ITERACIONES)
    return "pbkdf2_sha256${}${}${}".format(
        _ITERACIONES,
        base64.b64encode(sal).decode(),
        base64.b64encode(derivado).decode(),
    )


def verificar_password(password: str, guardado: str) -> bool:
    try:
        _, iteraciones, sal_b64, hash_b64 = guardado.split("$")
        derivado = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), base64.b64decode(sal_b64), int(iteraciones)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(derivado, base64.b64decode(hash_b64))


def _clave() -> str:
    clave = get_settings().secret_key
    if len(clave) < 32:
        raise RuntimeError("SECRET_KEY no está configurada o tiene menos de 32 caracteres")
    return clave


def crear_token(usuario_id: int, sesion_id: uuid.UUID) -> str:
    ahora = datetime.now(timezone.utc)
    carga = {
        "sub": str(usuario_id),
        "sid": str(sesion_id),
        "iat": ahora,
        "exp": ahora + timedelta(hours=get_settings().duracion_sesion_horas),
    }
    return jwt.encode(carga, _clave(), algorithm=_ALGORITMO_JWT)


def leer_token(token: str) -> tuple[int, uuid.UUID]:
    """Devuelve (usuario_id, sesion_id). Lanza jwt.InvalidTokenError si no es válido."""
    carga = jwt.decode(token, _clave(), algorithms=[_ALGORITMO_JWT])
    return int(carga["sub"]), uuid.UUID(carga["sid"])


def credenciales_desde_header(authorization: str = Header(default="")) -> tuple[int, uuid.UUID]:
    """Dependencia de FastAPI: extrae y valida el token. Lanza 401 si falta o es inválido."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Falta el token de acceso")
    try:
        return leer_token(authorization.removeprefix("Bearer ").strip())
    except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="Sesión inválida o vencida") from exc
