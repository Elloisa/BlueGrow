"""Recorrido de BlueGrow v3 por la API, en modo demo y con una base SQLite en memoria.

PDI y FODA → plan con cronograma → metas del día y cierre → iniciativa → feedback del jefe
que replantea el plan → línea de tiempo y evaluación del agente → reporte del administrador.
"""

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db import get_db
from app.demo_semestre import planificar
from app.deps import Contexto, contexto_admin, contexto_con_tc
from app.main import app
from app.models import (
    CalificacionEstimada, ColaboradorAutorizado, CompromisoDiario, EvaluacionAgente, EventoUso, Evidencia,
    Feedback, FormularioPlan, InteraccionAgente, MensajeSeguimiento, Pausa, Plan, Sesion, Usuario,
)
from app.routers import commit as commit_router
from app.services import rag, reloj


@compiles(BigInteger, "sqlite")
def _bigint_sqlite(element, compiler, **kw):  # SQLite solo autoincrementa INTEGER PRIMARY KEY
    return "INTEGER"


HOY = date(2026, 12, 16)

PDI = {
    "proposito": "Optimizar procesos de datos con impacto en el negocio",
    "sueno": "Ser Data Engineer Senior",
    "categoria_deseada": "Consultor Senior",
    "hitos": ["Certificarme en AZ-900", "", "", "", ""],
    "autodiagnostico": [
        {"codigo": "liderazgo", "competencia": "Liderazgo", "nivel_actual_requerido": 1,
         "resultado_ultima": 1, "nivel_deseado_requerido": 3, "prioridad": 1},
    ],
    "objetivos": [{"competencia": "Excelencia", "accion": "Obtener la certificación AZ-900",
                   "como_70": "Estudio y práctica", "fecha": "2027-02-28"}],
}
FODA = {
    "fortalezas": {"¿En qué destaco?": "Comunicar ideas técnicas"},
    "debilidades": {"¿Qué debo mejorar?": "SQL avanzado"},
    "oportunidades": {}, "amenazas": {},
}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "true")
    monkeypatch.setenv("ICA_BASE_URL", "")
    monkeypatch.setenv("ICA_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(commit_router, "_hoy", lambda: HOY)
    monkeypatch.setattr(reloj, "hoy", lambda: HOY)
    monkeypatch.setattr(rag, "buscar", lambda db, consulta, k=5: [])  # sin pgvector en SQLite

    motor = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for modelo in (ColaboradorAutorizado, Usuario, Sesion, InteraccionAgente, Evidencia, Pausa, EventoUso, Plan,
                   FormularioPlan, CompromisoDiario, EvaluacionAgente, Feedback, CalificacionEstimada,
                   MensajeSeguimiento):
        modelo.__table__.create(motor)
    Sesiones = sessionmaker(bind=motor, autoflush=False)

    with Sesiones() as db:
        db.add_all([
            ColaboradorAutorizado(matricula="BT0004", email="valeria.demo@ejemplo.com", nombre="Valeria Demo",
                                  nivel="Consultor", rol="colaborador"),
            ColaboradorAutorizado(matricula="BT0001", email="ana.demo@ejemplo.com", nombre="Ana Demo",
                                  nivel="Consultor", rol="colaborador"),
            ColaboradorAutorizado(matricula="BT0900", email="admin.demo@ejemplo.com", nombre="Admin Demo",
                                  nivel="Manager", rol="admin"),
        ])
        usuario = Usuario(matricula="BT0004", email="valeria.demo@ejemplo.com", password_hash="x")
        admin = Usuario(matricula="BT0900", email="admin.demo@ejemplo.com", password_hash="x")
        db.add_all([usuario, admin])
        db.commit()
        sesion, sesion_admin = Sesion(id=uuid.uuid4(), usuario_id=usuario.id), Sesion(id=uuid.uuid4(), usuario_id=admin.id)
        db.add_all([sesion, sesion_admin])
        evidencias, _ = planificar(HOY)
        for f, c, r in evidencias:
            db.add(Evidencia(usuario_id=usuario.id, competencia=c, resumen=r, fecha_dia=f))
        db.commit()
        ids = (usuario.id, sesion.id, admin.id, sesion_admin.id)

    def _db():
        with Sesiones() as db:
            yield db

    def _ctx(usuario_id, sesion_id):
        def contexto():
            with Sesiones() as db:
                return Contexto(usuario=db.get(Usuario, usuario_id), sesion_id=sesion_id)
        return contexto

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[contexto_con_tc] = _ctx(ids[0], ids[1])
    app.dependency_overrides[contexto_admin] = _ctx(ids[2], ids[3])
    yield TestClient(app), Sesiones
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def test_recorrido_bluegrow(cliente):
    api, Sesiones = cliente

    # 1. Formularios del plan
    assert api.get("/api/plan/formulario").json()["pdi"] == {}
    r = api.post("/api/plan/formulario", json={"pdi": PDI, "foda": FODA})
    assert r.status_code == 200 and r.json()["pdi"]["categoria_deseada"] == "Consultor Senior"

    # 2. Plan generado desde el PDI y el FODA, con cronograma completo
    r = api.post("/api/plan/generar", json={})
    assert r.status_code == 201, r.text
    plan = r.json()["contenido"]
    assert plan["posicion_futura"] == "Consultor Senior" and plan["posicion_actual"] == "Consultor"
    assert "Obtener la certificación AZ-900" in plan["acciones"]
    assert [f["accion"] for f in plan["cronograma"]] == plan["acciones"]
    assert plan["foda"]["fortalezas"] == ["Comunicar ideas técnicas"]

    # 3. Metas del día y cierre del día
    hoy = api.get("/api/seguimiento/hoy").json()
    assert hoy["tiene_plan"] and 1 <= len(hoy["metas"]) <= 3 and hoy["pendientes"] == len(hoy["metas"])
    assert hoy["recordatorios"]["cierre"] == "17:30"
    for i, meta in enumerate(hoy["metas"]):
        estado = "mas_tiempo" if i == 1 else "logrado"
        r = api.post(f"/api/seguimiento/metas/{meta['id']}", json={"estado": estado})
        assert r.status_code == 200
    assert r.json()["mensaje"]  # al marcar la última, el bot cierra el día
    assert api.post(f"/api/seguimiento/metas/{meta['id']}", json={"estado": "otro"}).status_code == 422

    avance = api.get("/api/plan/avance").json()
    assert avance["posicion_futura"] == "Consultor Senior" and avance["avance"]["logradas"] == len(hoy["metas"]) - 1

    # El mensaje diario del bot recuerda las metas
    conversacion = api.get("/api/seguimiento").json()
    assert hoy["metas"][0]["descripcion"] in conversacion["mensajes"][0]["contenido"]

    # 4. Iniciativa propia: entra al plan como acción
    r = api.post("/api/plan/iniciativa", json={"texto": "Organicé un taller interno de Databricks"})
    assert r.status_code == 201
    assert "Iniciativa propia: Organicé un taller interno de Databricks" in r.json()["contenido"]["acciones"]

    # 5. Feedback del jefe: competencia desconocida se rechaza; el válido replantea el plan
    assert api.post("/api/feedback", json={"puntajes": {"comunicacion": 3}}).status_code == 422
    r = api.post("/api/feedback", json={
        "puntajes": {"liderazgo": 1, "excelencia": 3}, "calificacion": "B",
        "texto": "Debe exponer más ante el cliente",
    })
    assert r.status_code == 201, r.text
    fb = r.json()
    assert fb["plan_actualizado"] and fb["promedio"] == 2.0 and fb["calificacion"] == "B"
    plan = api.get("/api/plan/actual").json()["contenido"]
    assert plan["acciones"][0].startswith("Reforzar Liderazgo")
    assert plan["ajustes"][-1]["origen"] == "feedback"
    # El seguimiento toma las acciones nuevas: las metas pendientes de hoy se vuelven a elegir
    with Sesiones() as db:
        pendientes = db.scalars(select(CompromisoDiario).where(CompromisoDiario.estado == "pendiente")).all()
    assert pendientes == []
    assert api.get("/api/feedback").json()[0]["calificacion"] == "B"

    # 6. Mis logros: línea de tiempo y evaluación del agente
    logros = api.get("/api/logros").json()
    tipos = {h["tipo"] for h in logros["hitos"]}
    assert {"iniciativa", "plan", "feedback", "competencia", "inicio"} <= tipos
    assert logros["semanas"][0]["semana"] == "2026-12-14" and logros["ultima_calificacion"]["calificacion"] == "B"
    r = api.post("/api/logros/evaluar")
    assert r.status_code == 200, r.text
    ev = r.json()
    lid = next(f for f in ev["filas"] if f["codigo"] == "liderazgo")
    assert lid["jefe"] == 1 and lid["agente"] >= 2 and ev["veredicto"] == "avanzaste"
    assert api.get("/api/logros").json()["ultima_evaluacion"]["veredicto"] == "avanzaste"

    # 7. Reporte del administrador
    r = api.get("/api/admin/colaboradores")
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["totales"] == {"colaboradores": 2, "con_cuenta": 1, "con_plan": 1,
                                "avance_medio_pct": datos["colaboradores"][1]["avance_plan"]["porcentaje"]}
    ana, valeria = datos["colaboradores"]
    assert not ana["tiene_cuenta"] and ana["avance_plan"] is None
    assert valeria["posicion_futura"] == "Consultor Senior" and valeria["ultima_calificacion"]["calificacion"] == "B"
    assert valeria["evaluacion_agente"]["veredicto"] == "avanzaste"
    assert valeria["logros"]["iniciativas"] == 1 and valeria["logros"]["metas_logradas"] >= 1
    assert valeria["logros"]["palabras_clave"] and "logro(s)" in valeria["logros"]["resumen"]

    with Sesiones() as db:
        agentes = [a for (a,) in db.execute(select(InteraccionAgente.agente).order_by(InteraccionAgente.id))]
    assert agentes == ["agente_plan", "agente_seguimiento", "agente_feedback", "agente_evaluacion"]


def test_metas_pendientes_pasan_al_dia_siguiente(cliente, monkeypatch):
    api, _ = cliente
    api.post("/api/plan/formulario", json={"pdi": PDI, "foda": FODA})
    api.post("/api/plan/generar", json={})
    metas = api.get("/api/seguimiento/hoy").json()["metas"]
    api.post(f"/api/seguimiento/metas/{metas[0]['id']}", json={"estado": "mas_tiempo"})
    api.post(f"/api/seguimiento/metas/{metas[1]['id']}", json={"estado": "logrado"})

    monkeypatch.setattr(reloj, "hoy", lambda: date(2026, 12, 17))
    manana = [m["descripcion"] for m in api.get("/api/seguimiento/hoy").json()["metas"]]
    assert manana[0] == metas[0]["descripcion"]
    assert metas[1]["descripcion"] not in manana
    # Las metas de ayer ya no se pueden cambiar
    assert api.post(f"/api/seguimiento/metas/{metas[0]['id']}", json={"estado": "logrado"}).status_code == 409


def test_sin_plan_no_hay_metas_ni_iniciativas(cliente):
    api, _ = cliente
    assert api.get("/api/seguimiento/hoy").json() == {
        "fecha": "2026-12-16", "tiene_plan": False, "metas": [], "pendientes": 0,
        "recordatorios": {"inicio": "09:00", "cierre": "17:30", "ultimo": "20:30"},
    }
    assert api.post("/api/plan/iniciativa", json={"texto": "Algo útil"}).status_code == 409


@pytest.mark.parametrize("puntaje", [80, 6, 0, -1])
def test_feedback_rechaza_puntajes_fuera_de_rango(cliente, puntaje):
    """Antes llegaba a la base y respondía 500: ahora es un 422 con mensaje y no guarda nada."""
    api, Sesiones = cliente[0], cliente[1]
    r = api.post("/api/feedback", json={"puntajes": {"excelencia": 3, "liderazgo": puntaje}})
    assert r.status_code == 422
    assert f"El puntaje de Liderazgo debe estar entre 1 y 5 (llegó {puntaje})" in r.json()["detail"][0]["msg"]
    with Sesiones() as db:
        assert db.scalars(select(Feedback)).all() == []


@pytest.mark.parametrize("puntaje", [1, 5])
def test_feedback_acepta_los_limites(cliente, puntaje):
    assert cliente[0].post("/api/feedback", json={"puntajes": {"liderazgo": puntaje}}).status_code == 201
