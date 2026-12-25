# Zuapi

[English](README.md) | **Español**

Conversor de archivos gratis y sin registro: **[zuapi.ttr.lat](https://zuapi.ttr.lat)**

Subes un archivo, se procesa en segundo plano como un *job* y descargas el resultado. Funciona en el
navegador, con tema claro y oscuro, y también se instala en Windows, Android y iPhone. La
interfaz está en español.

## Contenido

- [Herramientas](#herramientas)
- [Stack](#stack)
- [Estructura](#estructura)
- [Puesta en marcha](#puesta-en-marcha)
- [API](#api)
- [Configuración](#configuración)
- [Tests](#tests)
- [Docker](#docker)
- [Seguridad](#seguridad)
- [CI y despliegue](#ci-y-despliegue)
- [Aplicaciones instalables](#aplicaciones-instalables)
- [Método de trabajo](#método-de-trabajo)

## Herramientas

Cada herramienta tiene su propio enlace, por ejemplo `https://zuapi.ttr.lat/#comprimir`.

| Herramienta | Enlace | Entrada | Salida | Hecho con |
| --- | --- | --- | --- | --- |
| Convertir audio | `#audio` | mp3, wav, ogg, flac, m4a | mp3, wav, ogg, flac, m4a | ffmpeg |
| PDF a Word | `#documentos` | pdf | docx | pdf2docx |
| Word y Excel a PDF | `#a-pdf` | doc, docx, xls, xlsx | pdf | LibreOffice |
| Quitar fondo | `#fondo` | jpg, jpeg, png, webp | png con transparencia | rembg (u2netp) |
| Unir PDF | `#pdf` | de 2 a 20 pdf, jpg, jpeg, png o webp | un solo pdf | PyMuPDF |
| Dividir PDF | `#pdf` | pdf y rangos opcionales | zip con un pdf por rango o por página | PyMuPDF |
| Organizar páginas | `#organizar` | pdf | pdf con las páginas reordenadas, giradas o quitadas | PyMuPDF y pdf.js (miniaturas) |
| Comprimir PDF | `#comprimir` | pdf y nivel (low, medium, high) | pdf más liviano | PyMuPDF |
| Proteger PDF | `#proteger` | pdf y contraseña | pdf con contraseña (AES-256) o sin ella | PyMuPDF |
| Fotos a PDF | `#fotos` | de 1 a 20 jpg, jpeg, png o webp | pdf, una foto por página | PyMuPDF |
| Fotos a Word | `#fotos` | de 1 a 20 jpg, jpeg, png o webp | docx con el texto reconocido (OCR) | Tesseract |
| Pasar a Markdown | `#markdown` | xlsx, pdf, docx | md (una tabla por hoja en Excel) | markitdown |

El límite por defecto es de 50 MB por envío, sumando todos los archivos.

## Stack

- **Backend**: Python 3.12, FastAPI, pytest y ruff.
- **Frontend**: React 18, TypeScript, Vite y Vitest.
- **Programas externos**: ffmpeg, LibreOffice (Writer y Calc) y Tesseract OCR (español e inglés).
- **Producción**: Docker Compose en Coolify, con nginx delante de la API.
- **Aplicaciones**: Go y WebView2 en Windows, Java y WebView en Android.

## Estructura

```
specs/                    Constitución, escenarios Gherkin y contrato OpenAPI
backend/
  app/main.py             Crea la app y registra los routers en /api/v1
  app/core/               Configuración, jobs, subidas y comprobaciones de seguridad
  app/modules/            audio, documents, images, markdown y pdf (router.py y service.py)
  tests/                  Tests de la API y de cada conversión
frontend/
  src/features/           Una carpeta por módulo, más la sección de descargas
  src/components/         Piezas compartidas (zona de carga, lista de archivos, iconos)
  src/hooks/              Seguimiento de un job y mensajes de error
  src/theme/              Tema claro y oscuro
  public/descargas/       Instalador de Windows y APK de Android publicados
  nginx/                  Servidor web, límites por IP y cabeceras de seguridad
apps/                     Código de las aplicaciones de Windows y Android
.github/workflows/        CI, imagen de CI, despliegue y prueba de las aplicaciones
```

## Puesta en marcha

Necesitas Python 3.12, Node.js 20 y estos programas en el `PATH`. En Debian o Ubuntu:

```bash
sudo apt install ffmpeg libreoffice-writer libreoffice-calc tesseract-ocr tesseract-ocr-spa
```

Si falta alguno, la app arranca igual y solo fallan las herramientas que lo usan.

**Backend**, en `http://localhost:8000` (documentación interactiva en `/docs`):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Frontend**, en `http://localhost:5173` (envía `/api` a `localhost:8000`):

```bash
cd frontend
npm install
npm run dev
```

Si el backend está en otra dirección, indícala con la variable `VITE_API_TARGET`.

## API

El contrato completo está en [`specs/openapi.yaml`](specs/openapi.yaml). Todas las rutas empiezan por
`/api/v1` y las de conversión reciben `multipart/form-data`.

| Método | Ruta | Campos | Descripción |
| --- | --- | --- | --- |
| GET | `/health` | | Estado del servicio |
| POST | `/audio/convert` | `file`, `target_format` | Convierte audio |
| POST | `/documents/convert` | `file` | PDF a DOCX, o DOC, DOCX, XLS y XLSX a PDF |
| POST | `/images/remove-background` | `file` | Quita el fondo de una imagen |
| POST | `/images/to-pdf` | `files` (repetido) | Junta fotos en un PDF |
| POST | `/images/to-docx` | `files` (repetido), `language` opcional: `spa`, `eng` o `spa+eng` (defecto) | Pasa el texto de las fotos a DOCX |
| POST | `/markdown/convert` | `file` | XLSX, PDF o DOCX a Markdown |
| POST | `/pdf/merge` | `files` (repetido) | Une PDF y fotos en el orden de subida |
| POST | `/pdf/split` | `file`, `ranges` opcional, ej. `1-3,5` | Divide un PDF |
| POST | `/pdf/organize` | `file`, `pages`, ej. `3,1:90,2` | Reordena, gira y quita páginas |
| POST | `/pdf/compress` | `file`, `level` opcional: `low`, `medium` (defecto) o `high` | Comprime un PDF |
| POST | `/pdf/protect` | `file`, `password` (1 a 40 caracteres) | Pone contraseña a un PDF |
| POST | `/pdf/unlock` | `file`, `password` actual | Quita la contraseña de un PDF |
| GET | `/jobs/{job_id}` | | Estado de un job |
| GET | `/jobs/{job_id}/download` | | Descarga el resultado |

### Flujo de un job

1. Cualquier `POST` de conversión devuelve `202` con `job_id` y `status: "queued"`.
2. Consulta `GET /jobs/{job_id}` hasta que el estado sea `done` o `failed`.
3. Con `done`, descarga el archivo desde `download_url`. La respuesta incluye `result_size` en bytes.
   Con `failed`, el campo `error` trae el código del fallo.

Los jobs viven en la memoria del backend: si se reinicia, los que estaban en curso se pierden.

```bash
curl -F "file=@informe.pdf" -F "level=high" http://localhost:8000/api/v1/pdf/compress
curl http://localhost:8000/api/v1/jobs/JOB_ID
curl -OJ http://localhost:8000/api/v1/jobs/JOB_ID/download
```

### Errores

Los errores HTTP usan `{"detail": {"code", "message"}}`:

| Estado | Códigos |
| --- | --- |
| 404 | `job_not_found` |
| 409 | `job_not_ready` |
| 413 | `file_too_large` |
| 422 | `unsupported_format`, `unsupported_language`, `unsupported_level`, `invalid_ranges`, `invalid_pages`, `invalid_password`, `not_enough_files`, `too_many_files` |
| 429 | `rate_limited` (lo responde nginx) |

Un job en `failed` puede traer:

| Código | Significado |
| --- | --- |
| `invalid_file` | El archivo está dañado o no corresponde a su extensión |
| `file_too_complex` | Supera los límites de píxeles, páginas o tamaño descomprimido |
| `timeout` | La herramienta tardó más de lo permitido |
| `password_protected` | Un DOCX o XLSX cifrado, o un PDF que se intenta comprimir, pide contraseña |
| `page_out_of_range` | Se pidió una página que el PDF no tiene |
| `no_text_found` | No se encontró texto en las fotos o en el documento |
| `pdf_protected` | Se quiso poner contraseña a un PDF que ya tiene |
| `not_protected` | Se quiso quitar la contraseña a un PDF que no tiene |
| `wrong_password` | La contraseña indicada no es la del PDF |
| `ocr_failed`, `conversion_error` | Falló el OCR o la conversión de audio |
| `ffmpeg_unavailable`, `libreoffice_unavailable`, `tesseract_unavailable` | Falta ese programa en el servidor |

## Configuración

Variables de entorno del backend ([`backend/app/core/config.py`](backend/app/core/config.py)). También se
leen de un archivo `.env`:

| Variable | Defecto | Descripción |
| --- | --- | --- |
| `STORAGE_DIR` | `storage` | Carpeta de archivos temporales |
| `MAX_UPLOAD_MB` | `50` | Tamaño máximo de un envío, en MB |
| `MAX_FILES_PER_JOB` | `20` | Archivos como máximo en un job |
| `FILE_TTL_MINUTES` | `30` | Minutos que se conservan un job y sus archivos |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Orígenes permitidos (lista JSON) |
| `MAX_CONCURRENT_JOBS` | `2` | Conversiones a la vez; el resto espera en `queued` |
| `TOOL_TIMEOUT_SECONDS` | `180` | Tiempo máximo de cada programa externo |
| `MAX_IMAGE_PIXELS` | `50000000` | Píxeles como máximo en una imagen |
| `MAX_UNPACKED_MB` | `200` | Tamaño descomprimido máximo de un DOCX o XLSX |
| `MAX_COMPRESSION_RATIO` | `100` | Relación de compresión máxima de un DOCX o XLSX |
| `MAX_PDF_PAGES` | `1000` | Páginas como máximo en un PDF |

`docker-compose.yml` solo pasa al contenedor `MAX_UPLOAD_MB`, `FILE_TTL_MINUTES` y `CORS_ORIGINS`; para
cambiar otra en producción hay que añadirla ahí. También acepta `BACKEND_CPUS` (`2`) y `BACKEND_MEMORY`
(`2g`). Si subes `MAX_UPLOAD_MB`, sube también `client_max_body_size` en `frontend/nginx/default.conf`.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
ruff check . && python -m pytest
```

```bash
cd frontend
npm run lint && npm test && npm run build
```

Los tests de conversión usan los programas reales. Los que necesitan ffmpeg, LibreOffice,
Tesseract o rembg se omiten si no están instalados.

## Docker

`docker-compose.yml` es el de producción: no publica puertos. El dominio se asigna solo al servicio
`frontend` (puerto 8080) y el backend queda en la red interna.

Para probarlo en local, en `http://localhost:8080`:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
```

nginx sirve la web y hace de proxy de `/api`. La ruta `/docs` del backend no se expone. El modelo de
rembg se descarga al construir la imagen, no en la primera petición.

## Seguridad

Los archivos subidos nunca se ejecutan, solo se leen. El detalle está en la
[constitución](specs/000-constitution.es.md):

- **Contenido real**: la firma del archivo se compara con su extensión antes de procesarlo.
- **Bombas**: hay límites de píxeles, de páginas y de tamaño descomprimido.
- **Recursos**: tiempo máximo por programa externo y como máximo 2 conversiones a la vez.
- **Aislamiento**: el backend corre sin root ni capacidades de Linux, con límite de CPU, memoria y
  procesos, y no se expone a internet.
- **nginx**: 10 conversiones por minuto y por IP (con un margen de 5 seguidas), 55 MB por subida y
  cabeceras de seguridad con CSP.
- **Privacidad**: los archivos caducan a los 30 minutos y se borran al crearse el siguiente job. No se
  registran contenidos ni contraseñas.

## CI y despliegue

| Workflow | Cuándo corre | Qué hace |
| --- | --- | --- |
| `CI` | Pull requests y push a `main` | Lint, tests y build de backend y frontend |
| `CI Image` | Cambios en las dependencias del backend o en `backend/ci.Dockerfile` | Publica la imagen que usa el CI |
| `Deploy` | Cuando el CI pasa en `main`, o a mano | Pide a Coolify un nuevo despliegue |
| `Apps` | Pull requests que tocan las aplicaciones o los instaladores, o a mano | Instala y abre la app en Windows y en un emulador de Android |

`Deploy` necesita estos valores en Settings > Secrets and variables > Actions. Si falta alguno, se
detiene en "Verificar configuracion" y hay que desplegar desde el panel de Coolify:

- Variable `COOLIFY_URL`: dirección del panel de Coolify.
- Variable `COOLIFY_APP_UUID`: UUID de la aplicación en Coolify.
- Secreto `COOLIFY_TOKEN`: token de API de Coolify con permiso `deploy`.

Para un cambio que no toca código, como la documentación, añade `[skip ci]` al mensaje del commit y al
título del pull request. Así no corre el CI y, sin CI, tampoco se despliega.

## Aplicaciones instalables

La sección "Descarga Zuapi" de la web ofrece:

| Plataforma | Cómo se instala | Código |
| --- | --- | --- |
| Windows 10 u 11 | `Zuapi-Setup.exe`, sin permisos de administrador | `apps/windows/` (Go, WebView2, NSIS) |
| Android 8 o posterior | `Zuapi.apk` | `apps/android/` (Java, WebView) |
| iPhone y iPad | Safari > Compartir > Añadir a pantalla de inicio | `frontend/public/manifest.webmanifest` |
| Mac y Linux | "Instalar Zuapi" en el menú de Chrome o Edge | `frontend/public/manifest.webmanifest` |

Todas abren `https://zuapi.ttr.lat`: necesitan internet y reciben los cambios de la web sin publicar
otra versión. Solo hay que regenerarlas si cambia algo en `apps/`:

- **Windows**: ejecuta `apps/windows/build.sh` (Go, NSIS y Python con Pillow). El instalador no está
  firmado, así que Windows puede mostrar un aviso al abrirlo.
- **Android**: sube `versionCode` y ejecuta `apps/android/build.sh` con `ZUAPI_KEYSTORE` y
  `ZUAPI_KEYSTORE_PASSWORD`. El APK se firma siempre con la misma clave, que nunca va en el repositorio.

Los dos scripts dejan el archivo nuevo en `frontend/public/descargas/`.

## Método de trabajo

Spec-driven: nada se implementa sin una spec previa en `specs/`. El contrato HTTP vive en
`specs/openapi.yaml` y cada escenario Gherkin de `specs/<modulo>/*.feature` tiene al menos un test. Las
reglas para agentes de IA están en [`AGENTS.es.md`](AGENTS.es.md).

La documentación está en inglés y español. Si cambias una versión, cambia la otra en el mismo commit.
