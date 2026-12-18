"""Genera la base de conocimiento SINTÉTICA de BlueGrow (Word, PowerPoint, Excel y PDF).

Todo el contenido es ficticio: no proviene de documentos de la compañía. Sirve para
probar la ingesta y el RAG. Los archivos se suben a la carpeta de Google Drive de pruebas
o se leen desde base_conocimiento_demo/ con FUENTE_CONOCIMIENTO=local.

Uso (desde la raíz del proyecto, con el entorno virtual activado):
    pip install -r backend/requirements-dev.txt
    python scripts/generar_base_conocimiento_demo.py
"""

from pathlib import Path

from docx import Document
from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Font
from pptx import Presentation
from pptx.util import Pt

DESTINO = Path(__file__).resolve().parent.parent / "base_conocimiento_demo"
AVISO = "DOCUMENTO SINTÉTICO DE PRUEBA - contenido ficticio, no corresponde a políticas reales."

COMPETENCIAS = {
    "Comunicación": {
        "definicion": "Transmite ideas de forma clara, escucha activamente y adapta el mensaje a su audiencia.",
        "niveles": {
            "Analista": "Expresa con claridad el avance de sus tareas en las reuniones del equipo.",
            "Consultor": "Redacta informes técnicos comprensibles y presenta resultados a su líder.",
            "Consultor Senior": "Presenta resultados ante el cliente y maneja preguntas difíciles con seguridad.",
            "Manager": "Comunica la visión del proyecto y negocia alcances con la dirección del cliente.",
        },
    },
    "Liderazgo": {
        "definicion": "Guía al equipo hacia los objetivos, delega con criterio y da feedback oportuno.",
        "niveles": {
            "Analista": "Toma la iniciativa en sus tareas y propone mejoras.",
            "Consultor": "Acompaña a analistas nuevos y coordina entregables pequeños.",
            "Consultor Senior": "Lidera un frente de trabajo de 3 a 5 personas y asigna tareas.",
            "Manager": "Dirige equipos multidisciplinarios y desarrolla el talento de su equipo.",
        },
    },
    "Orientación al cliente": {
        "definicion": "Entiende las necesidades del cliente y propone soluciones que generan valor.",
        "niveles": {
            "Analista": "Cumple los requisitos acordados y consulta las dudas a tiempo.",
            "Consultor": "Identifica necesidades no explícitas del cliente y las comunica.",
            "Consultor Senior": "Propone mejoras de valor al cliente y gestiona sus expectativas.",
            "Manager": "Construye relaciones de confianza de largo plazo con el cliente.",
        },
    },
    "Trabajo en equipo": {
        "definicion": "Colabora con otras áreas, comparte conocimiento y apoya a sus compañeros.",
        "niveles": {
            "Analista": "Colabora con su equipo y pide ayuda cuando la necesita.",
            "Consultor": "Comparte buenas prácticas y documenta lo aprendido.",
            "Consultor Senior": "Promueve la colaboración entre equipos y resuelve conflictos.",
            "Manager": "Crea un ambiente de confianza y alinea a varios equipos.",
        },
    },
    "Excelencia técnica": {
        "definicion": "Domina las herramientas de su especialidad y se mantiene actualizado.",
        "niveles": {
            "Analista": "Aplica las herramientas básicas de su especialidad con supervisión.",
            "Consultor": "Resuelve problemas técnicos de forma autónoma.",
            "Consultor Senior": "Diseña soluciones y revisa la calidad técnica del equipo.",
            "Manager": "Define la estrategia técnica y evalúa nuevas tecnologías.",
        },
    },
}

NIVELES = [
    ("Analista", "0 a 2", "Excelencia técnica, Trabajo en equipo", "Certificación fundamentos cloud", "B o superior"),
    ("Consultor", "2 a 4", "Comunicación, Orientación al cliente", "Certificación asociado en su especialidad", "B o superior durante 2 ciclos"),
    ("Consultor Senior", "4 a 7", "Liderazgo, Comunicación", "Certificación profesional en su especialidad", "A en el último ciclo"),
    ("Manager", "7 o más", "Liderazgo, Orientación al cliente", "Programa de gestión de proyectos", "A en el último ciclo"),
]

FORMACION = [
    ("Comunicación", "Presentaciones efectivas ante clientes", 12, "Virtual"),
    ("Comunicación", "Redacción de informes ejecutivos", 8, "Virtual"),
    ("Liderazgo", "Fundamentos de liderazgo de equipos", 16, "Presencial"),
    ("Liderazgo", "Feedback y conversaciones difíciles", 6, "Virtual"),
    ("Orientación al cliente", "Gestión de expectativas del cliente", 8, "Virtual"),
    ("Trabajo en equipo", "Colaboración en equipos ágiles", 10, "Virtual"),
    ("Excelencia técnica", "Arquitectura de datos en la nube", 40, "Virtual"),
    ("Excelencia técnica", "Buenas prácticas de ingeniería de software", 24, "Virtual"),
]


def generar_word() -> None:
    doc = Document()
    doc.add_heading("Diccionario de competencias BlueGrow", 0)
    doc.add_paragraph(AVISO)
    doc.add_paragraph(
        "Este diccionario describe las competencias que se evalúan en el plan de carrera y "
        "el comportamiento esperado en cada nivel. Se usa para elaborar el PDI de cada colaborador."
    )
    for nombre, datos in COMPETENCIAS.items():
        doc.add_heading(nombre, 1)
        doc.add_paragraph(datos["definicion"])
        for nivel, conducta in datos["niveles"].items():
            doc.add_paragraph(f"{nivel}: {conducta}", style="List Bullet")
    doc.save(DESTINO / "Diccionario_Competencias_BlueGrow_SINTETICO.docx")


def generar_powerpoint() -> None:
    prs = Presentation()
    diapositivas = [
        ("Path de carrera BlueGrow", [AVISO, "Rutas de crecimiento para Bluetabers"]),
        ("Ruta ascendente", [
            "Analista -> Consultor -> Consultor Senior -> Manager",
            "Cada paso exige cumplir los requisitos de la matriz de niveles",
            "La promoción se revisa una vez al año tras la evaluación de desempeño",
        ]),
        ("Ruta lateral", [
            "Cambio de especialidad manteniendo el nivel",
            "Ejemplo: de Ingeniería de Datos a Arquitectura Cloud",
            "Incluye un plan de formación de seis meses y un mentor de la nueva especialidad",
        ]),
        ("Cómo se construye el PDI", [
            "1. Diagnóstico de competencias con el líder",
            "2. Elección de la ruta (ascendente o lateral)",
            "3. Máximo tres objetivos de desarrollo por semestre",
            "4. Acciones semanales concretas y medibles",
        ]),
        ("Seguimiento", [
            "Revisión mensual del PDI con el líder",
            "Registro del feedback recibido en la herramienta",
            "El estimado de calificación es orientativo y no oficial",
        ]),
    ]
    for titulo, puntos in diapositivas:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = titulo
        cuerpo = slide.placeholders[1].text_frame
        cuerpo.text = puntos[0]
        for punto in puntos[1:]:
            parrafo = cuerpo.add_paragraph()
            parrafo.text = punto
            parrafo.font.size = Pt(20)
    prs.save(DESTINO / "Path_de_Carrera_BlueGrow_SINTETICO.pptx")


def generar_excel() -> None:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Niveles"
    hoja.append([AVISO])
    hoja.append(["Nivel", "Años de experiencia", "Competencias clave", "Certificación sugerida", "Rango requerido para promoción"])
    for fila in NIVELES:
        hoja.append(fila)
    hoja2 = libro.create_sheet("Formación")
    hoja2.append([AVISO])
    hoja2.append(["Competencia", "Curso", "Horas", "Modalidad"])
    for fila in FORMACION:
        hoja2.append(fila)
    for h in (hoja, hoja2):
        for celda in h[2]:
            celda.font = Font(bold=True)
    libro.save(DESTINO / "Matriz_Niveles_y_Requisitos_SINTETICO.xlsx")


def generar_pdf() -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, "Política de evaluación de desempeño BlueGrow", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 10)
    pdf.multi_cell(0, 6, AVISO, new_x="LMARGIN", new_y="NEXT")
    secciones = [
        ("1. Ciclo de evaluación", "La evaluación de desempeño se realiza una vez al año, en diciembre. "
         "En junio hay una revisión intermedia sin calificación. Cada colaborador recibe feedback de su "
         "líder y de al menos dos compañeros."),
        ("2. Rangos de calificación", "El resultado se expresa en tres rangos. Rango A: supera las expectativas "
         "(85 % o más). Rango B: cumple las expectativas (entre 70 % y 84 %). Rango C: necesita mejorar "
         "(menos de 70 %). Estos umbrales son ficticios y solo sirven para pruebas."),
        ("3. Peso de las competencias", "Las competencias core (Comunicación, Trabajo en equipo y Orientación "
         "al cliente) pesan 60 % de la calificación. Las competencias de rol (Liderazgo y Excelencia técnica) "
         "pesan 40 %."),
        ("4. Feedback continuo", "Se recomienda pedir feedback después de cada entrega importante y "
         "registrarlo en la herramienta de planes de carrera. El feedback debe ser específico, oportuno y "
         "orientado a conductas observables."),
        ("5. Relación con el plan de carrera", "El rango obtenido determina la elegibilidad para la ruta "
         "ascendente según la matriz de niveles. Un rango C activa un plan de mejora de tres meses con "
         "acompañamiento del líder."),
    ]
    for titulo, texto in secciones:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(0, 8, titulo, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 6, texto, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(DESTINO / "Politica_Evaluacion_Desempeno_SINTETICA.pdf"))


if __name__ == "__main__":
    DESTINO.mkdir(exist_ok=True)
    generar_word()
    generar_powerpoint()
    generar_excel()
    generar_pdf()
    print(f"Archivos sintéticos generados en {DESTINO}")
