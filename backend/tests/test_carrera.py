"""Pruebas de las reglas del plan de carrera (services/carrera.py). No necesitan base de datos."""

from datetime import date

from app.services.carrera import (
    armar_cronograma,
    avance_plan,
    comparar_evaluacion,
    elegir_metas,
    linea_tiempo,
    mensaje_cierre,
    normalizar_plan,
    palabras_clave,
)

HOY = date(2026, 12, 16)


def test_cronograma_dos_acciones_cada_dos_semanas():
    filas = armar_cronograma(["a", "b", "c"], HOY)
    assert [(f["inicio"], f["fin"]) for f in filas] == [
        ("2026-12-16", "2026-12-29"), ("2026-12-16", "2026-12-29"), ("2026-12-30", "2027-01-12"),
    ]


def test_normalizar_plan_conserva_fechas_validas_y_completa_las_que_faltan():
    contenido = {
        "acciones": ["Curso", {"accion": "Taller"}, "Curso", ""],
        "cronograma": [
            {"accion": "Curso", "inicio": "2026-12-20", "fin": "2027-01-10"},
            {"accion": "Taller", "inicio": "mañana", "fin": "2027-01-01"},  # fecha inválida
            {"accion": "Otra cosa", "inicio": "2026-12-20", "fin": "2026-12-21"},  # no es acción
        ],
    }
    plan = normalizar_plan(contenido, HOY)
    assert plan["acciones"] == ["Curso", "Taller"]
    assert plan["cronograma"][0] == {"accion": "Curso", "inicio": "2026-12-20", "fin": "2027-01-10"}
    assert plan["cronograma"][1]["accion"] == "Taller" and plan["cronograma"][1]["inicio"] == "2027-01-11"


def test_metas_priorizan_lo_arrastrado_y_lo_vigente_sin_repetir_lo_logrado():
    cronograma = [
        {"accion": "vigente 1", "inicio": "2026-12-10", "fin": "2026-12-31"},
        {"accion": "vigente 2", "inicio": "2026-12-10", "fin": "2026-12-31"},
        {"accion": "lograda", "inicio": "2026-12-10", "fin": "2026-12-31"},
        {"accion": "vencida", "inicio": "2026-11-01", "fin": "2026-11-30"},
        {"accion": "futura", "inicio": "2027-02-01", "fin": "2027-02-14"},
    ]
    metas = elegir_metas(cronograma, {"lograda"}, ["más tiempo"], HOY)
    assert metas[0] == "más tiempo"
    assert set(metas[1:]) == {"vigente 1", "vigente 2"}
    assert elegir_metas(cronograma, {"lograda", "vigente 1", "vigente 2"}, [], HOY) == ["vencida"]
    # Sin nada vigente ni vencido, propone lo próximo
    assert elegir_metas(cronograma[4:], set(), [], HOY) == ["futura"]


def test_avance_y_mensaje_de_cierre():
    assert avance_plan(["a", "b", "c", "d"], {"a", "x"}) == {"logradas": 1, "total": 4, "porcentaje": 25}
    assert avance_plan([], set())["porcentaje"] == 0
    assert "3 metas" in mensaje_cierre(["logrado"] * 3, [])
    assert "Mañana te recuerdo «b»" in mensaje_cierre(["logrado", "mas_tiempo"], ["b"])


def test_palabras_clave_ignora_palabras_vacias_y_tildes():
    textos = ["Presenté el avance al cliente en el comité", "Presente la migración al cliente", "Migración de pipelines"]
    clave = palabras_clave(textos, n=3)
    assert clave[0] == "presenté" and set(clave) == {"presenté", "cliente", "migración"}


def test_comparacion_jefe_vs_agente():
    jefe = {"excelencia": 3, "liderazgo": 1, "innovacion": 2}
    r = comparar_evaluacion({"excelencia": 4, "liderazgo": 2, "accountability": 3}, jefe)
    filas = {f["codigo"]: f for f in r["filas"]}
    assert filas["excelencia"]["diferencia"] == 1 and filas["innovacion"]["agente"] is None
    assert filas["accountability"]["jefe"] is None
    assert (r["diferencia_media"], r["veredicto"]) == (1.0, "avanzaste")
    assert comparar_evaluacion({"excelencia": 3}, jefe)["veredicto"] == "no_avanzaste"
    assert comparar_evaluacion({"excelencia": 3}, None)["veredicto"] == "sin_referencia"


def test_linea_tiempo_agrupa_por_semana_y_marca_hitos():
    evidencias = [
        (date(2026, 12, 1), "Liderazgo", "Guié a un compañero", "logro"),
        (date(2026, 12, 8), "Liderazgo", "Coordiné el sprint", "logro"),
        (date(2026, 12, 9), "Liderazgo", "Capacité al equipo", "logro"),
        (date(2026, 12, 10), "", "AZ-900", "certificacion"),
    ]
    r = linea_tiempo(evidencias, [date(2026, 12, 9)], [(date(2026, 12, 11), "Taller interno")],
                     [(date(2026, 12, 2), "B", 3.0)], [(date(2026, 11, 30), "Consultor Senior")])
    assert [s["semana"] for s in r["semanas"]] == ["2026-12-07", "2026-11-30"]
    assert r["semanas"][0]["metas_logradas"] == 1 and r["semanas"][0]["iniciativas"] == ["Taller interno"]
    titulos = [h["titulo"] for h in r["hitos"]]
    assert "Competencia completa: Liderazgo" in titulos and "Certificación: AZ-900" in titulos
    assert "Primer commit registrado" in titulos and "Plan de carrera hacia Consultor Senior" in titulos
    assert r["hitos"][0]["fecha"] == "2026-12-11"  # el más reciente primero
