"""Comprobaciones de seguridad sobre los archivos subidos antes de entregarlos a un lector.

Los archivos nunca se ejecutan, pero ffmpeg, LibreOffice, PyMuPDF, Pillow o Tesseract podrian
tener fallos explotables o agotar recursos. Aqui se valida que el contenido real coincide con
la extension (magic bytes) y que no es una "bomba" (zip, imagen o PDF desmesurados).
"""

from __future__ import annotations

import os
import signal
import subprocess
import warnings
import zipfile
from pathlib import Path

from app.core.config import settings

INVALID_FILE = "invalid_file"
FILE_TOO_COMPLEX = "file_too_complex"
TIMEOUT = "timeout"
PASSWORD_PROTECTED = "password_protected"

_HEADER_BYTES = 64

# Contenedor OLE: el formato de .doc y .xls, y tambien el de un DOCX o XLSX cifrado.
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENCRYPTED_STREAM = "EncryptedPackage".encode("utf-16-le")


class UnsafeFileError(Exception):
    """El archivo no supera las comprobaciones; `code` es el error del job."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _is_mp3(head: bytes) -> bool:
    return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)


_SIGNATURES = {
    "pdf": lambda h: h.startswith(b"%PDF-"),
    "png": lambda h: h.startswith(b"\x89PNG\r\n\x1a\n"),
    "jpg": lambda h: h.startswith(b"\xff\xd8\xff"),
    "jpeg": lambda h: h.startswith(b"\xff\xd8\xff"),
    "webp": lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP",
    "docx": lambda h: h.startswith(b"PK\x03\x04"),
    "xlsx": lambda h: h.startswith(b"PK\x03\x04"),
    "doc": lambda h: h.startswith(_OLE_MAGIC),
    "xls": lambda h: h.startswith(_OLE_MAGIC),
    "mp3": _is_mp3,
    "wav": lambda h: h[:4] == b"RIFF" and h[8:12] == b"WAVE",
    "ogg": lambda h: h.startswith(b"OggS"),
    "flac": lambda h: h.startswith(b"fLaC"),
    "m4a": lambda h: h[4:8] == b"ftyp",
}

# Parte obligatoria del paquete OOXML segun el tipo, para no aceptar un zip cualquiera.
_OOXML_MAIN_PART = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml"}


def matches_extension(path: Path) -> bool:
    """True si los primeros bytes del archivo corresponden a su extension."""
    check = _SIGNATURES.get(path.suffix.lower().lstrip("."))
    if check is None:
        return False
    with path.open("rb") as handle:
        head = handle.read(_HEADER_BYTES)
    return check(head)


def _is_encrypted_ooxml(path: Path) -> bool:
    content = path.read_bytes()
    return content.startswith(_OLE_MAGIC) and _ENCRYPTED_STREAM in content


def _check_ooxml(path: Path, kind: str) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if _OOXML_MAIN_PART[kind] not in names:
                raise UnsafeFileError(INVALID_FILE)
            unpacked = sum(entry.file_size for entry in entries)
            packed = sum(entry.compress_size for entry in entries) or 1
    except zipfile.BadZipFile as error:
        raise UnsafeFileError(INVALID_FILE) from error
    if len(entries) > 10_000 or unpacked > settings.max_unpacked_mb * 1024 * 1024:
        raise UnsafeFileError(FILE_TOO_COMPLEX)
    if unpacked / packed > settings.max_compression_ratio:
        raise UnsafeFileError(FILE_TOO_COMPLEX)


def _check_image(path: Path) -> None:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                width, height = image.size
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise UnsafeFileError(FILE_TOO_COMPLEX) from error
    except Exception as error:
        raise UnsafeFileError(INVALID_FILE) from error
    if width * height > settings.max_image_pixels:
        raise UnsafeFileError(FILE_TOO_COMPLEX)


def _check_pdf(path: Path) -> None:
    import pymupdf

    try:
        document = pymupdf.open(str(path), filetype="pdf")
    except Exception as error:
        raise UnsafeFileError(INVALID_FILE) from error
    try:
        pages = document.page_count
    finally:
        document.close()
    if pages == 0:
        raise UnsafeFileError(INVALID_FILE)
    if pages > settings.max_pdf_pages:
        raise UnsafeFileError(FILE_TOO_COMPLEX)


def check_input(path: Path) -> None:
    """Valida un archivo subido. Lanza UnsafeFileError con el codigo de error del job."""
    kind = path.suffix.lower().lstrip(".")
    if not path.is_file():
        raise UnsafeFileError(INVALID_FILE)
    if not matches_extension(path):
        if kind in _OOXML_MAIN_PART and _is_encrypted_ooxml(path):
            raise UnsafeFileError(PASSWORD_PROTECTED)
        raise UnsafeFileError(INVALID_FILE)
    if kind in _OOXML_MAIN_PART:
        _check_ooxml(path, kind)
    elif kind in ("png", "jpg", "jpeg", "webp"):
        _check_image(path)
    elif kind == "pdf":
        _check_pdf(path)


def run_tool(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Ejecuta una herramienta externa (lista de argumentos, sin shell) con tiempo maximo.

    Corre en su propio grupo de procesos: al agotarse el tiempo se mata el grupo entero, para
    que no queden hijos vivos (soffice, por ejemplo, lanza soffice.bin como proceso hijo).
    Lanza UnsafeFileError("timeout").
    """
    process = subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        **kwargs,
    )
    try:
        stdout, stderr = process.communicate(timeout=settings.tool_timeout_seconds)
    except subprocess.TimeoutExpired as error:
        _kill_process_group(process)
        raise UnsafeFileError(TIMEOUT) from error
    return subprocess.CompletedProcess(args, process.returncode, stdout, stderr)


def _kill_process_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        process.kill()
    process.communicate()
