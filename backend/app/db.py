"""Conexión a PostgreSQL con SQLAlchemy 2.0."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

# pool_pre_ping revisa que la conexión siga viva antes de usarla (útil en Cloud SQL)
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Clase base de todos los modelos ORM."""


def get_db() -> Iterator[Session]:
    """Dependencia de FastAPI: abre una sesión por solicitud y la cierra al terminar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
