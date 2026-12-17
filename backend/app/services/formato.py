"""Lectura tolerante del JSON que devuelven los agentes.

Los modelos de ICA a veces envuelven el JSON en un bloque de código o agregan una frase
antes. leer_json() extrae el primer objeto JSON del texto o devuelve None.
"""

import json


def leer_json(texto: str) -> dict | None:
    texto = (texto or "").strip()
    try:
        valor = json.loads(texto)
        return valor if isinstance(valor, dict) else None
    except json.JSONDecodeError:
        pass
    inicio = texto.find("{")
    if inicio < 0:
        return None
    try:
        valor, _ = json.JSONDecoder().raw_decode(texto, inicio)
    except json.JSONDecodeError:
        return None
    return valor if isinstance(valor, dict) else None
