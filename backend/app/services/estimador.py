"""Estimado de calificación a partir del feedback.

Convierte puntajes de 1 a 5 por competencia en un porcentaje de 0 a 100 y lo asigna a
un rango A, B o C. Es un ESTIMADO NO OFICIAL que sirve para orientar al colaborador.

TODO: la fórmula oficial está en el cronograma de evaluación (Path de carreras). Esta
implementación es una aproximación lineal y debe reemplazarse por la fórmula real.
"""

from ..config import get_settings


def calcular_porcentaje(puntajes: dict[str, int], pesos: dict[str, float] | None = None) -> float:
    """Porcentaje 0-100 ponderado por competencia.

    Cada puntaje se normaliza así: 1 -> 0 %, 5 -> 100 %. Luego se promedian con pesos.
    Las competencias sin peso explícito pesan 1.0.
    """
    pesos = pesos or {}
    peso_total = sum(pesos.get(competencia, 1.0) for competencia in puntajes)
    if peso_total == 0:
        return 0.0

    acumulado = 0.0
    for competencia, puntaje in puntajes.items():
        normalizado = (puntaje - 1) / 4  # escala 1-5 llevada a 0-1
        acumulado += normalizado * pesos.get(competencia, 1.0)

    return round(100 * acumulado / peso_total, 1)


def asignar_rango(porcentaje: float) -> str:
    """Rango A, B o C según los umbrales de configuración (provisionales)."""
    settings = get_settings()
    if porcentaje >= settings.umbral_a:
        return "A"
    if porcentaje >= settings.umbral_b:
        return "B"
    return "C"
