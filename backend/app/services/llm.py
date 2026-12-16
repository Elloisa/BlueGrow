"""Punto único de acceso a los modelos de lenguaje.

Regla del proyecto: ICA es el runtime obligatorio de los agentes.
- Si ICA está configurada (ICA_BASE_URL e ICA_API_KEY), siempre se usa ICA.
- Si no lo está y MODO_DEMO=true, se responde con textos simulados (solo desarrollo local).
- En cualquier otro caso se lanza ICANoDisponible: el sistema falla de forma explícita
  en lugar de cambiar de proveedor en silencio.

Los routers no llaman a este módulo directamente: usan services/agente.py, que además
registra cada llamada en la tabla de auditoría.
"""

from ..config import get_settings
from . import demo
from .ica_client import ICAClient, ICANoDisponible, RespuestaLLM, estimar_tokens


def generar(agente: str, mensajes: list[dict]) -> RespuestaLLM:
    ica = ICAClient()
    if ica.disponible():
        return ica.ejecutar_agente(agente, mensajes)

    if get_settings().modo_demo:
        texto = demo.responder(agente, mensajes)
        return RespuestaLLM(
            texto=texto,
            proveedor="demo",
            modelo="demo",
            tokens_entrada=estimar_tokens("".join(m["content"] for m in mensajes)),
            tokens_salida=estimar_tokens(texto),
            tokens_estimados=True,
        )

    raise ICANoDisponible("ICA no está configurada y el modo demo está desactivado")
