"""Logica de conversion a Markdown de XLSX, PDF y DOCX con markitdown."""

from __future__ import annotations

import zipfile
from pathlib import Path

from app.core.jobs import JobRecord
from app.core.security import PASSWORD_PROTECTED
from app.core.uploads import JobError, job_workdir, start_job

ALLOWED_FORMATS = ("xlsx", "pdf", "docx")


def _ensure_valid_container(source: Path) -> None:
    """markitdown cae a texto plano si no reconoce el archivo; validamos antes el formato."""
    suffix = source.suffix.lstrip(".")
    if suffix in ("xlsx", "docx"):
        if not zipfile.is_zipfile(source):
            raise JobError("invalid_file")
        return
    import pymupdf

    try:
        with pymupdf.open(str(source), filetype="pdf") as document:
            protected = bool(document.needs_pass)
    except Exception as error:
        raise JobError("invalid_file") from error
    if protected:
        raise JobError(PASSWORD_PROTECTED)


def to_markdown(source: Path, destination: Path) -> Path:
    """Convierte el archivo a Markdown. Sin texto (ej. PDF escaneado) falla con no_text_found."""
    from markitdown import MarkItDown

    _ensure_valid_container(source)
    result = MarkItDown(enable_plugins=False).convert(str(source))
    text = (result.text_content or "").strip()
    if not text:
        raise JobError("no_text_found")
    destination.write_text(text + "\n", encoding="utf-8")
    return destination


def start_conversion(job: JobRecord, source: Path, output_name: str) -> None:
    """Lanza la conversion en segundo plano sin bloquear la respuesta HTTP."""
    destination = job_workdir(job.job_id) / "output.md"
    start_job(job, lambda: to_markdown(source, destination), output_name, [source])
