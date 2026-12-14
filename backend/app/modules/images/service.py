"""Logica para quitar el fondo de una imagen con rembg (salida PNG con transparencia)."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.jobs import JobRecord, mark_done, mark_failed, mark_processing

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
    threading.Thread(
        target=run_conversion,
        args=(job, source, output_name),
        daemon=True,
    ).start()


def run_conversion(job: JobRecord, source: Path, output_name: str) -> None:
    """Procesa la imagen en segundo plano y actualiza el estado del job."""
    mark_processing(job.job_id)
    destination = job_workdir(job.job_id) / f"output.{TARGET_FORMAT}"
    try:
        ok = _remove_background(source, destination)
    except Exception:
        ok = False
    if not ok:
        mark_failed(job.job_id, "invalid_file")
        return
    mark_done(job.job_id, destination, output_name)
