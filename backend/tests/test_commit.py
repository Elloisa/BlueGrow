"""Pruebas de Commit: respuesta en flujo de ICA, validación del agente, modo demo y juego."""

import json
from datetime import date

import httpx

from app.routers.commit import _validar_commit
from app.services import demo
from app.services.formato import leer_json
from app.services.ica_client import ICAClient, _unir_flujo
from app.services.juego import calcular_juego

# Respuesta real de ICA (16/12/2026) recortada: el texto llega como flujo SSE dentro de content.
FLUJO = (
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":""}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Sí"}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":","}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":" estoy"}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":" funcionando"}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"."}}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}'
    'data: {"id":"c1","object":"chat.completion.chunk","choices":[{"index":0,"delta":{}}],'
    '"usage":{"completion_tokens":8,"prompt_tokens":302,"total_tokens":310}}'
)


def test_unir_flujo_reconstruye_texto_y_tokens():
    texto, uso = _unir_flujo(FLUJO)
    assert texto == "Sí, estoy funcionando."
    assert uso["prompt_tokens"] == 302 and uso["completion_tokens"] == 8


def test_unir_flujo_deja_igual_un_texto_normal():
    assert _unir_flujo("Hola") == ("Hola", {})


def test_cliente_ica_con_respuesta_en_flujo(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("ICA_BASE_URL", "https://api.servicesessentials.ibm.com/v1/chat-models")
    monkeypatch.setenv("ICA_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("ICA_MODELO", "advantage_assist.advantage-assist")
    get_settings.cache_clear()
    capturado = {}

    def manejar(req: httpx.Request) -> httpx.Response:
        capturado["url"] = str(req.url)
        capturado["cuerpo"] = json.loads(req.read())
        return httpx.Response(200, json={
            "model": "advantage_assist.advantage-assist",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": FLUJO}}],
        })

    try:
        r = ICAClient(transporte=httpx.MockTransport(manejar)).ejecutar_agente(
            "agente_commit", [{"role": "user", "content": "hola"}]
        )
    finally:
        get_settings.cache_clear()
    assert capturado["url"] == "https://api.servicesessentials.ibm.com/v1/chat-models/chat/completions"
    assert capturado["cuerpo"]["stream"] is False
    assert r.texto == "Sí, estoy funcionando."
    assert (r.tokens_entrada, r.tokens_salida, r.tokens_estimados) == (302, 8, False)


def test_leer_json_tolera_bloque_de_codigo():
    assert leer_json('Aquí va:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert leer_json("sin json") is None


def test_validar_commit():
    ok = '{"evidencias":[{"competencia":"liderazgo","resumen":"Guié a un compañero nuevo."}],"respuesta":"Bien"}'
    assert _validar_commit(ok) is None
    assert _validar_commit('{"evidencias":[{"competencia":"magia","resumen":"x"}]}') is not None
    assert _validar_commit('{"evidencias":[{"competencia":"liderazgo","resumen":" "}]}') is not None
    assert _validar_commit("no es json") is not None


def test_demo_commit_clasifica_y_es_valido():
    mensajes = [{"role": "user", "content": json.dumps(
        {"semana": "Guié a un compañero nuevo durante el sprint. Presenté el avance al cliente."}
    )}]
    texto = demo.responder("agente_commit", mensajes)
    assert _validar_commit(texto) is None
    codigos = [e["competencia"] for e in json.loads(texto)["evidencias"]]
    assert codigos == ["liderazgo", "comunicacion"]


def test_juego_con_codigos_de_competencia():
    hoy = date(2026, 12, 16)
    evid = [(date(2026, 12, 2), "liderazgo"), (date(2026, 12, 9), "liderazgo"), (date(2026, 12, 15), "liderazgo")]
    j = calcular_juego(evid, hoy)
    assert j["racha"] == 3 and j["commits"] == 3 and j["xp"] == 80
    assert j["competencias"] == [{"nombre": "liderazgo", "evidencias": 3, "completa": True}]
