"""Pruebas del modo demo y de la preparación de consultas RAG. No necesitan base de datos."""

import json

from app.services import demo
from app.services.rag import _a_tsquery


def _usuario(datos: dict) -> list[dict]:
    return [{"role": "system", "content": "x"}, {"role": "user", "content": json.dumps(datos)}]


def test_plan_demo_es_json_con_las_claves_esperadas():
    texto = demo.responder("agente_plan", _usuario({"nivel_actual": "Analista", "ruta_solicitada": "lateral"}))
    plan = json.loads(texto)
    assert plan["ruta"] == "lateral"
    for clave in ("pdi", "foda", "competencias_requeridas", "acciones"):
        assert clave in plan


def test_mensaje_diario_usa_acciones_del_plan():
    datos = {"tipo": "diario", "plan": {"acciones": ["Acción única"]}, "ultimo_estimado": None}
    assert "Acción única" in demo.responder("agente_seguimiento", _usuario(datos))


def test_replanteo_feedback_apunta_a_la_competencia_mas_baja():
    datos = {
        "codigos_puntajes": {"liderazgo": 2, "excelencia": 5},
        "comentarios_jefe": "Debe exponer más ante el cliente",
        "plan_actual": {"acciones": ["Acción previa"]},
    }
    r = json.loads(demo.responder("agente_feedback", _usuario(datos)))
    assert "Liderazgo" in r["sugerencia"]
    assert r["acciones"][0].startswith("Reforzar Liderazgo")
    assert any("exponer más ante el cliente" in a for a in r["acciones"])
    assert "Acción previa" in r["acciones"] and len(r["cambios"]) == 2


def test_tsquery_solo_conserva_palabras_seguras():
    assert _a_tsquery("plan & nivel | ruta' ;--") == "plan | nivel | ruta"


def test_tsquery_vacio_si_no_hay_palabras():
    assert _a_tsquery("a b !!") == ""
