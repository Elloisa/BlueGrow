"""Sincronización desde la línea de comandos (útil para programarla en el servidor con cron).

Uso (desde backend/, con el entorno virtual activado):
    python -m app.ingesta
Con Docker:
    docker compose exec backend python -m app.ingesta
"""

import sys

from ..db import SessionLocal
from .sincronizador import sincronizar

if __name__ == "__main__":
    with SessionLocal() as db:
        r = sincronizar(db)
    print(
        f"Sincronización {r.estado} | origen: {r.origen}\n"
        f"nuevos={r.archivos_nuevos} actualizados={r.archivos_actualizados} "
        f"sin_cambios={r.archivos_sin_cambios} eliminados={r.archivos_eliminados} "
        f"con_error={r.archivos_con_error} fragmentos={r.fragmentos_generados}"
    )
    if r.detalle:
        print(r.detalle)
    sys.exit(0 if r.estado in ("ok", "con_errores") else 1)
