"""Extracción de texto de PDF, Word, PowerPoint y Excel.

Cada extractor devuelve una lista de Seccion (ubicación + texto) respetando la estructura
del documento: una sección por página (PDF), por título (Word), por diapositiva (PowerPoint)
o por hoja (Excel). Así cada fragmento puede citar de dónde salió.

Limitaciones conocidas (ver README):
- PDF escaneados (imágenes) no tienen texto: requieren OCR (propuesta: Docling de IBM).
- Formatos antiguos .doc, .ppt y .xls no se leen: guardarlos como .docx, .pptx o .xlsx.
"""

import io
from dataclasses import dataclass
from pathlib import PurePosixPath

EXTENSIONES_SOPORTADAS = {".pdf", ".docx", ".pptx", ".xlsx"}
EXTENSIONES_ANTIGUAS = {".doc", ".ppt", ".xls"}


class FormatoNoSoportado(ValueError):
    """El archivo no se puede procesar (formato antiguo o desconocido)."""


@dataclass
class Seccion:
    ubicacion: str
    texto: str


def extension(nombre: str) -> str:
    return PurePosixPath(nombre).suffix.lower()


def extraer(nombre: str, contenido: bytes) -> list[Seccion]:
    """Devuelve las secciones con texto del archivo. Lanza FormatoNoSoportado si no aplica."""
    ext = extension(nombre)
    if ext in EXTENSIONES_ANTIGUAS:
        raise FormatoNoSoportado(
            f"Formato antiguo {ext}: guarda el archivo como {ext}x y vuelve a subirlo"
        )
    extractores = {".pdf": _pdf, ".docx": _word, ".pptx": _powerpoint, ".xlsx": _excel}
    if ext not in extractores:
        raise FormatoNoSoportado(f"Extensión no soportada: {ext or 'sin extensión'}")
    secciones = [s for s in extractores[ext](contenido) if s.texto.strip()]
    if not secciones:
        raise FormatoNoSoportado("El archivo no contiene texto extraíble (¿PDF escaneado?)")
    return secciones


def _pdf(contenido: bytes) -> list[Seccion]:
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(contenido))
    return [
        Seccion(f"Página {n}", (pagina.extract_text() or "").strip())
        for n, pagina in enumerate(lector.pages, start=1)
    ]


def _word(contenido: bytes) -> list[Seccion]:
    from docx import Document

    doc = Document(io.BytesIO(contenido))
    secciones: list[Seccion] = []
    titulo, lineas = "Inicio", []

    for parrafo in doc.paragraphs:
        texto = parrafo.text.strip()
        if not texto:
            continue
        estilo = (parrafo.style.name or "").lower() if parrafo.style is not None else ""
        if estilo.startswith(("heading", "título", "titulo", "title")):
            if lineas:
                secciones.append(Seccion(titulo, "\n".join(lineas)))
            titulo, lineas = texto[:200], [texto]
        else:
            lineas.append(texto)
    if lineas:
        secciones.append(Seccion(titulo, "\n".join(lineas)))

    # Las tablas se convierten en filas "encabezado: valor"
    for n, tabla in enumerate(doc.tables, start=1):
        filas = [[c.text.strip() for c in fila.cells] for fila in tabla.rows]
        secciones.append(Seccion(f"Tabla {n}", _filas_a_texto(filas)))
    return secciones


def _powerpoint(contenido: bytes) -> list[Seccion]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(contenido))
    secciones = []
    for n, slide in enumerate(prs.slides, start=1):
        lineas = []
        for forma in slide.shapes:
            if forma.has_text_frame:
                lineas.extend(p.text.strip() for p in forma.text_frame.paragraphs if p.text.strip())
            if getattr(forma, "has_table", False) and forma.has_table:
                filas = [[c.text.strip() for c in fila.cells] for fila in forma.table.rows]
                lineas.append(_filas_a_texto(filas))
        if slide.has_notes_slide:
            notas = slide.notes_slide.notes_text_frame.text.strip()
            if notas:
                lineas.append(f"Notas: {notas}")
        secciones.append(Seccion(f"Diapositiva {n}", "\n".join(lineas)))
    return secciones


def _excel(contenido: bytes) -> list[Seccion]:
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    secciones = []
    for hoja in libro.worksheets:
        filas = [
            ["" if v is None else str(v).strip() for v in fila]
            for fila in hoja.iter_rows(values_only=True)
        ]
        secciones.append(Seccion(f"Hoja {hoja.title}", _filas_a_texto(filas)))
    libro.close()
    return secciones


def _filas_a_texto(filas: list[list[str]]) -> str:
    """Convierte una tabla en líneas legibles para el modelo.

    La primera fila con 2 o más celdas con valor se toma como encabezado. Cada fila
    siguiente se escribe como "Encabezado: valor; Encabezado: valor". Las filas previas
    al encabezado (títulos, avisos) se conservan como texto.
    """
    filas = [f for f in filas if any(c for c in f)]
    lineas, encabezado = [], None
    for fila in filas:
        valores = [c for c in fila if c]
        if encabezado is None:
            if len(valores) >= 2:
                encabezado = fila
            else:
                lineas.append(" ".join(valores))
            continue
        pares = [
            f"{encabezado[i] if i < len(encabezado) and encabezado[i] else f'Columna {i + 1}'}: {valor}"
            for i, valor in enumerate(fila)
            if valor
        ]
        lineas.append("; ".join(pares))
    return "\n".join(lineas)
