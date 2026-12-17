"""Cliente de ICA (IBM Consulting Advantage).

ICA es OBLIGATORIA para ejecutar los agentes del proyecto y este módulo es el único punto
del código que habla con ella.

Contrato verificado el 16/12/2026 contra la documentación de ICA (Developer APIs):
- POST {ICA_BASE_URL}/chat/completions con "Authorization: Bearer <clave>".
- ICA_BASE_URL = https://api.servicesessentials.ibm.com/v1/chat-models
- Clave: ICA UI → Settings → API Keys → ICA APIs.
- Modelo probado: advantage_assist.advantage-assist.

Particularidad observada: aunque se pida "stream": false, ICA puede devolver dentro de
choices[0].message.content el flujo completo en formato SSE ("data: {chunk}data: {chunk}…").
_unir_flujo() reconstruye el texto y toma el consumo de tokens del último fragmento.
TODO: confirmar la tarifa interna y la ruta de embeddings.
"""

import json
from dataclasses import dataclass

import httpx

from ..config import get_settings


class ICANoDisponible(RuntimeError):
    """Se lanza cuando ICA no está configurada o no responde."""


@dataclass
class RespuestaLLM:
    texto: str
    proveedor: str  # "ica" o "demo"
    modelo: str | None
    tokens_entrada: int
    tokens_salida: int
    tokens_estimados: bool  # True si el proveedor no informó el consumo


def _unir_flujo(contenido: str) -> tuple[str, dict]:
    """Si el contenido es un flujo SSE ("data: {...}data: {...}"), devuelve (texto, usage).

    Si no lo es, devuelve el contenido tal cual y un usage vacío.
    """
    if not contenido.lstrip().startswith("data:"):
        return contenido, {}
    decodificador = json.JSONDecoder()
    partes: list[str] = []
    uso: dict = {}
    i = 0
    while True:
        i = contenido.find("data:", i)
        if i < 0:
            break
        j = i + len("data:")
        while j < len(contenido) and contenido[j].isspace():
            j += 1
        if contenido.startswith("[DONE]", j):
            break
        try:
            fragmento, fin = decodificador.raw_decode(contenido, j)
        except json.JSONDecodeError:
            i = j
            continue
        i = fin
        for opcion in fragmento.get("choices") or []:
            texto = (opcion.get("delta") or {}).get("content")
            if texto:
                partes.append(texto)
        if fragmento.get("usage"):
            uso = fragmento["usage"]
    return "".join(partes), uso


def estimar_tokens(texto: str) -> int:
    """Aproximación usada cuando el proveedor no devuelve "usage": 1 token ≈ 4 caracteres."""
    return max(1, (len(texto) + 3) // 4)


class ICAClient:
    def __init__(self, transporte: httpx.BaseTransport | None = None) -> None:
        settings = get_settings()
        self._base_url = settings.ica_base_url.rstrip("/")
        self._api_key = settings.ica_api_key
        self._ruta = settings.ica_ruta_chat
        self._settings = settings
        self._transporte = transporte  # permite simular ICA en las pruebas

    def disponible(self) -> bool:
        """True si la URL y la clave están configuradas."""
        return bool(self._base_url and self._api_key)

    def _post(self, ruta: str, cuerpo: dict) -> dict:
        if not self.disponible():
            raise ICANoDisponible("ICA no está configurada (ICA_BASE_URL o ICA_API_KEY vacías)")
        try:
            with httpx.Client(transport=self._transporte, timeout=self._settings.ica_timeout_segundos) as cliente:
                respuesta = cliente.post(
                    f"{self._base_url}{ruta}",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json=cuerpo,
                )
                respuesta.raise_for_status()
                return respuesta.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ICANoDisponible(f"Error al llamar a ICA: {exc}") from exc

    def ejecutar_agente(self, agente: str, mensajes: list[dict]) -> RespuestaLLM:
        """Ejecuta un agente con una lista de mensajes {"role", "content"} y devuelve su respuesta.

        El nombre del agente se envía en el campo "user" para trazabilidad en ICA.
        TODO: si ICA expone asistentes con ID propio, enviar aquí ese identificador.
        """
        cuerpo = {
            "model": self._settings.ica_modelo,
            "messages": mensajes,
            "stream": False,
            "temperature": self._settings.ica_temperatura,
            "max_tokens": self._settings.ica_max_tokens,
            "user": agente,
        }
        datos = self._post(self._ruta, cuerpo)

        # Formato OpenAI: {"choices": [{"message": {"content": "..."}}], "usage": {...}}
        uso_flujo: dict = {}
        if datos.get("choices"):
            texto = datos["choices"][0].get("message", {}).get("content") or ""
            texto, uso_flujo = _unir_flujo(texto)
            texto = texto.strip()
        # Formato anterior de IBM: {"results": [{"generated_text": "..."}]}
        elif datos.get("results"):
            texto = (datos["results"][0].get("generated_text") or "").strip()
        else:
            raise ICANoDisponible("Respuesta de ICA con un formato no reconocido")

        uso = datos.get("usage") or uso_flujo
        entrada = uso.get("prompt_tokens")
        salida = uso.get("completion_tokens")
        estimados = entrada is None or salida is None
        if estimados:
            entrada = estimar_tokens("".join(m["content"] for m in mensajes))
            salida = estimar_tokens(texto)
        return RespuestaLLM(
            texto=texto,
            proveedor="ica",
            modelo=datos.get("model") or self._settings.ica_modelo or None,
            tokens_entrada=int(entrada),
            tokens_salida=int(salida),
            tokens_estimados=estimados,
        )

    def embeber(self, textos: list[str]) -> list[list[float]]:
        """Embeddings con el endpoint /embeddings (formato OpenAI). TODO: confirmar con IBM."""
        datos = self._post("/embeddings", {"model": self._settings.embeddings_modelo, "input": textos})
        return [item["embedding"] for item in sorted(datos["data"], key=lambda d: d["index"])]
