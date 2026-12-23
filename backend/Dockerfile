# Imagen de produccion del backend (FastAPI + ffmpeg + LibreOffice + Tesseract + rembg).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    U2NET_HOME=/opt/u2net \
    HOME=/tmp \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    STORAGE_DIR=/app/storage

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        libreoffice-writer \
        libreoffice-calc \
        tesseract-ocr \
        tesseract-ocr-spa \
        fonts-dejavu \
        fonts-liberation \
        fonts-crosextra-carlito \
        fonts-crosextra-caladea \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

# Descarga el modelo u2netp en build para no depender de internet en la primera peticion.
RUN python -c "from rembg import new_session; new_session('u2netp')" \
    && chmod -R a+rX "$U2NET_HOME"

COPY app ./app

# Usuario sin privilegios: si alguien explota ffmpeg/LibreOffice no es root en el contenedor.
RUN useradd --system --uid 10001 --no-create-home appuser \
    && mkdir -p /app/storage "$NUMBA_CACHE_DIR" \
    && chown -R appuser /app/storage "$NUMBA_CACHE_DIR"
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)"

# Un solo worker: los jobs viven en memoria (app/core/jobs.py) y no se comparten entre procesos.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--limit-concurrency", "50", "--timeout-keep-alive", "5", \
     "--no-server-header"]
