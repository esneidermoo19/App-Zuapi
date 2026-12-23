# App-Zuapi

Conversor de archivos con API asincrona y frontend React. Subes un archivo, se procesa en segundo plano como un *job* y descargas el resultado.

## Funcionalidades (v1)

| Modulo      | Entrada                    | Salida                    | Herramienta           |
| ----------- | -------------------------- | ------------------------- | --------------------- |
| Audio       | mp3, wav, ogg, flac, m4a   | mp3, wav, ogg, flac, m4a  | ffmpeg                |
| PDF a Word  | PDF                        | DOCX                      | pdf2docx              |
| Word y Excel a PDF | doc, docx, xls, xlsx | PDF                      | LibreOffice           |
| Imagenes    | jpg, jpeg, png, webp       | PNG con transparencia     | rembg                 |
| PDF: unir   | pdf, jpg, jpeg, png, webp (2 a 20) | Un solo PDF       | PyMuPDF               |
| PDF: dividir | pdf (+ rangos opcionales) | ZIP con un PDF por rango o pagina | PyMuPDF    |
| PDF: organizar | pdf            | PDF con las paginas reordenadas, giradas o quitadas | PyMuPDF (miniaturas: pdf.js) |
| PDF: comprimir | pdf (+ nivel: low, medium, high) | PDF mas liviano | PyMuPDF     |
| PDF: proteger | pdf + contrasena           | PDF con o sin contrasena (AES-256) | PyMuPDF  |
| Fotos a PDF | jpg, jpeg, png, webp (1 a 20) | PDF, una foto por pagina | PyMuPDF          |
| Fotos a Word | jpg, jpeg, png, webp (1 a 20) | DOCX con el texto (OCR) | Tesseract (spa, eng) |
| Markdown    | xlsx, pdf, docx            | .md (tablas por hoja en Excel) | markitdown       |

## Stack

- **Backend**: Python 3.12, FastAPI, pytest, ruff.
- **Frontend**: React 18, Vite, TypeScript, Vitest.
- **Binarios externos**: ffmpeg (audio), LibreOffice headless (Word y Excel a PDF), Tesseract OCR (fotos a Word).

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
- LibreOffice con Writer y Calc (para Word y Excel a PDF; `soffice` en el `PATH`)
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
| POST   | `/api/v1/documents/convert`       | PDF a DOCX, o DOC/DOCX/XLS/XLSX a PDF (multipart: `file`) |
| POST   | `/api/v1/images/remove-background`| Quita el fondo de una imagen (multipart: `file`) |
| POST   | `/api/v1/images/to-pdf`           | Fotos a PDF (multipart: `files` repetido) |
| POST   | `/api/v1/images/to-docx`          | Texto de fotos a DOCX con OCR (multipart: `files`, `language` opcional: spa, eng, spa+eng) |
| POST   | `/api/v1/markdown/convert`        | XLSX, PDF o DOCX a Markdown (multipart: `file`) |
| POST   | `/api/v1/pdf/merge`               | Une PDF y fotos en orden (multipart: `files` repetido) |
| POST   | `/api/v1/pdf/split`               | Divide un PDF (multipart: `file`, `ranges` opcional, ej. `1-3,5`) |
| POST   | `/api/v1/pdf/organize`            | Reordena, gira y quita paginas (multipart: `file`, `pages`, ej. `3,1:90,2`) |
| POST   | `/api/v1/pdf/compress`            | Comprime un PDF (multipart: `file`, `level` opcional: low, medium, high) |
| POST   | `/api/v1/pdf/protect`             | Pone contrasena a un PDF (multipart: `file`, `password`) |
| POST   | `/api/v1/pdf/unlock`              | Quita la contrasena de un PDF (multipart: `file`, `password` actual) |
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
- `password_protected` (job `failed`): el archivo (PDF, Word o Excel) pide contrasena para abrirse.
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

`docker-compose.yml` es el de produccion (Coolify): no publica puertos; el dominio se asigna
solo al servicio `frontend` (puerto 8080) y el backend queda en la red interna.

Para probar en local:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
```

- App: `http://localhost:8080` (nginx sirve el build y hace de proxy de `/api` al backend).
- nginx aplica limite de peticiones por IP, tamano maximo de subida (55 MB) y cabeceras de seguridad
  (`frontend/nginx/`). `/docs` del backend no se expone.

El modelo de rembg (u2netp) se descarga al construir la imagen del backend.

## Seguridad

Los archivos subidos nunca se ejecutan, solo se leen. Las medidas (detalle en `specs/000-constitution.md`):

- Firma real del archivo (magic bytes) contra su extension antes de procesar; un `.png` que en realidad
  es un ejecutable falla con `invalid_file` sin llegar a ningun lector.
- Limites contra bombas: pixeles de imagen, tamano descomprimido de DOCX/XLSX y paginas de PDF
  (`file_too_complex`).
- Tiempo maximo por herramienta externa (`timeout`) y como maximo 2 conversiones a la vez.
- Contenedor sin root, sin capacidades, con limite de CPU, memoria y procesos; el backend no se expone.
- nginx con limite de peticiones por IP y de tamano de subida; los archivos se borran a los 30 minutos.

## Despliegue automatico

Coolify despliega la rama `main`. Cada push a `main` (por ejemplo, al fusionar un PR) corre el CI y,
si pasa, el workflow `Deploy` (`.github/workflows/deploy.yml`) pide a Coolify un nuevo despliegue.
Si el CI falla, no se despliega. Tambien se puede lanzar a mano desde la pestana Actions.

Configuracion en GitHub, en Settings > Secrets and variables > Actions:

- Variable `COOLIFY_URL`: URL del panel de Coolify.
- Variable `COOLIFY_APP_UUID`: UUID de la aplicacion `zuapi` en Coolify.
- Secreto `COOLIFY_TOKEN`: token de API de Coolify (Keys & Tokens > API tokens) con permiso `deploy`.

## Aplicaciones instalables

La seccion "Descarga Zuapi" de la web ofrece los archivos de `frontend/public/descargas/`:

- `Zuapi-Setup.exe` (`apps/windows/`): ventana WebView2 escrita en Go con instalador NSIS.
- `Zuapi.apk` (`apps/android/`): WebView nativo de Android, sin dependencias.
- iPhone, iPad, Mac y Linux: se instala desde el navegador con `manifest.webmanifest`.

Todas abren `https://zuapi.ttr.lat`, asi que los cambios de la web llegan sin publicar otra version.
Solo hay que regenerarlas si cambia algo en `apps/`: ejecuta `apps/windows/build.sh` o
`apps/android/build.sh` y sube el archivo nuevo (en Android, sube tambien `versionCode`).
El APK se firma siempre con la misma clave, que se guarda fuera del repositorio.
El workflow `Apps` instala y abre los dos archivos en Windows y en un emulador de Android.

## Metodo de trabajo

Spec-driven: nada se implementa sin spec previa en `specs/`. El contrato HTTP vive en `specs/openapi.yaml` y cada escenario Gherkin de `specs/<modulo>/*.feature` tiene al menos un test.
