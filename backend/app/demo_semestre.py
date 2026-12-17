"""Carga un semestre SINTÉTICO de evidencias para la demo de BlueGrow.

Uso (desde backend/, con la cuenta ya creada en la pantalla de acceso):
    python -m app.demo_semestre valeria.demo@ejemplo.com
    python -m app.demo_semestre valeria.demo@ejemplo.com --forzar   # borra y vuelve a cargar

Las fechas son relativas a hoy: la última semana con registro es la anterior a la actual,
así la racha queda viva (5 semanas) y el commit de la demo completa Liderazgo (2 → 3).
Resultado: 14 commits, 23 evidencias, racha 5, racha máxima 9, 3 competencias completas.
Solo datos inventados. No ejecutar en producción.
"""

import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select

from .config import get_settings
from .db import SessionLocal
from .models import Evidencia, Pausa, Usuario
from .services.juego import lunes

ET, TE, OC, COM, LID = "excelencia_tecnica", "trabajo_en_equipo", "orientacion_cliente", "comunicacion", "liderazgo"

# 26 semanas; el índice 24 es la semana actual (sin commit todavía).
SEMANAS = [
    [], [], [], [], [], [],
    [ET], [TE, OC], [ET], [ET, TE, LID], [OC], [ET, COM], [TE], [ET, OC], [LID, TE, COM],
    [], [], [], [],
    [ET], [TE, OC], [ET], [TE], [ET, OC],
    [], [],
]
SEMANA_ACTUAL = 24
VACACIONES = [16]

FRASES = {
    ET: ["Migré un grupo de pipelines al nuevo esquema.", "Automaticé una validación de calidad de datos.",
         "Optimicé una consulta que tardaba demasiado.", "Documenté el linaje de una tabla crítica."],
    TE: ["Apoyé a un compañero a destrabar su entrega.", "Organicé la revisión cruzada del equipo.",
         "Cubrí un frente durante la ausencia de un compañero."],
    OC: ["Aclaré un requerimiento con el usuario antes de construir.", "Atendí una consulta urgente del área usuaria.",
         "Propuse una mejora a partir de un pedido recurrente."],
    COM: ["Presenté el avance mensual en el comité.", "Expliqué una decisión técnica a un público no técnico."],
    LID: ["Capacité a dos compañeros nuevos del equipo.", "Coordiné el frente de calidad de datos durante un sprint."],
}


def planificar(hoy: date) -> tuple[list[tuple[date, str, str]], list[date]]:
    """Devuelve (evidencias [(fecha, competencia, resumen)], lunes de vacaciones)."""
    actual = lunes(hoy)
    usadas: dict[str, int] = {}
    evidencias = []
    for i, competencias in enumerate(SEMANAS):
        semana = actual - timedelta(weeks=SEMANA_ACTUAL - i)
        for k, c in enumerate(competencias):
            n = usadas.get(c, 0)
            usadas[c] = n + 1
            evidencias.append((semana + timedelta(days=min(4, k + 2)), c, FRASES[c][n % len(FRASES[c])]))
    pausas = [actual - timedelta(weeks=SEMANA_ACTUAL - i) for i in VACACIONES]
    return evidencias, pausas


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    email, forzar = argv[0], "--forzar" in argv
    hoy = datetime.now(ZoneInfo(get_settings().zona_horaria)).date()
    with SessionLocal() as db:
        usuario = db.scalar(select(Usuario).where(Usuario.email == email))
        if usuario is None:
            print(f"No existe la cuenta {email}. Créala primero en la pantalla de acceso.")
            return 1
        existentes = db.scalar(select(func.count(Evidencia.id)).where(Evidencia.usuario_id == usuario.id))
        if existentes and not forzar:
            print(f"{email} ya tiene {existentes} evidencias. Usa --forzar para reemplazarlas.")
            return 1
        db.execute(delete(Evidencia).where(Evidencia.usuario_id == usuario.id))
        db.execute(delete(Pausa).where(Pausa.usuario_id == usuario.id))
        evidencias, pausas = planificar(hoy)
        for fecha, competencia, resumen in evidencias:
            db.add(Evidencia(usuario_id=usuario.id, competencia=competencia, resumen=resumen, fecha_dia=fecha))
        for semana in pausas:
            db.add(Pausa(usuario_id=usuario.id, semana=semana))
        db.commit()
        print(f"Listo: {len(evidencias)} evidencias y {len(pausas)} semana(s) de pausa para {email}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
