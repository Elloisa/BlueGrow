"""Pruebas del arranque en un servidor: qué scripts SQL se aplican y la URL de la base."""

from app.config import Settings
from app.migrar import scripts


def test_los_usuarios_demo_solo_se_crean_si_se_pide():
    sin_demo = [r.name for r in scripts(datos_demo=False)]
    con_demo = [r.name for r in scripts(datos_demo=True)]
    assert sin_demo[0] == "001_schema.sql" and sin_demo[-1] == "007_google_drive.sql"
    assert set(con_demo) - set(sin_demo) == {"003_datos_demo.sql", "005_demo_commit.sql"}


def test_ningun_script_sin_demo_autoriza_colaboradores():
    """Las matrículas del repositorio son públicas: no deben llegar a un servidor."""
    for ruta in scripts(datos_demo=False):
        assert "INSERT INTO colaboradores_autorizados" not in ruta.read_text(encoding="utf-8")


def test_url_de_railway_usa_psycopg3():
    for url in ("postgresql://u:p@h:5432/d", "postgres://u:p@h:5432/d", "postgresql+psycopg://u:p@h:5432/d"):
        assert Settings(database_url=url).database_url == "postgresql+psycopg://u:p@h:5432/d"
