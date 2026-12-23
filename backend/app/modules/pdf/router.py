from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.core import jobs
from app.core.jobs import JobResponse
from app.core.uploads import safe_stem, save_uploads, validate_extension, validate_file_count
from app.modules.pdf import protection, service, watermark

router = APIRouter(prefix="/pdf", tags=["pdf"])


@router.post("/merge", status_code=202, response_model=JobResponse)
def merge_pdf(
    files: Annotated[list[UploadFile], File()],
) -> JobResponse:
    """Crea un job que une PDF y fotos, en el orden de subida, en un solo PDF."""
    validate_file_count(len(files), minimum=2)
    for upload in files:
        validate_extension(upload.filename, service.MERGE_FORMATS)

    job = jobs.create_job()
    try:
        sources = save_uploads(files, job, service.MERGE_FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    service.start_merge(job, sources, "unido.pdf")
    return snapshot


@router.post("/split", status_code=202, response_model=JobResponse)
def split_pdf(
    file: Annotated[UploadFile, File()],
    ranges: Annotated[str | None, Form()] = None,
) -> JobResponse:
    """Crea un job que divide un PDF por paginas o rangos y entrega un zip."""
    validate_extension(file.filename, service.SPLIT_FORMATS)
    parsed = service.parse_ranges(ranges)

    job = jobs.create_job()
    try:
        (source,) = save_uploads([file], job, service.SPLIT_FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    service.start_split(job, source, parsed, safe_stem(file.filename, "documento"))
    return snapshot


@router.post("/protect", status_code=202, response_model=JobResponse)
def protect_pdf(
    file: Annotated[UploadFile, File()],
    password: Annotated[str, Form()] = "",
) -> JobResponse:
    """Crea un job que pone contrasena a un PDF."""
    validate_extension(file.filename, protection.FORMATS)
    protection.validate_password(password)

    job = jobs.create_job()
    try:
        (source,) = save_uploads([file], job, protection.FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    protection.start_protect(job, source, password, safe_stem(file.filename, "documento"))
    return snapshot


@router.post("/unlock", status_code=202, response_model=JobResponse)
def unlock_pdf(
    file: Annotated[UploadFile, File()],
    password: Annotated[str, Form()] = "",
) -> JobResponse:
    """Crea un job que quita la contrasena de un PDF, dada la contrasena actual."""
    validate_extension(file.filename, protection.FORMATS)
    protection.validate_password(password)

    job = jobs.create_job()
    try:
        (source,) = save_uploads([file], job, protection.FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    protection.start_unlock(job, source, password, safe_stem(file.filename, "documento"))
    return snapshot


@router.post("/watermark", status_code=202, response_model=JobResponse)
def watermark_pdf(
    file: Annotated[UploadFile, File()],
    text: Annotated[str, Form()] = "",
    icon: Annotated[bool, Form()] = True,
    layout: Annotated[str, Form()] = "center",
) -> JobResponse:
    """Crea un job que agrega una marca de agua a todas las paginas de un PDF."""
    validate_extension(file.filename, watermark.FORMATS)
    mark = watermark.parse_mark(text, icon, layout)

    job = jobs.create_job()
    try:
        (source,) = save_uploads([file], job, watermark.FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    watermark.start_watermark(job, source, mark, safe_stem(file.filename, "documento"))
    return snapshot
