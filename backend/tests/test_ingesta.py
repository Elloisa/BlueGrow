"""Pruebas de extracción de texto, fragmentación y lectura de fuentes. No necesitan base de datos.

Usan los archivos sintéticos de base_conocimiento_demo/ (generados por
scripts/generar_base_conocimiento_demo.py).
"""

from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.ingesta.extractores import FormatoNoSoportado, Seccion, extraer
from app.ingesta.fragmentador import fragmentar
from app.ingesta.fuentes import ErrorFuente, FuenteLocal, FuenteSharePoint

CARPETA = Path(__file__).resolve().parents[2] / "base_conocimiento_demo"


def _leer(nombre: str) -> list[Seccion]:
    return extraer(nombre, (CARPETA / nombre).read_bytes())


def test_word_se_divide_por_titulos():
    secciones = _leer("Diccionario_Competencias_BlueGrow_SINTETICO.docx")
    titulos = [s.ubicacion for s in secciones]
    assert "Liderazgo" in titulos
    assert any("Consultor Senior" in s.texto for s in secciones if s.ubicacion == "Liderazgo")


def test_powerpoint_una_seccion_por_diapositiva():
    secciones = _leer("Path_de_Carrera_BlueGrow_SINTETICO.pptx")
    assert secciones[1].ubicacion == "Diapositiva 2"
    assert "Ruta ascendente" in secciones[1].texto


def test_excel_convierte_filas_en_pares_encabezado_valor():
    secciones = _leer("Matriz_Niveles_y_Requisitos_SINTETICO.xlsx")
    niveles = next(s for s in secciones if s.ubicacion == "Hoja Niveles")
    assert "Nivel: Consultor Senior; Años de experiencia: 4 a 7" in niveles.texto


def test_pdf_una_seccion_por_pagina():
    secciones = _leer("Politica_Evaluacion_Desempeno_SINTETICA.pdf")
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


def test_fuente_local_lista_los_cuatro_formatos():
    archivos = FuenteLocal(str(CARPETA)).listar()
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
