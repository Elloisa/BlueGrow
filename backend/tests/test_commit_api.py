"""Recorrido completo de Commit por la API, en modo demo y con una base SQLite en memoria.

Verifica: semestre de ejemplo → juego → commit que completa Liderazgo → release → auditoría.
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
from app.deps import Contexto, contexto_con_tc
from app.main import app
from app.models import (
    ColaboradorAutorizado, EventoUso, Evidencia, InteraccionAgente, Pausa, Sesion, Usuario,
)
from app.routers import commit as commit_router
from app.services.juego import calcular_juego


@compiles(BigInteger, "sqlite")
def _bigint_sqlite(element, compiler, **kw):  # SQLite solo autoincrementa INTEGER PRIMARY KEY
    return "INTEGER"


HOY = date(2026, 12, 16)


def test_semestre_de_ejemplo_da_las_cifras_de_la_demo():
    evidencias, pausas = planificar(HOY)
    j = calcular_juego([(f, c) for f, c, _ in evidencias], HOY, vacaciones=set(pausas))
    assert (j["commits"], j["evidencias"], j["racha"], j["racha_max"], j["xp"]) == (14, 23, 5, 9, 340)
    assert {c["nombre"]: c["evidencias"] for c in j["competencias"]} == {
        "comunicacion": 2, "excelencia_tecnica": 8, "liderazgo": 2,
        "orientacion_cliente": 5, "trabajo_en_equipo": 6,
    }
    # Sigue funcionando el día de la final (lunes 21): la racha no se rompe.
    final = date(2026, 12, 21)
    evidencias, pausas = planificar(final)
    assert calcular_juego([(f, c) for f, c, _ in evidencias], final, vacaciones=set(pausas))["racha"] == 5


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "true")
    monkeypatch.setenv("ICA_BASE_URL", "")
    monkeypatch.setenv("ICA_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(commit_router, "_hoy", lambda: HOY)

    motor = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    tablas = [m.__table__ for m in (ColaboradorAutorizado, Usuario, Sesion, InteraccionAgente, Evidencia, Pausa, EventoUso)]
    for t in tablas:
        t.create(motor)
    Sesiones = sessionmaker(bind=motor, autoflush=False)

    with Sesiones() as db:
        db.add(ColaboradorAutorizado(matricula="BT0004", email="valeria.demo@ejemplo.com",
                                     nombre="Valeria Demo", nivel="Consultor", rol="colaborador"))
        usuario = Usuario(matricula="BT0004", email="valeria.demo@ejemplo.com", password_hash="x")
        db.add(usuario)
        db.commit()
        sesion = Sesion(id=uuid.uuid4(), usuario_id=usuario.id)
        db.add(sesion)
        evidencias, pausas = planificar(HOY)
        for f, c, r in evidencias:
            db.add(Evidencia(usuario_id=usuario.id, competencia=c, resumen=r, fecha_dia=f))
        for s in pausas:
            db.add(Pausa(usuario_id=usuario.id, semana=s))
        db.commit()
        usuario_id, sesion_id = usuario.id, sesion.id

    def _db():
        with Sesiones() as db:
            yield db

    def _ctx():
        with Sesiones() as db:
            return Contexto(usuario=db.get(Usuario, usuario_id), sesion_id=sesion_id)

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[contexto_con_tc] = _ctx
    yield TestClient(app), Sesiones
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def test_recorrido_de_la_demo(cliente):
    api, Sesiones = cliente

    j = api.get("/api/juego").json()
    assert (j["commits"], j["evidencias"], j["racha"], j["xp"]) == (14, 23, 5, 340)
    lid = next(c for c in j["competencias"] if c["codigo"] == "liderazgo")
    assert lid == {"nombre": "Liderazgo", "codigo": "liderazgo", "evidencias": 2, "completa": False}
    assert len(j["celdas"]) == 26 and j["celdas"][-1] == 0

    r = api.post("/api/commit", json={"texto": "Esta semana guié a un compañero nuevo durante todo el sprint."})
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    assert [e["competencia"] for e in cuerpo["evidencias"]] == ["liderazgo"]
    assert cuerpo["interaccion_id"]

    j = api.get("/api/juego").json()
    lid = next(c for c in j["competencias"] if c["codigo"] == "liderazgo")
    assert lid["completa"] and j["commits"] == 15 and j["racha"] == 6 and j["xp"] == 380

    rel = api.post("/api/release")
    assert rel.status_code == 200, rel.text
    rel = rel.json()
    assert rel["tarjeta"] == {"commits": 15, "evidencias": 24, "racha_max": 9, "competencias_completas": 4, "xp": 380}
    assert {b["competencia"] for b in rel["autoevaluacion"]} == set(commit_router.COMPETENCIAS)
    assert rel["frase_tarjeta"] and rel["brief"]["pedido"]

    with Sesiones() as db:
        auditadas = db.execute(select(InteraccionAgente.agente, InteraccionAgente.estado, InteraccionAgente.proveedor)).all()
    assert auditadas == [("agente_commit", "ok", "demo"), ("agente_release", "ok", "demo")]


def test_commit_sin_logros_reconocibles_no_guarda_nada(cliente):
    api, _ = cliente
    r = api.post("/api/commit", json={"texto": "Fue una semana tranquila."})
    assert r.status_code == 201 and r.json()["evidencias"] == []
    assert api.get("/api/juego").json()["evidencias"] == 23
