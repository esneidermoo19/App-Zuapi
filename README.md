# App-Zuapi

Conversor de archivos con API asincrona y frontend React. Subes un archivo, se procesa en segundo plano como un *job* y descargas el resultado.

## Funcionalidades (v1)

| Modulo      | Entrada                    | Salida                    | Herramienta           |
| ----------- | -------------------------- | ------------------------- | --------------------- |
| Audio       | mp3, wav, ogg, flac, m4a   | mp3, wav, ogg, flac, m4a  | ffmpeg                |
| Documentos  | PDF o DOCX                 | DOCX o PDF                | pdf2docx / LibreOffice |
| Imagenes    | jpg, jpeg, png, webp       | PNG con transparencia     | rembg                 |
| PDF: unir   | pdf, jpg, jpeg, png, webp (2 a 20) | Un solo PDF       | PyMuPDF               |
| PDF: dividir | pdf (+ rangos opcionales) | ZIP con un PDF por rango o pagina | PyMuPDF    |
| Fotos a PDF | jpg, jpeg, png, webp (1 a 20) | PDF, una foto por pagina | PyMuPDF          |
| Fotos a Word | jpg, jpeg, png, webp (1 a 20) | DOCX con el texto (OCR) | Tesseract (spa, eng) |
| Markdown    | xlsx, pdf, docx            | .md (tablas por hoja en Excel) | markitdown       |

## Stack

- **Backend**: Python 3.12, FastAPI, pytest, ruff.
- **Frontend**: React 18, Vite, TypeScript, Vitest.
- **Binarios externos**: ffmpeg (audio), LibreOffice headless (Word a PDF), Tesseract OCR (fotos a Word).

## Estructura

```
specs/                 Especificaciones (constitucion, Gherkin, OpenAPI)
backend/app/main.py    Crea la app y registra routers en /api/v1
backend/app/core/      Configuracion y utilidades compartidas (jobs)
backend/app/modules/   router.py, service.py y schemas.py por modulo
frontend/src/          Componentes y features (audio, documents, images)
```

## Requisitos previos

- Python 3.12
- Node.js 20
- ffmpeg (en el `PATH`)
- LibreOffice (para DOCX a PDF; `soffice` en el `PATH`)
- Tesseract OCR con el idioma espanol (para fotos a Word; `tesseract` en el `PATH`). En Debian/Ubuntu: `apt install tesseract-ocr tesseract-ocr-spa`

## Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

El API queda en `http://localhost:8000`. Documentacion interactiva en `/docs` y `/openapi.json`.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

El frontend corre en `http://localhost:5173` y hace proxy de `/api` hacia `localhost:8000`.

## Endpoints

| Metodo | Ruta                              | Descripcion                                   |
| ------ | --------------------------------- | --------------------------------------------- |
| GET    | `/api/v1/health`                  | Estado del servicio                           |
| POST   | `/api/v1/audio/convert`           | Convierte audio (multipart: `file`, `target_format`) |
| POST   | `/api/v1/documents/convert`       | PDF a DOCX o DOCX a PDF (multipart: `file`)   |
| POST   | `/api/v1/images/remove-background`| Quita el fondo de una imagen (multipart: `file`) |
| POST   | `/api/v1/images/to-pdf`           | Fotos a PDF (multipart: `files` repetido) |
| POST   | `/api/v1/images/to-docx`          | Texto de fotos a DOCX con OCR (multipart: `files`, `language` opcional: spa, eng, spa+eng) |
| POST   | `/api/v1/markdown/convert`        | XLSX, PDF o DOCX a Markdown (multipart: `file`) |
| POST   | `/api/v1/pdf/merge`               | Une PDF y fotos en orden (multipart: `files` repetido) |
| POST   | `/api/v1/pdf/split`               | Divide un PDF (multipart: `file`, `ranges` opcional, ej. `1-3,5`) |
| GET    | `/api/v1/jobs/{job_id}`           | Estado de un job                              |
| GET    | `/api/v1/jobs/{job_id}/download`  | Descarga el resultado                         |

### Flujo de un job

1. `POST` a `/convert` (o `/remove-background`) devuelve `202` con `{ "job_id", "status": "queued" }`.
2. Se consulta `GET /api/v1/jobs/{job_id}` hasta que el estado sea `done` o `failed`.
3. Si es `done`, se descarga en `GET /api/v1/jobs/{job_id}/download`.

Estados: `queued` → `processing` → `done` | `failed`.

### Errores

Los errores HTTP usan `detail={"code", "message"}`. Codigos habituales:

- `unsupported_format` (422): formato de entrada/salida no soportado.
- `file_too_large` (413): el archivo supera `max_upload_mb`.
- `invalid_file` (job `failed`): el archivo no es valido o no se pudo procesar.
- `job_not_found` (404), `job_not_ready` (409).

## Configuracion

Variables de entorno (ver `backend/app/core/config.py`):

| Variable          | Defecto                  | Descripcion                              |
| ----------------- | ------------------------ | ---------------------------------------- |
| `STORAGE_DIR`     | `storage`                | Carpeta de archivos temporales           |
| `MAX_UPLOAD_MB`   | `50`                     | Tamano maximo de subida en MB            |
| `FILE_TTL_MINUTES`| `30`                     | Minutos antes de borrar un job y su archivo |
| `CORS_ORIGINS`    | `http://localhost:5173`  | Origenes permitidos (JSON)               |

## Tests

Backend:

```bash
cd backend
ruff check .
python -m pytest
```

Frontend:

```bash
cd frontend
npm run lint && npm test && npm run build
```

Los tests de conversion usan los binarios reales (ffmpeg, LibreOffice, rembg) y se omiten si no estan instalados.

## Docker

Levanta backend y frontend juntos:

```bash
docker compose up --build
```

- Frontend: `http://localhost:5173` (nginx sirve el build y proxya `/api` al backend).
- Backend: `http://localhost:8000`.

Solo el backend:

```bash
docker build -t app-zuapi backend
docker run --rm -p 8000:8000 app-zuapi
```

Nota: la primera conversion de imagenes descarga el modelo de rembg (u2netp); se cachea en el volumen tras el primer uso.

## Metodo de trabajo

Spec-driven: nada se implementa sin spec previa en `specs/`. El contrato HTTP vive en `specs/openapi.yaml` y cada escenario Gherkin de `specs/<modulo>/*.feature` tiene al menos un test.
