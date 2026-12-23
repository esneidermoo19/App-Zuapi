"""Logica para quitar el fondo de una imagen con rembg (salida PNG con transparencia)."""

from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.jobs import JobRecord, mark_done, mark_failed, mark_processing, start_background
from app.core.security import UnsafeFileError, check_input, run_tool
from app.core.uploads import JobError, http_error, start_job
from app.modules.pdf.service import merge

ALLOWED_FORMATS = ("jpg", "jpeg", "png", "webp")

TARGET_FORMAT = "png"

CHUNK_SIZE = 1024 * 1024

_session = None


def validate_source_extension(filename: str | None) -> str:
    """Valida la extension del archivo subido y devuelve la extension normalizada."""
    suffix = Path(filename or "").suffix.lower().lstrip(".")
    if suffix not in ALLOWED_FORMATS:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "unsupported_format",
                "message": (
                    f"Formato de entrada no soportado: '{filename}'. "
                    f"Permitidos: {', '.join(ALLOWED_FORMATS)}."
                ),
            },
        )
    return suffix


def max_upload_bytes() -> int:
    """Limite de tamano leido de la configuracion en cada peticion."""
    return settings.max_upload_mb * 1024 * 1024


def build_output_name(filename: str | None) -> str:
    stem = Path(filename or "imagen").stem
    safe = "".join(char if char.isalnum() or char in "-_" else "_" for char in stem).strip("._")
    return f"{safe or 'imagen'}.{TARGET_FORMAT}"


def job_workdir(job_id: str) -> Path:
    return Path(settings.storage_dir) / job_id


def save_upload(file: UploadFile, job: JobRecord) -> Path:
    """Guarda la subida en el storage aplicando el limite de tamano configurado."""
    workdir = job_workdir(job.job_id)
    workdir.mkdir(parents=True, exist_ok=True)
    job.workdir = workdir
    destination = workdir / f"input.{validate_source_extension(file.filename)}"
    limit = max_upload_bytes()
    written = 0
    with destination.open("wb") as handle:
        while chunk := file.file.read(CHUNK_SIZE):
            written += len(chunk)
            if written > limit:
                handle.close()
                shutil.rmtree(workdir, ignore_errors=True)
                raise HTTPException(
                    status_code=413,
                    detail={
                        "code": "file_too_large",
                        "message": (
                            f"El archivo supera el limite de {settings.max_upload_mb} MB."
                        ),
                    },
                )
            handle.write(chunk)
    return destination


def _get_session():
    """Crea y reutiliza la sesion de rembg (modelo ligero u2netp)."""
    global _session
    if _session is None:
        from rembg import new_session

        _session = new_session("u2netp")
    return _session


def _remove_background(source: Path, destination: Path) -> bool:
    """Quita el fondo de la imagen y guarda un PNG con transparencia."""
    from PIL import Image
    from rembg import remove

    try:
        with Image.open(source) as image:
            result = remove(image, session=_get_session())
        result.save(str(destination), format="PNG")
    except Exception:
        return False
    return destination.is_file() and destination.stat().st_size > 0


def start_conversion(job: JobRecord, source: Path, output_name: str) -> None:
    """Lanza el quitado de fondo en segundo plano sin bloquear la respuesta HTTP."""
    start_background(run_conversion, job, source, output_name)


def run_conversion(job: JobRecord, source: Path, output_name: str) -> None:
    """Procesa la imagen en segundo plano y actualiza el estado del job."""
    mark_processing(job.job_id)
    destination = job_workdir(job.job_id) / f"output.{TARGET_FORMAT}"
    try:
        check_input(source)
    except UnsafeFileError as error:
        mark_failed(job.job_id, error.code)
        return
    try:
        ok = _remove_background(source, destination)
    except Exception:
        ok = False
    if not ok:
        mark_failed(job.job_id, "invalid_file")
        return
    mark_done(job.job_id, destination, output_name)


# --- Fotos a PDF y fotos a DOCX (OCR) ---

OCR_LANGUAGES = ("spa", "eng", "spa+eng")
DEFAULT_OCR_LANGUAGE = "spa+eng"


def validate_ocr_language(language: str | None) -> str:
    """Valida el idioma del OCR; por defecto espanol e ingles."""

    value = (language or DEFAULT_OCR_LANGUAGE).strip()
    if value not in OCR_LANGUAGES:
        raise http_error(
            422,
            "unsupported_language",
            f"Idioma no soportado: '{value}'. Permitidos: {', '.join(OCR_LANGUAGES)}.",
        )
    return value


def _find_tesseract() -> str | None:
    """Localiza el binario de Tesseract en el PATH o rutas habituales."""
    binary = shutil.which("tesseract")
    if binary:
        return binary
    for candidate in (
        "C:/Program Files/Tesseract-OCR/tesseract.exe",
        "/usr/bin/tesseract",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def _ocr_image(tesseract: str, source: Path, language: str) -> str:
    """Normaliza la foto a PNG en escala de grises y devuelve el texto reconocido."""
    from PIL import Image, ImageOps

    normalized = source.with_name(f"{source.stem}_ocr.png")
    with Image.open(source) as image:
        image.load()
        ImageOps.exif_transpose(image).convert("L").save(normalized, format="PNG")
    completed = run_tool([tesseract, str(normalized), "stdout", "-l", language])
    if completed.returncode != 0:
        raise JobError("ocr_failed")
    return completed.stdout.decode("utf-8", errors="replace")


def _paragraphs(text: str) -> list[str]:
    """Agrupa las lineas del OCR en parrafos separados por lineas en blanco."""
    blocks = [block for block in text.replace("\f", "\n").split("\n\n")]
    paragraphs = []
    for block in blocks:
        joined = " ".join(line.strip() for line in block.splitlines() if line.strip())
        if joined:
            paragraphs.append(joined)
    return paragraphs


def images_to_docx(sources: list[Path], language: str, destination: Path) -> Path:
    """Reconoce el texto de cada foto y lo escribe en un DOCX, una pagina por foto."""
    from docx import Document
    from docx.enum.text import WD_BREAK


    tesseract = _find_tesseract()
    if tesseract is None:
        raise JobError("tesseract_unavailable")

    pages = [_paragraphs(_ocr_image(tesseract, source, language)) for source in sources]
    if not any(pages):
        raise JobError("no_text_found")

    document = Document()
    for index, paragraphs in enumerate(pages):
        if index > 0:
            document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        for paragraph in paragraphs:
            document.add_paragraph(paragraph)
    document.save(str(destination))
    return destination


def start_images_to_pdf(job: JobRecord, sources: list[Path]) -> None:
    """Lanza la conversion de fotos a PDF (una foto por pagina) en segundo plano."""

    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(job, lambda: merge(sources, destination), "fotos.pdf", sources)


def start_images_to_docx(job: JobRecord, sources: list[Path], language: str) -> None:
    """Lanza el OCR de las fotos a DOCX en segundo plano."""

    destination = job_workdir(job.job_id) / "output.docx"
    start_job(
        job, lambda: images_to_docx(sources, language, destination), "texto.docx", sources
    )
