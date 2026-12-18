"""Pruebas de extracción de texto, fragmentación y lectura de fuentes. No necesitan base de datos.

Cada prueba crea sus propios archivos de ejemplo en una carpeta temporal, así no dependen
de lo que haya en base_conocimiento_demo/ (esa carpeta la actualiza el equipo).
"""

import json
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from docx import Document
from fpdf import FPDF
from openpyxl import Workbook
from pptx import Presentation

from app.config import Settings
from app.ingesta.extractores import FormatoNoSoportado, Seccion, extraer
from app.ingesta.fragmentador import fragmentar
from app.ingesta.fuentes import ErrorFuente, FuenteDrive, FuenteLocal, crear_fuente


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


# --- Google Drive ---

CARPETA_DRIVE = "application/vnd.google-apps.folder"
CORREO = "bluegrow@proyecto.iam.gserviceaccount.com"


@pytest.fixture(scope="module")
def clave():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def ajustes(clave):
    pem = clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    return Settings(
        drive_carpeta="https://drive.google.com/drive/folders/raiz?usp=drive_link",
        google_credenciales=json.dumps({"client_email": CORREO, "private_key": pem}),
    )


def test_drive_sin_configurar_falla_de_forma_explicita():
    with pytest.raises(ErrorFuente, match="DRIVE_CARPETA"):
        FuenteDrive(Settings(drive_carpeta="", google_credenciales="{}"))
    with pytest.raises(ErrorFuente, match="GOOGLE_CREDENCIALES"):
        FuenteDrive(Settings(drive_carpeta="x", google_credenciales=""))


def test_drive_credenciales_invalidas_no_muestran_el_secreto():
    with pytest.raises(ErrorFuente) as error:
        FuenteDrive(Settings(drive_carpeta="x", google_credenciales='{"private_key": "SECRETO"}'))
    assert "SECRETO" not in str(error.value)


def test_sharepoint_ya_no_es_una_fuente():
    with pytest.raises(ErrorFuente, match="drive o local"):
        crear_fuente(Settings(fuente_conocimiento="sharepoint"))


def test_drive_lista_y_descarga_con_api_simulada(ajustes, clave):
    """Simula Drive: token firmado, paginación, subcarpeta, archivo nativo de Google y descarga."""

    def responder(req: httpx.Request) -> httpx.Response:
        ruta, q = req.url.path, req.url.params
        if req.url.host == "oauth2.googleapis.com":
            firma = parse_qs(req.content.decode())["assertion"][0]
            datos = jwt.decode(firma, clave.public_key(), algorithms=["RS256"], audience=str(req.url))
            assert datos["iss"] == CORREO and datos["scope"].endswith("drive.readonly")
            return httpx.Response(200, json={"access_token": "tok"})
        assert req.headers["Authorization"] == "Bearer tok"
        assert q["supportsAllDrives"] == "true"
        if ruta == "/drive/v3/files/raiz":
            return httpx.Response(200, json={"id": "raiz", "mimeType": CARPETA_DRIVE, "trashed": False})
        if ruta == "/drive/v3/files" and "'raiz' in parents" in q["q"]:
            if "pageToken" not in q:
                return httpx.Response(200, json={"nextPageToken": "p2", "files": [
                    {"id": "f1", "name": "Politica.pdf", "mimeType": "application/pdf", "md5Checksum": "m1",
                     "modifiedTime": "2026-12-01T10:00:00.000Z", "webViewLink": "https://x/f1"},
                    {"id": "dir", "name": "Anexos", "mimeType": CARPETA_DRIVE},
                ]})
            return httpx.Response(200, json={"files": [
                {"id": "f2", "name": "imagen.png", "mimeType": "image/png"},
                {"id": "f4", "name": "Guía", "mimeType": "application/vnd.google-apps.document",
                 "modifiedTime": "2026-12-02T10:00:00.000Z"},
            ]})
        if ruta == "/drive/v3/files" and "'dir' in parents" in q["q"]:
            return httpx.Response(200, json={"files": [
                {"id": "f3", "name": "Matriz.xlsx", "mimeType": "application/x", "md5Checksum": "m3"},
            ]})
        if ruta == "/drive/v3/files/f1" and q["alt"] == "media":
            return httpx.Response(200, content=b"%PDF-contenido")
        if ruta == "/drive/v3/files/f4/export" and q["mimeType"].endswith("wordprocessingml.document"):
            return httpx.Response(200, content=b"docx")
        return httpx.Response(404)

    fuente = FuenteDrive(ajustes, transporte=httpx.MockTransport(responder))
    assert fuente.origen == "https://drive.google.com/drive/folders/raiz"
    archivos = {a.ruta: a for a in fuente.listar()}

    # La imagen se ignora, la subcarpeta se recorre y el documento de Google se exporta a Word
    assert sorted(archivos) == ["Anexos/Matriz.xlsx", "Guía.docx", "Politica.pdf"]
    pdf, guia = archivos["Politica.pdf"], archivos["Guía.docx"]
    assert pdf.version == "m1" and pdf.url == "https://x/f1"
    assert guia.version == "2026-12-02T10:00:00.000Z"  # sin MD5: cuenta la fecha de cambio
    assert fuente.descargar(pdf) == b"%PDF-contenido"
    assert fuente.descargar(guia) == b"docx"


def test_drive_carpeta_no_compartida_dice_con_quien_compartirla(ajustes):
    """Debe fallar: una lista vacía haría que la sincronización retirara todos los documentos."""

    def responder(req: httpx.Request) -> httpx.Response:
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "tok"})
        return httpx.Response(404)

    with pytest.raises(ErrorFuente, match=CORREO):
        FuenteDrive(ajustes, transporte=httpx.MockTransport(responder)).listar()
