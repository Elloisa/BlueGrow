"""Prepara la base de datos al arrancar: aplica en orden los scripts de backend/sql/.

Uso:  python -m app.migrar      (el contenedor del backend lo ejecuta antes de uvicorn)

Todos los scripts se pueden ejecutar varias veces (IF NOT EXISTS, CREATE OR REPLACE, ON
CONFLICT), así que se aplican siempre: sirve igual para una base nueva (Railway) y para una
existente. Un script nuevo debe cumplir la misma regla.

Los scripts con «demo» en el nombre crean usuarios de prueba cuyas matrículas son públicas
(están en el repositorio): solo se aplican con DATOS_DEMO=true, nunca en un servidor público.
"""

from pathlib import Path

from sqlalchemy import text

from .config import Settings, get_settings
from .db import engine

CARPETA_SQL = Path(__file__).resolve().parent.parent / "sql"
CANDADO = 20261218  # evita que dos instancias migren a la vez


def scripts(datos_demo: bool, carpeta: Path = CARPETA_SQL) -> list[Path]:
    return [r for r in sorted(carpeta.glob("*.sql")) if datos_demo or "demo" not in r.name]


def crear_admin_inicial(conexion, s: Settings) -> bool:
    """Autoriza la matrícula del primer administrador (ADMIN_MATRICULA y ADMIN_EMAIL)."""
    if not (s.admin_matricula and s.admin_email):
        return False
    conexion.execute(
        text(
            "INSERT INTO colaboradores_autorizados (matricula, email, nombre, nivel, rol) "
            "VALUES (:matricula, :email, :nombre, 'Manager', 'admin') ON CONFLICT (matricula) DO NOTHING"
        ),
        {
            "matricula": s.admin_matricula.strip().upper(),
            "email": s.admin_email.strip().lower(),
            "nombre": s.admin_nombre or "Administrador",
        },
    )
    return True


def migrar() -> None:
    s = get_settings()
    pendientes = scripts(s.datos_demo)
    if not pendientes:
        raise RuntimeError(f"No hay scripts SQL en {CARPETA_SQL}")
    with engine.begin() as conexion:  # una sola transacción: o se aplica todo o nada
        conexion.execute(text("SELECT pg_advisory_xact_lock(:c)"), {"c": CANDADO})
        for ruta in pendientes:
            # Cursor del driver: permite varias sentencias y no interpreta «%» ni «:»
            with conexion.connection.cursor() as cursor:
                cursor.execute(ruta.read_text(encoding="utf-8"))
            print(f"SQL aplicado: {ruta.name}", flush=True)
        if crear_admin_inicial(conexion, s):
            print("Administrador inicial autorizado", flush=True)


if __name__ == "__main__":
    migrar()
