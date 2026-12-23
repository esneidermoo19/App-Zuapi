"""Logica de PDF: unir PDF y fotos, dividir un PDF por paginas o rangos, y comprimir un PDF."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from fastapi import HTTPException

from app.core.jobs import JobRecord
from app.core.uploads import JobError, http_error, job_workdir, start_job
from app.modules.pdf import compressor

PDF_FORMAT = "pdf"
IMAGE_FORMATS = ("jpg", "jpeg", "png", "webp")
MERGE_FORMATS = (PDF_FORMAT, *IMAGE_FORMATS)
SPLIT_FORMATS = (PDF_FORMAT,)
COMPRESS_FORMATS = (PDF_FORMAT,)
COMPRESS_TIMEOUT_SECONDS = 300

_BACKEND_ROOT = Path(__file__).resolve().parents[3]

_RANGE_PART = re.compile(r"^(\d+)(?:-(\d+))?$")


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
    return http_error(
        422,
        "invalid_ranges",
        f"Rangos no validos: '{ranges}'. Usa paginas o rangos separados por coma, ej. 1-3,5.",
    )


def _open_as_pdf(source: Path):
    """Abre un PDF, o convierte una foto en un PDF de una pagina."""
    import pymupdf

    if source.suffix.lstrip(".") == PDF_FORMAT:
        document = pymupdf.open(str(source), filetype="pdf")
        if document.page_count == 0:
            raise JobError("invalid_file")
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
            raise JobError("invalid_file")
        parts = ranges or [(page, page) for page in range(1, total + 1)]
        if any(end > total for _, end in parts):
            raise JobError("page_out_of_range")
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


def validate_level(level: str) -> str:
    """Valida el nivel de compresion pedido."""
    if level not in compressor.LEVELS:
        raise http_error(
            422,
            "unsupported_level",
            f"Nivel no soportado: '{level}'. Permitidos: {', '.join(compressor.LEVELS)}.",
        )
    return level


def compress(source: Path, level: str, destination: Path) -> Path:
    """Comprime el PDF; si no se puede reducir, entrega una copia del original.

    Se ejecuta en otro proceso porque PyMuPDF no libera el GIL al recomprimir imagenes:
    dentro del servidor, un PDF pesado dejaria sin respuesta a los demas usuarios.
    """
    command = [
        sys.executable,
        "-m",
        "app.modules.pdf.compressor",
        str(source.resolve()),
        str(destination.resolve()),
        level,
    ]
    try:
        result = subprocess.run(
            command, cwd=_BACKEND_ROOT, capture_output=True, timeout=COMPRESS_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired as error:
        raise JobError("timeout") from error
    if result.returncode == compressor.EXIT_PASSWORD_PROTECTED:
        raise JobError("password_protected")
    if result.returncode != 0:
        raise JobError("invalid_file")
    if destination.stat().st_size >= source.stat().st_size:
        shutil.copyfile(source, destination)
    return destination


def start_merge(job: JobRecord, sources: list[Path], output_name: str) -> None:
    """Lanza la union en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(job, lambda: merge(sources, destination), output_name)


def start_split(
    job: JobRecord, source: Path, ranges: list[tuple[int, int]] | None, stem: str
) -> None:
    """Lanza la division en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.zip"
    start_job(job, lambda: split(source, ranges, stem, destination), f"{stem}.zip")


def start_compress(job: JobRecord, source: Path, level: str, stem: str) -> None:
    """Lanza la compresion en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(job, lambda: compress(source, level, destination), f"{stem}_comprimido.pdf")
