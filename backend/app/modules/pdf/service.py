"""Logica de PDF: unir PDF y fotos, dividir por paginas o rangos, organizar paginas y comprimir."""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

from fastapi import HTTPException

from app.core.jobs import JobRecord
from app.core.security import PASSWORD_PROTECTED, run_tool
from app.core.uploads import JobError, http_error, job_workdir, start_job
from app.modules.pdf import compressor

PDF_FORMAT = "pdf"
IMAGE_FORMATS = ("jpg", "jpeg", "png", "webp")
MERGE_FORMATS = (PDF_FORMAT, *IMAGE_FORMATS)
SPLIT_FORMATS = (PDF_FORMAT,)
ORGANIZE_FORMATS = (PDF_FORMAT,)
COMPRESS_FORMATS = (PDF_FORMAT,)

A4_SHORT_PT, A4_LONG_PT = 595, 842
PHOTO_JPEG_QUALITY = 90

_BACKEND_ROOT = Path(__file__).resolve().parents[3]

_RANGE_PART = re.compile(r"^(\d+)(?:-(\d+))?$")
_PAGE_PART = re.compile(r"^([0-9]{1,9})(?::(90|180|270))?$")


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


def parse_pages(pages: str) -> list[tuple[int, int]]:
    """Convierte '3,1:90' en [(3, 0), (1, 90)]: pagina (base 1) y giro a la derecha en grados."""
    parsed: list[tuple[int, int]] = []
    seen: set[int] = set()
    for part in pages.split(","):
        match = _PAGE_PART.match(part.strip())
        number = int(match.group(1)) if match else 0
        if number < 1 or number in seen:
            raise http_error(
                422,
                "invalid_pages",
                "Lista de paginas no valida. Usa paginas sin repetir separadas por coma, "
                "con giro opcional de 90, 180 o 270 grados, ej. 3,1:90,2.",
            )
        seen.add(number)
        parsed.append((number, int(match.group(2) or 0)))
    return parsed


def _open_as_pdf(source: Path):
    """Abre un PDF, o convierte una foto en un PDF de una pagina."""
    import pymupdf

    if source.suffix.lstrip(".") == PDF_FORMAT:
        document = pymupdf.open(str(source), filetype="pdf")
        if document.needs_pass:
            document.close()
            raise JobError(PASSWORD_PROTECTED)
        if document.page_count == 0:
            raise JobError("invalid_file")
        return document
    return image_to_pdf_page(source)


def _photo_page_size(width: int, height: int) -> tuple[float, float]:
    """Tamano de la pagina en puntos: el de la foto, reducido si no cabe en un A4."""
    short, long = sorted((width, height))
    scale = min(1.0, A4_SHORT_PT / short, A4_LONG_PT / long)
    return width * scale, height * scale


def image_to_pdf_page(source: Path):
    """Convierte una foto en un PDF de una pagina, derecha y sobre fondo blanco.

    La foto conserva todos sus pixeles. Las PNG y las que tienen transparencia se guardan sin
    perdida; el resto va en JPEG, porque guardarlas sin perdida multiplica el peso del PDF.
    """
    import io

    import pymupdf
    from PIL import Image, ImageOps

    with Image.open(source) as original:
        lossless = original.format == "PNG"
        # El celular suele guardar la foto acostada y anotar el giro en los datos EXIF.
        image = ImageOps.exif_transpose(original)
        # El perfil de color solo sirve si la foto ya estaba en RGB.
        icc_profile = image.info.get("icc_profile") if image.mode in ("RGB", "RGBA") else None
        if image.mode in ("RGBA", "LA", "P"):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
            lossless = True
        else:
            image = image.convert("RGB")
        buffer = io.BytesIO()
        if lossless:
            image.save(buffer, format="PNG", icc_profile=icc_profile)
        else:
            image.save(buffer, format="JPEG", quality=PHOTO_JPEG_QUALITY, icc_profile=icc_profile)
    width, height = _photo_page_size(*image.size)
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
        # Sin deflate, las fotos sin perdida se guardan en bruto (3 bytes por pixel).
        merged.save(str(destination), deflate=True)
    finally:
        merged.close()
    return destination


def split(source: Path, ranges: list[tuple[int, int]] | None, stem: str, destination: Path) -> Path:
    """Divide el PDF por rangos (o pagina por pagina) y empaqueta las partes en un zip."""
    import pymupdf

    document = pymupdf.open(str(source), filetype="pdf")
    try:
        if document.needs_pass:
            raise JobError(PASSWORD_PROTECTED)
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


def organize(source: Path, pages: list[tuple[int, int]], destination: Path) -> Path:
    """Deja solo las paginas indicadas, en ese orden, y suma el giro pedido al que ya tenian."""
    import pymupdf

    document = pymupdf.open(str(source), filetype="pdf")
    try:
        total = document.page_count
        if total == 0:
            raise JobError("invalid_file")
        if any(number > total for number, _ in pages):
            raise JobError("page_out_of_range")
        for number, rotation in pages:
            if rotation:
                page = document[number - 1]
                page.set_rotation((page.rotation + rotation) % 360)
        document.select([number - 1 for number, _ in pages])
        # garbage elimina del archivo el contenido de las paginas quitadas.
        document.save(str(destination), garbage=3, deflate=True)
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
    result = run_tool(command, cwd=_BACKEND_ROOT)
    if result.returncode == compressor.EXIT_PASSWORD_PROTECTED:
        raise JobError(PASSWORD_PROTECTED)
    if result.returncode != 0:
        raise JobError("invalid_file")
    if destination.stat().st_size >= source.stat().st_size:
        shutil.copyfile(source, destination)
    return destination


def start_merge(job: JobRecord, sources: list[Path], output_name: str) -> None:
    """Lanza la union en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(job, lambda: merge(sources, destination), output_name, sources)


def start_split(
    job: JobRecord, source: Path, ranges: list[tuple[int, int]] | None, stem: str
) -> None:
    """Lanza la division en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.zip"
    start_job(job, lambda: split(source, ranges, stem, destination), f"{stem}.zip", [source])


def start_organize(job: JobRecord, source: Path, pages: list[tuple[int, int]], stem: str) -> None:
    """Lanza la reorganizacion en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    output_name = f"{stem}_organizado.pdf"
    start_job(job, lambda: organize(source, pages, destination), output_name, [source])


def start_compress(job: JobRecord, source: Path, level: str, stem: str) -> None:
    """Lanza la compresion en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(
        job, lambda: compress(source, level, destination), f"{stem}_comprimido.pdf", [source]
    )
