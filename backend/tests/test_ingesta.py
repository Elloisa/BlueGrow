"""Pruebas de extracción de texto, fragmentación y lectura de fuentes. No necesitan base de datos.

Cada prueba crea sus propios archivos de ejemplo en una carpeta temporal, así no dependen
de lo que haya en base_conocimiento_demo/ (esa carpeta la actualiza el equipo).
"""

import pytest
import httpx
from docx import Document
from fpdf import FPDF
from openpyxl import Workbook
from pptx import Presentation

from app.config import Settings
from app.ingesta.extractores import FormatoNoSoportado, Seccion, extraer
from app.ingesta.fragmentador import fragmentar
from app.ingesta.fuentes import ErrorFuente, FuenteLocal, FuenteSharePoint


@pytest.fixture
def carpeta(tmp_path):
    """Un archivo de cada formato soportado, con contenido ficticio."""
    doc = Document()
    doc.add_heading("Excelencia", level=1)
    doc.add_paragraph("Cumple con los compromisos acordados.")
    doc.add_heading("Liderazgo", level=1)
    doc.add_paragraph("En la categoría Consultor Senior lidera un frente de 3 a 5 personas.")
    doc.save(tmp_path / "Diccionario.docx")

    ppt = Presentation()
    for titulo in ("Path de carrera", "Ruta ascendente: de Consultor a Consultor Senior"):
        diapositiva = ppt.slides.add_slide(ppt.slide_layouts[1])
        diapositiva.shapes.title.text = titulo
    ppt.save(tmp_path / "Path.pptx")

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Niveles"
    hoja.append(["Nivel", "Años de experiencia"])
    hoja.append(["Consultor Senior", "4 a 7"])
    libro.save(tmp_path / "Matriz.xlsx")

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="Rango A: supera las expectativas.")
    pdf.output(str(tmp_path / "Politica.pdf"))
    return tmp_path


def _leer(carpeta, nombre: str) -> list[Seccion]:
    return extraer(nombre, (carpeta / nombre).read_bytes())


def test_word_se_divide_por_titulos(carpeta):
    secciones = _leer(carpeta, "Diccionario.docx")
    titulos = [s.ubicacion for s in secciones]
    assert "Liderazgo" in titulos
    assert any("Consultor Senior" in s.texto for s in secciones if s.ubicacion == "Liderazgo")


def test_powerpoint_una_seccion_por_diapositiva(carpeta):
    secciones = _leer(carpeta, "Path.pptx")
    assert secciones[1].ubicacion == "Diapositiva 2"
    assert "Ruta ascendente" in secciones[1].texto


def test_excel_convierte_filas_en_pares_encabezado_valor(carpeta):
    secciones = _leer(carpeta, "Matriz.xlsx")
    niveles = next(s for s in secciones if s.ubicacion == "Hoja Niveles")
    assert "Nivel: Consultor Senior; Años de experiencia: 4 a 7" in niveles.texto


def test_pdf_una_seccion_por_pagina(carpeta):
    secciones = _leer(carpeta, "Politica.pdf")
    assert secciones[0].ubicacion == "Página 1"
    assert "Rango A" in secciones[0].texto


def test_formato_antiguo_se_rechaza_con_mensaje_claro():
    with pytest.raises(FormatoNoSoportado, match=r"\.pptx"):
        extraer("presentacion.ppt", b"x")


def test_fragmentos_respetan_tamano_y_solapan():
    texto = "\n".join(f"Párrafo {i} con algo de texto para completar el tamaño." for i in range(60))
    fragmentos = fragmentar([Seccion("Página 1", texto)], tamano=300, solape=60)
    assert len(fragmentos) > 1
    assert all(len(f.texto) <= 300 for f in fragmentos)
    # El inicio de cada fragmento repite el final del anterior
    assert fragmentos[1].texto.split("\n")[0] in fragmentos[0].texto


def test_parrafo_gigante_se_corta_por_palabras():
    fragmentos = fragmentar([Seccion("x", "palabra " * 500)], tamano=200, solape=20)
    assert all(len(f.texto) <= 200 for f in fragmentos)


def test_fuente_local_lista_los_cuatro_formatos(carpeta):
    archivos = FuenteLocal(str(carpeta)).listar()
    assert {a.nombre.rsplit(".", 1)[1] for a in archivos} >= {"docx", "pptx", "xlsx", "pdf"}
    assert all(len(a.version) == 64 for a in archivos)  # hash SHA-256


def test_sharepoint_sin_credenciales_falla_de_forma_explicita():
    with pytest.raises(ErrorFuente, match="SHAREPOINT_CLIENT_SECRET"):
        FuenteSharePoint(Settings(sharepoint_tenant_id="t", sharepoint_client_id="c"))


def test_sharepoint_lista_y_descarga_con_graph_simulado():
    """Simula Microsoft Graph: token, sitio, bibliotecas, carpeta con subcarpeta y descarga."""

    def responder(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "login.microsoftonline.com" in url:
            return httpx.Response(200, json={"access_token": "tok"})
        assert req.headers["Authorization"] == "Bearer tok"
        if url.endswith("/sites/contoso.sharepoint.com:/sites/BlueGrow-Demo"):
            return httpx.Response(200, json={"id": "sitio1"})
        if url.endswith("/sites/sitio1/drives"):
            return httpx.Response(200, json={"value": [{"id": "drv", "name": "Documentos"}]})
        if "/root:/BaseConocimiento/PlanCarrera:/children" in url:
            return httpx.Response(200, json={"value": [
                {"id": "f1", "name": "Politica.pdf", "eTag": "e1", "file": {},
                 "lastModifiedDateTime": "2026-12-01T10:00:00Z", "webUrl": "https://x/Politica.pdf"},
                {"id": "dir", "name": "Anexos", "folder": {}},
                {"id": "f2", "name": "imagen.png", "file": {}},
            ]})
        if "/items/dir/children" in url:
            return httpx.Response(200, json={"value": [
                {"id": "f3", "name": "Matriz.xlsx", "eTag": "e3", "file": {}},
            ]})
        if url.endswith("/items/f1/content"):
            return httpx.Response(200, content=b"%PDF-contenido")
        return httpx.Response(404)

    s = Settings(sharepoint_tenant_id="t", sharepoint_client_id="c", sharepoint_client_secret="s")
    fuente = FuenteSharePoint(s, transporte=httpx.MockTransport(responder))
    archivos = fuente.listar()

    assert sorted(a.ruta for a in archivos) == [
        "BaseConocimiento/PlanCarrera/Anexos/Matriz.xlsx",
        "BaseConocimiento/PlanCarrera/Politica.pdf",
    ]  # la imagen se ignora y la subcarpeta se recorre
    pdf = next(a for a in archivos if a.nombre == "Politica.pdf")
    assert pdf.version == "e1" and pdf.url == "https://x/Politica.pdf"
    assert fuente.descargar(pdf) == b"%PDF-contenido"
