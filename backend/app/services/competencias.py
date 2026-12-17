"""Competencias del «Diccionario de Competencias 2026» de Bluetab.

Se usan en el feedback (calificación del jefe por competencia), en el PDI y en la evaluación
que hace el agente de los logros. Escala de dominio del diccionario: 1 No lo describe,
2 Requiere desarrollo, 3 Lo describe, 4 Sobresaliente, 5 Referente.

El commit semanal sigue clasificando los logros con sus cinco códigos propios
(routers/commit.py); DESDE_COMMIT los relaciona con estas competencias.
"""

CORE = {
    "excelencia": "Excelencia",
    "trabajo_en_equipo": "Trabajo en equipo",
    "orientacion_personas": "Orientación a las personas",
    "innovacion": "Innovación",
    "accountability": "Accountability",
}

# Específicas de la línea Technology
ESPECIFICAS = {
    "adaptabilidad": "Adaptabilidad al cambio",
    "liderazgo": "Liderazgo",
    "entendimiento_negocio": "Entendimiento del negocio",
    "manejo_conflictos": "Manejo de conflictos",
}

DICCIONARIO = {**CORE, **ESPECIFICAS}

NIVELES = {
    1: "No lo describe",
    2: "Requiere desarrollo",
    3: "Lo describe",
    4: "Sobresaliente",
    5: "Referente",
}

# Código del commit semanal -> competencia del diccionario más cercana
DESDE_COMMIT = {
    "excelencia_tecnica": "excelencia",
    "trabajo_en_equipo": "trabajo_en_equipo",
    "orientacion_cliente": "orientacion_personas",
    "comunicacion": "orientacion_personas",
    "liderazgo": "liderazgo",
}
