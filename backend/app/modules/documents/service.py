"""Logica de conversion de documentos: PDF a DOCX (pdf2docx), Word y Excel a PDF (LibreOffice)."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import threading
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.jobs import JobRecord, mark_done, mark_failed, mark_processing
from app.core.uploads import JobError
from app.modules.documents.office import ensure_valid_office_file
from app.modules.documents.sheet_layout import fit_columns_to_page

TARGET_BY_SOURCE = {"pdf": "docx", "docx": "pdf", "doc": "pdf", "xlsx": "pdf", "xls": "pdf"}

ALLOWED_FORMATS = tuple(TARGET_BY_SOURCE)

# Un Excel con cientos de miles de filas puede tardar muchisimo en paginarse.
LIBREOFFICE_TIMEOUT_SECONDS = 110

CHUNK_SIZE = 1024 * 1024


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


def build_output_name(filename: str | None, target_format: str) -> str:
    stem = Path(filename or "documento").stem
    safe = "".join(char if char.isalnum() or char in "-_" else "_" for char in stem).strip("._")
    return f"{safe or 'documento'}.{target_format}"


def job_workdir(job_id: str) -> Path:
    """Directorio absoluto del job.

    Debe ser absoluto porque el perfil de LibreOffice se pasa como URI
    (`-env:UserInstallation`) y `Path.as_uri()` rechaza rutas relativas.
    """
    return Path(settings.storage_dir).resolve() / job_id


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


def _convert_pdf_to_docx(source: Path, destination: Path) -> bool:
    """Convierte un PDF a DOCX con pdf2docx. Devuelve True si el resultado es valido."""
    from pdf2docx import Converter

    from app.modules.documents.pdf_layout import CONVERT_OPTIONS, apply_patches, polish_docx

    apply_patches()
    converter = Converter(str(source))
    try:
        converter.convert(str(destination), **CONVERT_OPTIONS)
    finally:
        converter.close()
    if not destination.is_file() or destination.stat().st_size == 0:
        return False
    try:
        polish_docx(destination)
    except Exception:
        # El retoque es cosmetico: si falla, se entrega el DOCX sin retocar.
        pass
    return True


def _find_libreoffice() -> str | None:
    """Localiza el binario de LibreOffice (soffice) en el PATH o rutas habituales."""
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if binary:
        return binary
    for candidate in (
        "C:/Program Files/LibreOffice/program/soffice.exe",
        "C:/Program Files (x86)/LibreOffice/program/soffice.exe",
        "/usr/bin/soffice",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def _kill_process_group(process: subprocess.Popen) -> None:
    if hasattr(os, "killpg"):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        process.kill()
    process.wait()


def _run_libreoffice(soffice: str, source: Path, target_format: str, profile: Path) -> Path | None:
    """Convierte un archivo con LibreOffice headless usando un perfil propio.

    Un perfil distinto por job evita el choque del lock de perfil cuando varias
    conversiones corren al mismo tiempo. Devuelve None si no se genero el resultado.
    """
    outdir = source.parent / "converted"
    command = [
        soffice,
        "--headless",
        f"-env:UserInstallation={profile.as_uri()}",
        "--convert-to",
        target_format,
        "--outdir",
        str(outdir),
        str(source),
    ]
    try:
        # `soffice` es un script que lanza otro proceso: con sesion propia se pueden
        # terminar los dos si se agota el tiempo.
        process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return None
    try:
        returncode = process.wait(timeout=LIBREOFFICE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        _kill_process_group(process)
        raise JobError("conversion_timeout") from error
    produced = outdir / f"{source.stem}.{target_format}"
    if returncode != 0 or not produced.is_file() or produced.stat().st_size == 0:
        return None
    return produced


def _convert_office_to_pdf(soffice: str, source: Path, destination: Path, profile: Path) -> bool:
    """Convierte un Word o Excel a PDF. Devuelve True si el resultado es valido."""
    ensure_valid_office_file(source)
    printable: Path | None = source
    if source.suffix == ".xls":
        # El ajuste de columnas se hace sobre XLSX, asi que el formato antiguo pasa antes por el.
        printable = _run_libreoffice(soffice, source, "xlsx", profile)
        if printable is None:
            return False
    if printable.suffix == ".xlsx":
        printable = fit_columns_to_page(printable)
    produced = _run_libreoffice(soffice, printable, "pdf", profile)
    if produced is None:
        return False
    produced.replace(destination)
    return True


def start_conversion(job: JobRecord, source: Path, target_format: str, output_name: str) -> None:
    """Lanza la conversion en segundo plano sin bloquear la respuesta HTTP."""
    threading.Thread(
        target=run_conversion,
        args=(job, source, target_format, output_name),
        daemon=True,
    ).start()


def run_conversion(job: JobRecord, source: Path, target_format: str, output_name: str) -> None:
    """Convierte el archivo en segundo plano y actualiza el estado del job."""
    mark_processing(job.job_id)
    destination = job_workdir(job.job_id) / f"output.{target_format}"
    try:
        if target_format == "docx":
            ok = _convert_pdf_to_docx(source, destination)
        else:
            soffice = _find_libreoffice()
            if soffice is None:
                mark_failed(job.job_id, "libreoffice_unavailable")
                return
            profile = job_workdir(job.job_id) / "lo_profile"
            ok = _convert_office_to_pdf(soffice, source, destination, profile)
    except JobError as error:
        mark_failed(job.job_id, error.code)
        return
    except Exception:
        ok = False
    if not ok:
        mark_failed(job.job_id, "invalid_file")
        return
    mark_done(job.job_id, destination, output_name)
