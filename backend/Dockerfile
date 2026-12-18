# Imagen del backend (FastAPI). Se construye desde la carpeta backend/.

FROM python:3.11-slim

# Evita archivos .pyc y salida en buffer (los logs se ven al instante)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Instala dependencias primero para aprovechar la caché de capas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY sql ./sql

# El puerto se puede cambiar con la variable PORT (por defecto 8000)
EXPOSE 8000
# Antes de servir, aplica los scripts SQL (se pueden repetir sin efecto)
CMD ["sh", "-c", "python -m app.migrar && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
