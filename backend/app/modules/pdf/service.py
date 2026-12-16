"""Logica de PDF: unir PDF y fotos en un solo PDF, y dividir un PDF por paginas o rangos."""

from __future__ import annotations

import re
import shutil
import threading
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.jobs import JobRecord, mark_done, mark_failed, mark_processing

PDF_FORMAT = "pdf"
IMAGE_FORMATS = ("jpg", "jpeg", "png", "webp")
MERGE_FORMATS = (PDF_FORMAT, *IMAGE_FORMATS)
SPLIT_FORMATS = (PDF_FORMAT,)

CHUNK_SIZE = 1024 * 1024
_RANGE_PART = re.compile(r"^(\d+)(?:-(\d+))?$")


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def validate_extension(filename: str | None, allowed: tuple[str, ...]) -> str:
    """Valida la extension del archivo subido y devuelve la extension normalizada."""
    suffix = Path(filename or "").suffix.lower().lstrip(".")
    if suffix not in allowed:
        raise _error(
            422,
            "unsupported_format",
            f"Formato de entrada no soportado: '{filename}'. Permitidos: {', '.join(allowed)}.",
        )
    return suffix


def validate_file_count(count: int, minimum: int) -> None:
    """Valida el numero de archivos de un job contra el minimo y settings.max_files_per_job."""
    if count < minimum:
        raise _error(422, "not_enough_files", f"Sube al menos {minimum} archivos para unirlos.")
    if count > settings.max_files_per_job:
        raise _error(
            422,
            "too_many_files",
            f"Se permiten como maximo {settings.max_files_per_job} archivos por job.",
        )


def parse_ranges(ranges: str | None) -> list[tuple[int, int]] | None:
    """Convierte '1-3,5' en [(1, 3), (5, 5)]. None o vacio significa pagina por pagina."""
    if ranges is None or not ranges.strip():
        return None
    parsed: list[tuple[int, int]] = []
    for part in ranges.split(","):
        match = _RANGE_PART.match(part.strip())
        if match is None:
            raise _invalid_ranges(ranges)
        start = int(match.group(1))
        end = int(match.group(2) or start)
        if start < 1 or end < start:
            raise _invalid_ranges(ranges)
        parsed.append((start, end))
    return parsed


def _invalid_ranges(ranges: str) -> HTTPException:
    return _error(
        422,
        "invalid_ranges",
        f"Rangos no validos: '{ranges}'. Usa paginas o rangos separados por coma, ej. 1-3,5.",
    )


def max_upload_bytes() -> int:
    """Limite de tamano leido de la configuracion en cada peticion."""
    return settings.max_upload_mb * 1024 * 1024


def safe_stem(filename: str | None, default: str) -> str:
    stem = Path(filename or default).stem
    safe = "".join(char if char.isalnum() or char in "-_" else "_" for char in stem).strip("._")
    return safe or default


def job_workdir(job_id: str) -> Path:
    return Path(settings.storage_dir) / job_id


def save_uploads(files: list[UploadFile], job: JobRecord, allowed: tuple[str, ...]) -> list[Path]:
    """Guarda las subidas en orden; la suma de tamanos no puede superar max_upload_mb."""
    workdir = job_workdir(job.job_id)
    workdir.mkdir(parents=True, exist_ok=True)
    job.workdir = workdir
    limit = max_upload_bytes()
    written = 0
    saved: list[Path] = []
    for index, upload in enumerate(files):
        suffix = validate_extension(upload.filename, allowed)
        destination = workdir / f"input_{index:03d}.{suffix}"
        with destination.open("wb") as handle:
            while chunk := upload.file.read(CHUNK_SIZE):
                written += len(chunk)
                if written > limit:
                    handle.close()
                    shutil.rmtree(workdir, ignore_errors=True)
                    raise _error(
                        413,
                        "file_too_large",
                        f"Los archivos superan el limite de {settings.max_upload_mb} MB.",
                    )
                handle.write(chunk)
        saved.append(destination)
    return saved


def _run(job: JobRecord, work, output_name: str) -> None:
    mark_processing(job.job_id)
    try:
        result = work()
    except _JobError as error:
        mark_failed(job.job_id, error.code)
        return
    except Exception:
        mark_failed(job.job_id, "invalid_file")
        return
    mark_done(job.job_id, result, output_name)


class _JobError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _open_as_pdf(source: Path):
    """Abre un PDF, o convierte una foto en un PDF de una pagina."""
    import pymupdf

    if source.suffix.lstrip(".") == PDF_FORMAT:
        document = pymupdf.open(str(source), filetype="pdf")
        if document.page_count == 0:
            raise _JobError("invalid_file")
        return document
    return image_to_pdf_page(source)


def image_to_pdf_page(source: Path):
    """Convierte una foto en un PDF de una pagina del tamano de la imagen, sobre fondo blanco."""
    import io

    import pymupdf
    from PIL import Image

    with Image.open(source) as image:
        image.load()
        if image.mode in ("RGBA", "LA", "P"):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        width, height = image.size
    document = pymupdf.open()
    page = document.new_page(width=width, height=height)
    page.insert_image(page.rect, stream=buffer.getvalue())
    return document


def merge(sources: list[Path], destination: Path) -> Path:
    """Une los archivos en el orden dado en un solo PDF."""
    import pymupdf

    merged = pymupdf.open()
    try:
        for source in sources:
            part = _open_as_pdf(source)
            try:
                merged.insert_pdf(part)
            finally:
                part.close()
        merged.save(str(destination))
    finally:
        merged.close()
    return destination


def split(source: Path, ranges: list[tuple[int, int]] | None, stem: str, destination: Path) -> Path:
    """Divide el PDF por rangos (o pagina por pagina) y empaqueta las partes en un zip."""
    import pymupdf

    document = pymupdf.open(str(source), filetype="pdf")
    try:
        total = document.page_count
        if total == 0:
            raise _JobError("invalid_file")
        parts = ranges or [(page, page) for page in range(1, total + 1)]
        if any(end > total for _, end in parts):
            raise _JobError("page_out_of_range")
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            for start, end in parts:
                part = pymupdf.open()
                try:
                    part.insert_pdf(document, from_page=start - 1, to_page=end - 1)
                    label = f"{start}" if start == end else f"{start}-{end}"
                    archive.writestr(f"{stem}_{label}.pdf", part.tobytes())
                finally:
                    part.close()
    finally:
        document.close()
    return destination


def start_merge(job: JobRecord, sources: list[Path], output_name: str) -> None:
    """Lanza la union en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    threading.Thread(
        target=_run, args=(job, lambda: merge(sources, destination), output_name), daemon=True
    ).start()


def start_split(
    job: JobRecord, source: Path, ranges: list[tuple[int, int]] | None, stem: str
) -> None:
    """Lanza la division en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.zip"
    threading.Thread(
        target=_run,
        args=(job, lambda: split(source, ranges, stem, destination), f"{stem}.zip"),
        daemon=True,
    ).start()
