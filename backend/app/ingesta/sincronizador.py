"""Sincroniza la base de conocimiento con la fuente (SharePoint o carpeta local).

Solo procesa lo que cambió: compara la versión de cada archivo (eTag de SharePoint o hash
SHA-256) con la guardada. Los archivos eliminados de la fuente se desactivan y se borran
sus fragmentos. Cada ejecución queda registrada en sincronizaciones_conocimiento.
"""

import logging

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import DocumentoConocimiento, FragmentoRAG, SincronizacionConocimiento
from ..services import embeddings
from .extractores import extension, extraer
from .fragmentador import fragmentar
from .fuentes import ArchivoFuente, ErrorFuente, crear_fuente

log = logging.getLogger(__name__)


def texto_para_embedding(nombre_documento: str, ubicacion: str | None, texto: str) -> str:
    """Se antepone el documento y la ubicación para dar contexto al vector."""
    return f"{nombre_documento} - {ubicacion or ''}\n{texto}"


def sincronizar(db: Session, iniciado_por: int | None = None, fuente=None) -> SincronizacionConocimiento:
    s = get_settings()
    try:
        fuente = fuente or crear_fuente(s)
        origen = fuente.origen
        nombre_fuente = fuente.nombre
    except ErrorFuente as exc:
        origen, nombre_fuente, fuente = str(exc), s.fuente_conocimiento, None

    sync = SincronizacionConocimiento(fuente=nombre_fuente, origen=origen[:1000], iniciado_por=iniciado_por)
    db.add(sync)
    db.commit()

    if fuente is None:
        return _terminar(db, sync, "fallida", origen)

    try:
        archivos = fuente.listar()
    except Exception as exc:  # ErrorFuente, red, permisos, ruta inexistente
        log.exception("No se pudo listar la fuente")
        return _terminar(db, sync, "fallida", f"No se pudo listar la fuente: {exc}")

    existentes = {
        d.id_externo: d
        for d in db.scalars(select(DocumentoConocimiento).where(DocumentoConocimiento.fuente == nombre_fuente))
    }
    errores: list[str] = []
    # Contadores locales: un rollback por un archivo con error no debe borrar los ya sumados
    cuenta = {"nuevos": 0, "actualizados": 0, "sin_cambios": 0, "eliminados": 0, "fragmentos": 0}

    for archivo in archivos:
        doc = existentes.get(archivo.id_externo)
        if doc and doc.activo and doc.version_origen == archivo.version and not doc.error:
            cuenta["sin_cambios"] += 1
            continue
        try:
            cuenta["fragmentos"] += _procesar(db, fuente, nombre_fuente, archivo, doc)
            cuenta["nuevos" if doc is None else "actualizados"] += 1
        except Exception as exc:  # un archivo con error no detiene al resto
            db.rollback()
            errores.append(f"{archivo.ruta}: {exc}")
            _guardar_error(db, nombre_fuente, archivo, doc, str(exc))

    # Archivos que ya no están en la fuente, y documentos de otra fuente (por ejemplo, los
    # sintéticos locales al pasar a SharePoint): solo una fuente alimenta el RAG a la vez.
    vigentes = {a.id_externo for a in archivos}
    retirados = [d for i, d in existentes.items() if i not in vigentes and d.activo]
    retirados += db.scalars(
        select(DocumentoConocimiento).where(
            DocumentoConocimiento.fuente != nombre_fuente, DocumentoConocimiento.activo.is_(True)
        )
    ).all()
    for doc in retirados:
        db.execute(delete(FragmentoRAG).where(FragmentoRAG.documento_id == doc.id))
        doc.activo = False
        doc.num_fragmentos = 0
        cuenta["eliminados"] += 1

    sync.archivos_nuevos = cuenta["nuevos"]
    sync.archivos_actualizados = cuenta["actualizados"]
    sync.archivos_sin_cambios = cuenta["sin_cambios"]
    sync.archivos_eliminados = cuenta["eliminados"]
    sync.archivos_con_error = len(errores)
    sync.fragmentos_generados = cuenta["fragmentos"]
    db.commit()

    return _terminar(db, sync, "con_errores" if errores else "ok", "\n".join(errores) or None)


def _procesar(db: Session, fuente, nombre_fuente: str, archivo: ArchivoFuente, doc) -> int:
    s = get_settings()
    secciones = extraer(archivo.nombre, fuente.descargar(archivo))
    fragmentos = fragmentar(secciones, s.fragmento_tamano, s.fragmento_solape)
    vectores = embeddings.embeber(
        [texto_para_embedding(archivo.nombre, f.ubicacion, f.texto) for f in fragmentos]
    )

    if doc is None:
        doc = DocumentoConocimiento(fuente=nombre_fuente, id_externo=archivo.id_externo)
        db.add(doc)
    _actualizar_metadatos(doc, archivo)
    doc.activo, doc.error, doc.num_fragmentos = True, None, len(fragmentos)
    db.flush()

    db.execute(delete(FragmentoRAG).where(FragmentoRAG.documento_id == doc.id))
    modelo = s.embeddings_modelo if vectores else None
    for posicion, fragmento in enumerate(fragmentos):
        db.add(
            FragmentoRAG(
                documento_id=doc.id,
                posicion=posicion,
                ubicacion=fragmento.ubicacion[:200],
                texto=fragmento.texto,
                embedding=vectores[posicion] if vectores else None,
                modelo_embedding=modelo,
            )
        )
    db.commit()
    return len(fragmentos)


def _actualizar_metadatos(doc: DocumentoConocimiento, archivo: ArchivoFuente) -> None:
    doc.nombre = archivo.nombre[:300]
    doc.ruta = archivo.ruta[:1000]
    doc.url = archivo.url
    doc.tipo = extension(archivo.nombre).lstrip(".")[:10]
    doc.version_origen = archivo.version[:200]
    doc.modificado_en = archivo.modificado_en
    doc.sincronizado_en = func.now()


def _guardar_error(db: Session, nombre_fuente: str, archivo: ArchivoFuente, doc, error: str) -> None:
    """Deja el archivo visible en la pantalla de administración con el motivo del error."""
    if doc is None:
        doc = db.scalar(
            select(DocumentoConocimiento).where(
                DocumentoConocimiento.fuente == nombre_fuente,
                DocumentoConocimiento.id_externo == archivo.id_externo,
            )
        ) or DocumentoConocimiento(fuente=nombre_fuente, id_externo=archivo.id_externo)
        db.add(doc)
    _actualizar_metadatos(doc, archivo)
    db.flush()
    db.execute(delete(FragmentoRAG).where(FragmentoRAG.documento_id == doc.id))
    doc.activo, doc.num_fragmentos = False, 0
    doc.error = error[:2000]
    db.commit()


def _terminar(db: Session, sync: SincronizacionConocimiento, estado: str, detalle: str | None):
    sync.estado = estado
    sync.detalle = detalle
    sync.fin = func.now()
    db.commit()
    db.refresh(sync)
    return sync
