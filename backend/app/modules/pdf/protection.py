"""Poner y quitar la contrasena de un PDF. La contrasena nunca se guarda ni se registra."""

from __future__ import annotations

from pathlib import Path

from app.core.jobs import JobRecord
from app.core.uploads import JobError, http_error, job_workdir, start_job

FORMATS = ("pdf",)
# Limite de PyMuPDF para las contrasenas.
MAX_PASSWORD_LENGTH = 40


def validate_password(password: str) -> None:
    if not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise http_error(
            422,
            "invalid_password",
            f"La contraseña debe tener entre 1 y {MAX_PASSWORD_LENGTH} caracteres.",
        )


def is_protected(document) -> bool:
    """True si pide contrasena al abrirse o si solo tiene restricciones de propietario."""
    return bool(document.needs_pass or (document.metadata or {}).get("encryption"))


def protect(source: Path, password: str, destination: Path) -> Path:
    """Cifra el PDF con AES-256; la contrasena abre el archivo y permite cambiarlo."""
    import pymupdf

    with pymupdf.open(str(source), filetype="pdf") as document:
        if is_protected(document):
            raise JobError("pdf_protected")
        if document.page_count == 0:
            raise JobError("invalid_file")
        document.save(
            str(destination),
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password,
        )
    return destination


def unlock(source: Path, password: str, destination: Path) -> Path:
    """Guarda el PDF sin cifrar si la contrasena es la correcta."""
    import pymupdf

    with pymupdf.open(str(source), filetype="pdf") as document:
        if not is_protected(document):
            raise JobError("not_protected")
        if not document.authenticate(password):
            raise JobError("wrong_password")
        document.save(str(destination), encryption=pymupdf.PDF_ENCRYPT_NONE)
    return destination


def start_protect(job: JobRecord, source: Path, password: str, stem: str) -> None:
    destination = job_workdir(job.job_id) / "output.pdf"
    output_name = f"{stem}_protegido.pdf"
    start_job(job, lambda: protect(source, password, destination), output_name, [source])


def start_unlock(job: JobRecord, source: Path, password: str, stem: str) -> None:
    destination = job_workdir(job.job_id) / "output.pdf"
    output_name = f"{stem}_sin_contrasena.pdf"
    start_job(job, lambda: unlock(source, password, destination), output_name, [source])
