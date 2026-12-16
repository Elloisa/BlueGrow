"""Recuperación de contexto (RAG) híbrida sobre PostgreSQL.

Combina dos búsquedas sobre fragmentos_rag (solo de documentos activos):
1. Semántica: distancia coseno entre el embedding de la consulta y el de cada fragmento
   (pgvector, índice HNSW). Encuentra textos con el mismo significado aunque usen otras palabras.
2. Léxica: búsqueda de texto completo en español (tsvector, índice GIN). Encuentra
   coincidencias exactas de términos como nombres de niveles o competencias.

Los dos rankings se fusionan con Reciprocal Rank Fusion (RRF): puntaje = Σ 1 / (60 + posición).
Si los embeddings están desactivados o fallan, se usa solo la búsqueda léxica.
"""

import logging
import re
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import DocumentoConocimiento, FragmentoRAG
from . import embeddings

log = logging.getLogger(__name__)
_K_RRF = 60
_CANDIDATOS = 20

_LEXICA = text(
    """
    SELECT f.id
    FROM fragmentos_rag f
    JOIN documentos_conocimiento d ON d.id = f.documento_id AND d.activo
    WHERE f.busqueda @@ to_tsquery('spanish', :consulta)
    ORDER BY ts_rank(f.busqueda, to_tsquery('spanish', :consulta)) DESC
    LIMIT :n
    """
)


@dataclass
class FragmentoEncontrado:
    id: int
    texto: str
    documento: str
    ubicacion: str | None
    url: str | None
    puntaje: float


def _a_tsquery(consulta: str) -> str:
    """Convierte texto libre en 'palabra1 | palabra2 | ...' (coincidencia con cualquiera).

    Solo se conservan letras y números, así el texto del usuario no puede romper la sintaxis.
    """
    palabras = re.findall(r"[0-9a-záéíóúüñ]{3,}", consulta.lower())
    return " | ".join(dict.fromkeys(palabras))


def _semantica(db: Session, consulta: str) -> list[int]:
    try:
        vectores = embeddings.embeber([consulta])
    except embeddings.ErrorEmbeddings:
        log.warning("Embeddings no disponibles; se usa solo la búsqueda léxica", exc_info=True)
        return []
    if not vectores:
        return []
    stmt = (
        select(FragmentoRAG.id)
        .join(DocumentoConocimiento, DocumentoConocimiento.id == FragmentoRAG.documento_id)
        .where(DocumentoConocimiento.activo.is_(True), FragmentoRAG.embedding.is_not(None))
        .order_by(FragmentoRAG.embedding.cosine_distance(vectores[0]))
        .limit(_CANDIDATOS)
    )
    return list(db.scalars(stmt))


def _lexica(db: Session, consulta: str) -> list[int]:
    tsquery = _a_tsquery(consulta)
    if not tsquery:
        return []
    return list(db.scalars(_LEXICA, {"consulta": tsquery, "n": _CANDIDATOS}))


def fusionar(*rankings: list[int]) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: ordena los ids por la suma de 1/(60 + posición)."""
    puntajes: dict[int, float] = {}
    for ranking in rankings:
        for posicion, id_ in enumerate(ranking, start=1):
            puntajes[id_] = puntajes.get(id_, 0.0) + 1.0 / (_K_RRF + posicion)
    return sorted(puntajes.items(), key=lambda par: par[1], reverse=True)


def buscar(db: Session, consulta: str, k: int = 5) -> list[FragmentoEncontrado]:
    """Devuelve hasta k fragmentos relevantes con su documento de origen."""
    mejores = fusionar(_semantica(db, consulta), _lexica(db, consulta))[:k]
    if not mejores:
        return []
    filas = {
        f.id: (f, d)
        for f, d in db.execute(
            select(FragmentoRAG, DocumentoConocimiento)
            .join(DocumentoConocimiento, DocumentoConocimiento.id == FragmentoRAG.documento_id)
            .where(FragmentoRAG.id.in_([id_ for id_, _ in mejores]))
        ).all()
    }
    return [
        FragmentoEncontrado(
            id=id_,
            texto=filas[id_][0].texto,
            documento=filas[id_][1].nombre,
            ubicacion=filas[id_][0].ubicacion,
            url=filas[id_][1].url,
            puntaje=round(puntaje, 5),
        )
        for id_, puntaje in mejores
        if id_ in filas
    ]
