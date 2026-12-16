"""Pruebas de contraseñas y tokens de sesión. No necesitan base de datos."""

import uuid

import jwt
import pytest

from app.config import get_settings
from app.services.auth import crear_token, hashear_password, leer_token, verificar_password


@pytest.fixture(autouse=True)
def clave_de_prueba(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_password_correcta_se_verifica():
    guardado = hashear_password("clave-segura-123")
    assert verificar_password("clave-segura-123", guardado)


def test_password_incorrecta_se_rechaza():
    guardado = hashear_password("clave-segura-123")
    assert not verificar_password("otra-clave", guardado)


def test_mismo_password_produce_hash_distinto_por_la_sal():
    assert hashear_password("abc12345") != hashear_password("abc12345")


def test_hash_malformado_no_lanza_error():
    assert not verificar_password("x", "no-es-un-hash")


def test_token_ida_y_vuelta():
    sid = uuid.uuid4()
    assert leer_token(crear_token(42, sid)) == (42, sid)


def test_token_alterado_se_rechaza():
    token = crear_token(42, uuid.uuid4())
    with pytest.raises(jwt.InvalidTokenError):
        leer_token(token[:-2] + ("A" if token[-1] != "A" else "B") + token[-1])


def test_sin_secret_key_falla_de_forma_explicita(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        crear_token(1, uuid.uuid4())
