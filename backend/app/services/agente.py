"""Ejecución auditada de los agentes.

Toda llamada a un agente pasa por ejecutar(). Esta función:
1. Llama al modelo (ICA o modo demo) y mide la latencia.
2. Calcula tokens y costo.
3. Guarda la interacción completa en interacciones_agente (log de auditoría inmutable):
   prompt, respuesta, fragmentos RAG usados, versión del prompt, estado y errores.
"""

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import InteraccionAgente
from . import llm
from .ica_client import ICAClient, ICANoDisponible


@dataclass
class ResultadoAgente:
    texto: str
    interaccion_id: int
    valido: bool


def calcular_costo(tokens_entrada: int, tokens_salida: int) -> Decimal:
    """Costo en USD según la tarifa configurada (COSTO_ENTRADA/SALIDA_USD_1M)."""
    s = get_settings()
    costo = (tokens_entrada * s.costo_entrada_usd_1m + tokens_salida * s.costo_salida_usd_1m) / 1_000_000
    return Decimal(str(round(costo, 6)))


def ejecutar(
    db: Session,
    *,
    usuario_id: int,
    sesion_id: uuid.UUID | None,
    agente: str,
    operacion: str,
    mensajes: list[dict],
    fragmentos_usados: list[int] | None = None,
    validar: Callable[[str], str | None] | None = None,
) -> ResultadoAgente:
    """Ejecuta el agente y registra la interacción.

    Args:
        validar: función opcional que recibe el texto y devuelve un mensaje de error si la
            respuesta no es válida (por ejemplo, JSON mal formado). Se registra como
            "respuesta_invalida" y el llamador decide qué hacer.

    Lanza ICANoDisponible si el modelo falla; la interacción queda registrada como "error".
    """
    settings = get_settings()
    registro = InteraccionAgente(
        sesion_id=sesion_id,
        usuario_id=usuario_id,
        agente=agente,
        operacion=operacion,
        version_prompt=settings.version_prompts,
        mensajes_entrada=mensajes,
        fragmentos_usados=fragmentos_usados or [],
    )
    inicio = time.perf_counter()
    try:
        respuesta = llm.generar(agente, mensajes)
    except ICANoDisponible as exc:
        registro.proveedor = "ica" if ICAClient().disponible() else "demo"
        registro.estado = "error"
        registro.detalle_error = str(exc)[:2000]
        registro.latencia_ms = int((time.perf_counter() - inicio) * 1000)
        db.add(registro)
        db.commit()
        raise

    registro.latencia_ms = int((time.perf_counter() - inicio) * 1000)
    registro.proveedor = respuesta.proveedor
    registro.modelo = respuesta.modelo
    registro.respuesta = respuesta.texto
    registro.tokens_entrada = respuesta.tokens_entrada
    registro.tokens_salida = respuesta.tokens_salida
    registro.tokens_estimados = respuesta.tokens_estimados
    registro.costo_usd = calcular_costo(respuesta.tokens_entrada, respuesta.tokens_salida)

    error_validacion = validar(respuesta.texto) if validar else None
    registro.estado = "respuesta_invalida" if error_validacion else "ok"
    registro.detalle_error = error_validacion

    db.add(registro)
    db.commit()
    return ResultadoAgente(
        texto=respuesta.texto, interaccion_id=registro.id, valido=error_validacion is None
    )
