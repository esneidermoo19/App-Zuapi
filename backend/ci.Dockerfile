# Imagen para CI: ffmpeg + LibreOffice + Tesseract (spa) + dependencias de test preinstaladas.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        libreoffice-writer \
        tesseract-ocr \
        tesseract-ocr-spa \
        fonts-dejavu \
        git \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
