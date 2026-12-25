# AGENTS.md

[English](AGENTS.md) | **Español**

Reglas para agentes de IA (OpenCode) que trabajan en este repo.

## Metodo: Spec-Driven Development
- Nunca implementes algo sin spec previa en `specs/`.
- Si la spec es ambigua, pregunta o propon el cambio en la spec primero.
- El contrato HTTP vive en `specs/openapi.yaml`. El codigo se ajusta al contrato, no al reves.
- Cada escenario Gherkin de `specs/<modulo>/*.feature` debe tener al menos un test.
- No modifiques los tests ni el contrato para que pasen; si hay un error en ellos, avisa.

## Stack
- Backend: Python 3.12, FastAPI, pytest, ruff.
- Frontend: React 18, Vite, TypeScript, Vitest.
- Binarios externos: ffmpeg (audio), LibreOffice headless (Word y Excel a PDF), Tesseract OCR spa+eng (fotos a Word).
- Librerias: pdf2docx (PDF a Word), rembg (quitar fondo), PyMuPDF (unir, dividir, organizar, comprimir y proteger PDF, fotos a PDF), pdf.js (miniaturas en el navegador), python-docx (fotos a Word), markitdown (a Markdown).

## Estructura del backend
- `backend/app/main.py`: crea la app y registra routers en /api/v1.
- `backend/app/core/`: `config.py`, `jobs.py` (estado y respuesta de los jobs), `uploads.py` (subidas y jobs con varios archivos), `security.py` (firma, limites y tiempo maximo).
- `backend/app/modules/<modulo>/`: `router.py` (HTTP) y `service.py` (logica). Un modulo puede tener archivos de apoyo, como `pdf/compressor.py`, `pdf/protection.py` o `documents/pdf_layout.py`.
- La logica de conversion va en `service.py` o en sus archivos de apoyo, nunca en el router.

## Estructura del frontend y las aplicaciones
- `frontend/src/features/<modulo>/`: un componente por herramienta, con su test al lado. El selector esta en `frontend/src/App.tsx`.
- `frontend/src/theme/`: tema claro y oscuro. El amarillo es el color de marca y debe funcionar en los dos.
- `frontend/nginx/default.conf`: si agregas una ruta de conversion, incluyela en la expresion de subidas; si no, nginx rechaza los archivos de mas de 1 MB.
- `apps/`: ventanas de Windows y Android que abren la web. Solo se regeneran si cambia algo ahi.

## Reglas de codigo
- Todo archivo subido se valida (extension, tipo y tamano maximo) antes de procesarse.
- El limite de tamano se lee de `settings.max_upload_mb` en cada peticion.
- Los errores HTTP usan `detail={"code": "...", "message": "..."}`.
- Los archivos temporales se guardan en `settings.storage_dir` y se borran tras `file_ttl_minutes`.
- Nunca construyas comandos de shell con nombres de archivo del usuario; pasa siempre una lista de argumentos.
- Pasa todo archivo por `check_input` antes de abrirlo y ejecuta los programas externos con `run_tool` (`core/security.py`).
- Sin secretos en el repo. Configuracion por variables de entorno.
- Antes de instalar una libreria nueva, verifica que existe y es la correcta.

## Antes de terminar cualquier tarea
cd backend && ruff check . && python -m pytest
cd frontend && npm run lint && npm test && npm run build

## Documentacion
- `README`, `AGENTS` y `specs/000-constitution` existen en ingles (`.md`) y espanol (`.es.md`) con el mismo contenido. Si cambias uno, cambia el otro en el mismo commit.
- En los cambios solo de documentacion, agrega `[skip ci]` al mensaje del commit y al titulo del pull request para no correr el CI ni desplegar.
