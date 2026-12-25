# Zuapi

**English** | [Español](README.es.md)

Free file converter, no sign-up: **[zuapi.ttr.lat](https://zuapi.ttr.lat)**

You upload a file, it is processed in the background as a *job*, and you download the result. It works in
the browser, with light and dark themes, and can also be installed on Windows, Android and iPhone. The
interface is in Spanish.

## Contents

- [Tools](#tools)
- [Stack](#stack)
- [Structure](#structure)
- [Getting started](#getting-started)
- [API](#api)
- [Configuration](#configuration)
- [Tests](#tests)
- [Docker](#docker)
- [Security](#security)
- [CI and deployment](#ci-and-deployment)
- [Installable apps](#installable-apps)
- [Way of working](#way-of-working)

## Tools

Each tool has its own link, for example `https://zuapi.ttr.lat/#comprimir`.

| Tool | Link | Input | Output | Built with |
| --- | --- | --- | --- | --- |
| Convert audio | `#audio` | mp3, wav, ogg, flac, m4a | mp3, wav, ogg, flac, m4a | ffmpeg |
| PDF to Word | `#documentos` | pdf | docx | pdf2docx |
| Word and Excel to PDF | `#a-pdf` | doc, docx, xls, xlsx | pdf | LibreOffice |
| Remove background | `#fondo` | jpg, jpeg, png, webp | png with transparency | rembg (u2netp) |
| Merge PDF | `#pdf` | 2 to 20 pdf, jpg, jpeg, png or webp | a single pdf | PyMuPDF |
| Split PDF | `#pdf` | pdf and optional ranges | zip with one pdf per range or per page | PyMuPDF |
| Organize pages | `#organizar` | pdf | pdf with pages reordered, rotated or removed | PyMuPDF and pdf.js (thumbnails) |
| Compress PDF | `#comprimir` | pdf and level (low, medium, high) | lighter pdf | PyMuPDF |
| Protect PDF | `#proteger` | pdf and password | pdf with a password (AES-256) or without it | PyMuPDF |
| Photos to PDF | `#fotos` | 1 to 20 jpg, jpeg, png or webp | pdf, one photo per page | PyMuPDF |
| Photos to Word | `#fotos` | 1 to 20 jpg, jpeg, png or webp | docx with the recognized text (OCR) | Tesseract |
| Convert to Markdown | `#markdown` | xlsx, pdf, docx | md (one table per sheet for Excel) | markitdown |

The default limit is 50 MB per upload, adding up all the files.

## Stack

- **Backend**: Python 3.12, FastAPI, pytest and ruff.
- **Frontend**: React 18, TypeScript, Vite and Vitest.
- **External programs**: ffmpeg, LibreOffice (Writer and Calc) and Tesseract OCR (Spanish and English).
- **Production**: Docker Compose on Coolify, with nginx in front of the API.
- **Apps**: Go and WebView2 on Windows, Java and WebView on Android.

## Structure

```
specs/                    Constitution, Gherkin scenarios and OpenAPI contract
backend/
  app/main.py             Creates the app and registers the routers under /api/v1
  app/core/               Configuration, jobs, uploads and security checks
  app/modules/            audio, documents, images, markdown and pdf (router.py and service.py)
  tests/                  Tests for the API and each conversion
frontend/
  src/features/           One folder per module, plus the downloads section
  src/components/         Shared pieces (dropzone, file list, icons)
  src/hooks/              Job tracking and error messages
  src/theme/              Light and dark themes
  public/descargas/       Published Windows installer and Android APK
  nginx/                  Web server, per-IP limits and security headers
apps/                     Source code of the Windows and Android apps
.github/workflows/        CI, CI image, deployment and app checks
```

## Getting started

You need Python 3.12, Node.js 20 and these programs on the `PATH`. On Debian or Ubuntu:

```bash
sudo apt install ffmpeg libreoffice-writer libreoffice-calc tesseract-ocr tesseract-ocr-spa
```

If one is missing, the app still starts and only the tools that use it fail.

**Backend**, at `http://localhost:8000` (interactive documentation at `/docs`):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Frontend**, at `http://localhost:5173` (forwards `/api` to `localhost:8000`):

```bash
cd frontend
npm install
npm run dev
```

If the backend is at another address, set it with the `VITE_API_TARGET` variable.

## API

The full contract is in [`specs/openapi.yaml`](specs/openapi.yaml). Every route starts with `/api/v1` and
the conversion routes take `multipart/form-data`.

| Method | Route | Fields | Description |
| --- | --- | --- | --- |
| GET | `/health` | | Service status |
| POST | `/audio/convert` | `file`, `target_format` | Converts audio |
| POST | `/documents/convert` | `file` | PDF to DOCX, or DOC, DOCX, XLS and XLSX to PDF |
| POST | `/images/remove-background` | `file` | Removes the background of an image |
| POST | `/images/to-pdf` | `files` (repeated) | Puts photos together in a PDF |
| POST | `/images/to-docx` | `files` (repeated), optional `language`: `spa`, `eng` or `spa+eng` (default) | Extracts the text of photos to DOCX |
| POST | `/markdown/convert` | `file` | XLSX, PDF or DOCX to Markdown |
| POST | `/pdf/merge` | `files` (repeated) | Merges PDFs and photos in upload order |
| POST | `/pdf/split` | `file`, optional `ranges`, e.g. `1-3,5` | Splits a PDF |
| POST | `/pdf/organize` | `file`, `pages`, e.g. `3,1:90,2` | Reorders, rotates and removes pages |
| POST | `/pdf/compress` | `file`, optional `level`: `low`, `medium` (default) or `high` | Compresses a PDF |
| POST | `/pdf/protect` | `file`, `password` (1 to 40 characters) | Adds a password to a PDF |
| POST | `/pdf/unlock` | `file`, current `password` | Removes the password from a PDF |
| GET | `/jobs/{job_id}` | | Status of a job |
| GET | `/jobs/{job_id}/download` | | Downloads the result |

### Job flow

1. Any conversion `POST` returns `202` with `job_id` and `status: "queued"`.
2. Poll `GET /jobs/{job_id}` until the status is `done` or `failed`.
3. On `done`, download the file from `download_url`. The response includes `result_size` in bytes.
   On `failed`, the `error` field holds the error code.

Jobs live in the backend's memory: if it restarts, the ones in progress are lost.

```bash
curl -F "file=@informe.pdf" -F "level=high" http://localhost:8000/api/v1/pdf/compress
curl http://localhost:8000/api/v1/jobs/JOB_ID
curl -OJ http://localhost:8000/api/v1/jobs/JOB_ID/download
```

### Errors

HTTP errors use `{"detail": {"code", "message"}}`:

| Status | Codes |
| --- | --- |
| 404 | `job_not_found` |
| 409 | `job_not_ready` |
| 413 | `file_too_large` |
| 422 | `unsupported_format`, `unsupported_language`, `unsupported_level`, `invalid_ranges`, `invalid_pages`, `invalid_password`, `not_enough_files`, `too_many_files` |
| 429 | `rate_limited` (returned by nginx) |

A `failed` job can carry:

| Code | Meaning |
| --- | --- |
| `invalid_file` | The file is damaged or does not match its extension |
| `file_too_complex` | It exceeds the pixel, page or unpacked size limits |
| `timeout` | The tool took longer than allowed |
| `password_protected` | An encrypted DOCX or XLSX, or a PDF being compressed, asks for a password |
| `page_out_of_range` | A page that the PDF does not have was requested |
| `no_text_found` | No text was found in the photos or the document |
| `pdf_protected` | Tried to add a password to a PDF that already has one |
| `not_protected` | Tried to remove the password from a PDF that has none |
| `wrong_password` | The password given is not the PDF's |
| `ocr_failed`, `conversion_error` | The OCR or the audio conversion failed |
| `ffmpeg_unavailable`, `libreoffice_unavailable`, `tesseract_unavailable` | That program is missing on the server |

## Configuration

Backend environment variables ([`backend/app/core/config.py`](backend/app/core/config.py)). They are also
read from a `.env` file:

| Variable | Default | Description |
| --- | --- | --- |
| `STORAGE_DIR` | `storage` | Folder for temporary files |
| `MAX_UPLOAD_MB` | `50` | Maximum size of an upload, in MB |
| `MAX_FILES_PER_JOB` | `20` | Maximum number of files in a job |
| `FILE_TTL_MINUTES` | `30` | Minutes a job and its files are kept |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed origins (JSON list) |
| `MAX_CONCURRENT_JOBS` | `2` | Conversions at a time; the rest wait in `queued` |
| `TOOL_TIMEOUT_SECONDS` | `180` | Maximum time for each external program |
| `MAX_IMAGE_PIXELS` | `50000000` | Maximum number of pixels in an image |
| `MAX_UNPACKED_MB` | `200` | Maximum unpacked size of a DOCX or XLSX |
| `MAX_COMPRESSION_RATIO` | `100` | Maximum compression ratio of a DOCX or XLSX |
| `MAX_PDF_PAGES` | `1000` | Maximum number of pages in a PDF |

`docker-compose.yml` only passes `MAX_UPLOAD_MB`, `FILE_TTL_MINUTES` and `CORS_ORIGINS` to the container; to
change another one in production, add it there. It also accepts `BACKEND_CPUS` (`2`) and `BACKEND_MEMORY`
(`2g`). If you raise `MAX_UPLOAD_MB`, also raise `client_max_body_size` in `frontend/nginx/default.conf`.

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

The conversion tests use the real programs. Those that need ffmpeg, LibreOffice, Tesseract or rembg are
skipped if they are not installed.

## Docker

`docker-compose.yml` is the production one: it publishes no ports. The domain is assigned only to the
`frontend` service (port 8080) and the backend stays on the internal network.

To try it locally, at `http://localhost:8080`:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
```

nginx serves the website and proxies `/api`. The backend's `/docs` route is not exposed. The rembg model is
downloaded when the image is built, not on the first request.

## Security

Uploaded files are never executed, only read. The details are in the
[constitution](specs/000-constitution.md):

- **Real content**: the file signature is compared with its extension before processing.
- **Bombs**: there are limits on pixels, pages and unpacked size.
- **Resources**: a maximum time per external program and at most 2 conversions at a time.
- **Isolation**: the backend runs without root or Linux capabilities, with CPU, memory and process limits,
  and is not exposed to the internet.
- **nginx**: 10 conversions per minute per IP (with a burst of 5), 55 MB per upload and security headers
  with CSP.
- **Privacy**: files expire after 30 minutes and are deleted when the next job is created. Neither contents
  nor passwords are logged.

## CI and deployment

| Workflow | When it runs | What it does |
| --- | --- | --- |
| `CI` | Pull requests and pushes to `main` | Lint, tests and build of the backend and frontend |
| `CI Image` | Changes to the backend dependencies or `backend/ci.Dockerfile` | Publishes the image the CI uses |
| `Deploy` | When the CI passes on `main`, or manually | Asks Coolify for a new deployment |
| `Apps` | Pull requests that touch the apps or the installers, or manually | Installs and opens the app on Windows and on an Android emulator |

`Deploy` needs these values in Settings > Secrets and variables > Actions. If one is missing, it stops at
"Verificar configuracion" and you have to deploy from the Coolify panel:

- Variable `COOLIFY_URL`: address of the Coolify panel.
- Variable `COOLIFY_APP_UUID`: UUID of the application in Coolify.
- Secret `COOLIFY_TOKEN`: Coolify API token with the `deploy` permission.

For a change that does not touch code, such as documentation, add `[skip ci]` to the commit message and to
the pull request title. That way the CI does not run and, without CI, nothing is deployed either.

## Installable apps

The "Descarga Zuapi" section of the website offers:

| Platform | How to install | Source |
| --- | --- | --- |
| Windows 10 or 11 | `Zuapi-Setup.exe`, no administrator rights needed | `apps/windows/` (Go, WebView2, NSIS) |
| Android 8 or later | `Zuapi.apk` | `apps/android/` (Java, WebView) |
| iPhone and iPad | Safari > Share > Add to Home Screen | `frontend/public/manifest.webmanifest` |
| Mac and Linux | "Install Zuapi" in the Chrome or Edge menu | `frontend/public/manifest.webmanifest` |

They all open `https://zuapi.ttr.lat`: they need internet and get the website's changes without publishing
another version. They only have to be rebuilt if something changes in `apps/`:

- **Windows**: run `apps/windows/build.sh` (Go, NSIS and Python with Pillow). The installer is not signed, so
  Windows may show a warning when opening it.
- **Android**: raise `versionCode` and run `apps/android/build.sh` with `ZUAPI_KEYSTORE` and
  `ZUAPI_KEYSTORE_PASSWORD`. The APK is always signed with the same key, which never goes in the repository.

Both scripts leave the new file in `frontend/public/descargas/`.

## Way of working

Spec-driven: nothing is implemented without a prior spec in `specs/`. The HTTP contract lives in
`specs/openapi.yaml` and each Gherkin scenario in `specs/<module>/*.feature` has at least one test. The rules
for AI agents are in [`AGENTS.md`](AGENTS.md).

The documentation is in English and Spanish. If you change one version, change the other in the same commit.
