"""Utilidades compartidas para jobs que reciben uno o varios archivos."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.core.jobs import JobRecord, mark_done, mark_failed, mark_processing, start_background
from app.core.security import UnsafeFileError, check_input

CHUNK_SIZE = 1024 * 1024


class JobError(Exception):
    """Error de procesamiento con un codigo propio (ej. page_out_of_range)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def http_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def validate_extension(filename: str | None, allowed: tuple[str, ...]) -> str:
    """Valida la extension del archivo subido y devuelve la extension normalizada."""
    suffix = Path(filename or "").suffix.lower().lstrip(".")
    if suffix not in allowed:
        raise http_error(
            422,
            "unsupported_format",
            f"Formato de entrada no soportado: '{filename}'. Permitidos: {', '.join(allowed)}.",
        )
    return suffix


def validate_file_count(count: int, minimum: int = 1) -> None:
    """Valida el numero de archivos de un job contra el minimo y settings.max_files_per_job."""
    if count < minimum:
        raise http_error(422, "not_enough_files", f"Sube al menos {minimum} archivos.")
    if count > settings.max_files_per_job:
        raise http_error(
            422,
            "too_many_files",
            f"Se permiten como maximo {settings.max_files_per_job} archivos por job.",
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
                    raise http_error(
                        413,
                        "file_too_large",
                        f"Los archivos superan el limite de {settings.max_upload_mb} MB.",
                    )
                handle.write(chunk)
        saved.append(destination)
    return saved


def run_job(
    job: JobRecord, work: Callable[[], Path], output_name: str, inputs: list[Path]
) -> None:
    """Valida las entradas, ejecuta el trabajo y actualiza el job."""
    mark_processing(job.job_id)
    try:
        for source in inputs:
            check_input(source)
        result = work()
    except (JobError, UnsafeFileError) as error:
        mark_failed(job.job_id, error.code)
        return
    except Exception:
        mark_failed(job.job_id, "invalid_file")
        return
    mark_done(job.job_id, result, output_name)


def start_job(
    job: JobRecord, work: Callable[[], Path], output_name: str, inputs: list[Path]
) -> None:
    """Lanza el trabajo en segundo plano; `inputs` se validan antes de procesarlos."""
    start_background(run_job, job, work, output_name, inputs)
