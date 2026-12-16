"""Embeddings para el RAG.

Proveedores (EMBEDDINGS_PROVEEDOR):
- "local"   (por defecto): modelo multilingüe paraphrase-multilingual-MiniLM-L12-v2 ejecutado
            con fastembed (ONNX, CPU). 384 dimensiones, ~220 MB, sin GPU ni servicios externos.
            Se descarga una vez desde Hugging Face y queda en EMBEDDINGS_CACHE.
- "ica"     : endpoint /embeddings de ICA (pendiente de confirmar con IBM).
- "ninguno" : sin embeddings; el RAG usa solo la búsqueda de texto completo.

Los vectores se guardan en PostgreSQL (columna vector(384) de fragmentos_rag, pgvector).
"""

from functools import lru_cache

from ..config import get_settings
from .ica_client import ICAClient


class ErrorEmbeddings(RuntimeError):
    pass


@lru_cache
def _modelo_local():
    from fastembed import TextEmbedding

    s = get_settings()
    return TextEmbedding(model_name=s.embeddings_modelo, cache_dir=s.embeddings_cache or None)


def activo() -> bool:
    return get_settings().embeddings_proveedor in ("local", "ica")


def embeber(textos: list[str]) -> list[list[float]] | None:
    """Vectores de los textos, o None si los embeddings están desactivados."""
    s = get_settings()
    if not textos or s.embeddings_proveedor == "ninguno":
        return None
    try:
        if s.embeddings_proveedor == "local":
            vectores = [v.tolist() for v in _modelo_local().embed(textos, batch_size=32)]
        elif s.embeddings_proveedor == "ica":
            vectores = ICAClient().embeber(textos)
        else:
            raise ErrorEmbeddings(f"EMBEDDINGS_PROVEEDOR no válido: {s.embeddings_proveedor}")
    except ErrorEmbeddings:
        raise
    except Exception as exc:  # descarga del modelo, red, ICA…
        raise ErrorEmbeddings(f"No se pudieron calcular los embeddings: {exc}") from exc

    if any(len(v) != s.embeddings_dimension for v in vectores):
        raise ErrorEmbeddings(
            f"El modelo devolvió vectores de {len(vectores[0])} dimensiones y la base espera "
            f"{s.embeddings_dimension}. Ajusta EMBEDDINGS_DIMENSION y la columna vector()."
        )
    return vectores
