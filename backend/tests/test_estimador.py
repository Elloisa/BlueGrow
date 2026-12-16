"""Pruebas de la lógica de cálculo del estimador.

Ejecutar con: pytest (desde la carpeta backend/).
Estas pruebas no necesitan base de datos ni llamadas a ICA.
"""

import pytest

from app.services.estimador import asignar_rango, calcular_porcentaje


def test_puntaje_minimo_da_cero_por_ciento():
    assert calcular_porcentaje({"comunicacion": 1, "liderazgo": 1}) == 0.0


def test_puntaje_maximo_da_cien_por_ciento():
    assert calcular_porcentaje({"comunicacion": 5, "liderazgo": 5}) == 100.0


def test_promedio_sin_pesos_es_lineal():
    # Puntajes 3 y 5: normalizados 0.5 y 1.0, promedio 0.75 -> 75 %
    assert calcular_porcentaje({"a": 3, "b": 5}) == 75.0


def test_pesos_cambian_el_resultado():
    # Con peso 3 para "a" (puntaje 1 -> 0) y 1 para "b" (puntaje 5 -> 1):
    # (0*3 + 1*1) / 4 = 0.25 -> 25 %
    assert calcular_porcentaje({"a": 1, "b": 5}, {"a": 3.0, "b": 1.0}) == 25.0


def test_sin_competencias_no_divide_entre_cero():
    assert calcular_porcentaje({}) == 0.0


@pytest.mark.parametrize(
    "porcentaje, rango_esperado",
    [(90.0, "A"), (85.0, "A"), (70.0, "B"), (69.9, "C"), (0.0, "C")],
)
def test_asignacion_de_rangos(porcentaje, rango_esperado, monkeypatch):
    # Umbrales fijados en la prueba para no depender del archivo .env
    monkeypatch.setenv("UMBRAL_A", "85")
    monkeypatch.setenv("UMBRAL_B", "70")
    from app.config import get_settings

    get_settings.cache_clear()
    assert asignar_rango(porcentaje) == rango_esperado
    get_settings.cache_clear()
