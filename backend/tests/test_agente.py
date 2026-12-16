"""Pruebas del cliente de ICA, del cálculo de costo y de la fusión de rankings del RAG."""

from decimal import Decimal

import httpx
import pytest

from app.config import get_settings
from app.services.agente import calcular_costo
from app.services.ica_client import ICAClient, ICANoDisponible
from app.services.rag import fusionar


@pytest.fixture
def ica_configurada(monkeypatch):
    monkeypatch.setenv("ICA_BASE_URL", "https://ica.ejemplo/ica/v1")
    monkeypatch.setenv("ICA_API_KEY", "clave")
    monkeypatch.setenv("ICA_MODELO", "modelo-x")
    monkeypatch.setenv("ICA_RUTA_CHAT", "/chat/completions")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _cliente(respuesta: httpx.Response, capturado: dict | None = None) -> ICAClient:
    def manejar(req: httpx.Request) -> httpx.Response:
        if capturado is not None:
            capturado["url"] = str(req.url)
            capturado["auth"] = req.headers.get("Authorization")
            capturado["cuerpo"] = req.read()
        return respuesta

    return ICAClient(transporte=httpx.MockTransport(manejar))


def test_ica_formato_openai_con_uso_de_tokens(ica_configurada):
    capturado = {}
    cliente = _cliente(
        httpx.Response(200, json={
            "model": "modelo-x",
            "choices": [{"message": {"content": " Hola "}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30},
        }),
        capturado,
    )
    r = cliente.ejecutar_agente("agente_plan", [{"role": "user", "content": "hola"}])
    assert (r.texto, r.tokens_entrada, r.tokens_salida, r.tokens_estimados) == ("Hola", 120, 30, False)
    assert capturado["url"] == "https://ica.ejemplo/ica/v1/chat/completions"
    assert capturado["auth"] == "Bearer clave"
    assert b'"model":"modelo-x"' in capturado["cuerpo"].replace(b" ", b"")


def test_ica_formato_antiguo_estima_tokens(ica_configurada):
    cliente = _cliente(httpx.Response(200, json={"results": [{"generated_text": "abcd" * 10}]}))
    r = cliente.ejecutar_agente("x", [{"role": "user", "content": "a" * 400}])
    assert r.tokens_estimados and r.tokens_entrada == 100 and r.tokens_salida == 10


def test_ica_error_http_se_convierte_en_no_disponible(ica_configurada):
    with pytest.raises(ICANoDisponible):
        _cliente(httpx.Response(500)).ejecutar_agente("x", [{"role": "user", "content": "a"}])


def test_costo_con_tarifa_configurada(monkeypatch):
    monkeypatch.setenv("COSTO_ENTRADA_USD_1M", "3")
    monkeypatch.setenv("COSTO_SALIDA_USD_1M", "15")
    get_settings.cache_clear()
    # 1000 * 3/1M + 500 * 15/1M = 0.003 + 0.0075
    assert calcular_costo(1000, 500) == Decimal("0.0105")
    get_settings.cache_clear()


def test_rrf_premia_lo_que_aparece_en_ambos_rankings():
    resultado = [id_ for id_, _ in fusionar([1, 2, 3], [3, 4])]
    assert resultado[0] == 3
    assert set(resultado) == {1, 2, 3, 4}
