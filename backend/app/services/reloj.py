"""Fecha local del colaborador (ZONA_HORARIA). Un solo punto para poder fijarla en las pruebas."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from ..config import get_settings


def hoy() -> date:
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).date()
