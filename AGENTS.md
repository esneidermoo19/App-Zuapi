# AGENTS.md

**English** | [Español](AGENTS.es.md)

Rules for AI agents (OpenCode) working in this repo.

## Method: Spec-Driven Development
- Never implement anything without a prior spec in `specs/`.
- If the spec is ambiguous, ask, or propose the change in the spec first.
- The HTTP contract lives in `specs/openapi.yaml`. The code follows the contract, not the other way around.
- Each Gherkin scenario in `specs/<module>/*.feature` must have at least one test.
- Do not modify the tests or the contract to make them pass; if they contain a mistake, say so.

## Stack
- Backend: Python 3.12, FastAPI, pytest, ruff.
- Frontend: React 18, Vite, TypeScript, Vitest.
- External binaries: ffmpeg (audio), headless LibreOffice (Word and Excel to PDF), Tesseract OCR spa+eng (photos to Word).
- Libraries: pdf2docx (PDF to Word), rembg (remove background), PyMuPDF (merge, split, organize, compress and protect PDF, photos to PDF), pdf.js (thumbnails in the browser), python-docx (photos to Word), markitdown (to Markdown).

## Backend structure
- `backend/app/main.py`: creates the app and registers routers under /api/v1.
- `backend/app/core/`: `config.py`, `jobs.py` (job status and response), `uploads.py` (uploads and multi-file jobs), `security.py` (signature, limits and maximum time).
- `backend/app/modules/<module>/`: `router.py` (HTTP) and `service.py` (logic). A module can have helper files, such as `pdf/compressor.py`, `pdf/protection.py` or `documents/pdf_layout.py`.
- Conversion logic goes in `service.py` or its helper files, never in the router.

## Frontend and app structure
- `frontend/src/features/<module>/`: one component per tool, with its test next to it. The picker is in `frontend/src/App.tsx`.
- `frontend/src/theme/`: light and dark themes. Yellow is the brand color and must work in both.
- `frontend/nginx/default.conf`: if you add a conversion route, include it in the uploads expression; otherwise nginx rejects files over 1 MB.
- `apps/`: Windows and Android windows that open the website. They are only rebuilt if something changes there.

## Code rules
- Every uploaded file is validated (extension, type and maximum size) before it is processed.
- The size limit is read from `settings.max_upload_mb` on each request.
- HTTP errors use `detail={"code": "...", "message": "..."}`.
- Temporary files are stored in `settings.storage_dir` and deleted after `file_ttl_minutes`.
- Never build shell commands with the user's file names; always pass a list of arguments.
- Run every file through `check_input` before opening it, and run external programs with `run_tool` (`core/security.py`).
- No secrets in the repo. Configuration through environment variables.
- Before installing a new library, check that it exists and is the right one.

## Before finishing any task
cd backend && ruff check . && python -m pytest
cd frontend && npm run lint && npm test && npm run build

## Documentation
- `README`, `AGENTS` and `specs/000-constitution` exist in English (`.md`) and Spanish (`.es.md`) with the same content. If you change one, change the other in the same commit.
- For documentation-only changes, add `[skip ci]` to the commit message and to the pull request title so that the CI does not run and nothing is deployed.
