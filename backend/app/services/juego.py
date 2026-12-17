"""Reglas del juego de BlueGrow: racha, XP, competencias completas y celdas por semana.

Función pura: no toca la base de datos. El router arma la lista de evidencias y llama a
calcular_juego(). Los puntos nunca se usan para evaluar desempeño (política IA, punto 7).
"""

from datetime import date, timedelta
from math import ceil

EVIDENCIAS_POR_COMPETENCIA = 3
XP_POR_COMMIT = 20
XP_POR_COMPETENCIA = 20  # al completar una competencia (3 evidencias)


def lunes(d: date) -> date:
    """Lunes de la semana de una fecha: identifica la semana."""
    return d - timedelta(days=d.weekday())


def calcular_juego(
    evidencias: list[tuple[date, str]],      # (fecha, competencia) de cada evidencia
    hoy: date,
    *,
    vacaciones: set[date] = frozenset(),      # lunes de las semanas en pausa
    tags: list[tuple[date, str]] = (),        # (fecha, nombre) de cada certificación
    squad_con_commit: int = 0,
    squad_personas: int = 0,
    semanas: int = 26,
) -> dict:
    """Todo lo que el juego, la tarjeta y la ciudad 3D necesitan, sin IA ni base de datos."""
    por_semana: dict[date, list[str]] = {}
    por_competencia: dict[str, int] = {}
    for fecha, competencia in evidencias:
        por_semana.setdefault(lunes(fecha), []).append(competencia)
        por_competencia[competencia] = por_competencia.get(competencia, 0) + 1

    actual = lunes(hoy)
    ventana = [actual - timedelta(weeks=i) for i in range(semanas - 1, -1, -1)]

    # Racha actual: las vacaciones no suman ni rompen; la semana en curso vacía tampoco rompe.
    racha, cursor = 0, actual
    while True:
        if por_semana.get(cursor):
            racha += 1
        elif cursor in vacaciones or cursor == actual:
            pass
        else:
            break
        cursor -= timedelta(weeks=1)
        if cursor < min(por_semana, default=actual):
            break

    # Racha máxima del periodo, con la misma regla.
    racha_max = corrida = 0
    for semana in ventana:
        if por_semana.get(semana):
            corrida += 1
            racha_max = max(racha_max, corrida)
        elif semana not in vacaciones:
            corrida = 0

    commits = sum(1 for s in ventana if por_semana.get(s))
    return {
        "semana_actual": actual.isoformat(),
        "celdas": [min(3, len(por_semana.get(s, []))) for s in ventana],
        "competencias_semana": [sorted(set(por_semana.get(s, []))) for s in ventana],
        "vacaciones": [i for i, s in enumerate(ventana) if s in vacaciones],
        "racha": racha,
        "racha_max": racha_max,
        "commits": commits,
        "evidencias": len(evidencias),
        "xp": XP_POR_COMMIT * commits + XP_POR_COMPETENCIA * sum(
            1 for n in por_competencia.values() if n >= EVIDENCIAS_POR_COMPETENCIA
        ),
        "competencias": [
            {"nombre": c, "evidencias": n, "completa": n >= EVIDENCIAS_POR_COMPETENCIA}
            for c, n in sorted(por_competencia.items())
        ],
        "tags": [
            {"nombre": nombre, "semana": ventana.index(lunes(f))}
            for f, nombre in tags if lunes(f) in ventana
        ],
        "squad": {
            "personas": squad_personas,
            "con_commit": squad_con_commit,
            "meta": ceil(0.8 * squad_personas),
        },
    }
