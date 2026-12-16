from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.core import jobs
from app.core.jobs import JobResponse
from app.core.uploads import save_uploads, validate_extension, validate_file_count
from app.modules.images import service

router = APIRouter(prefix="/images", tags=["images"])


@router.post("/remove-background", status_code=202, response_model=JobResponse)
def remove_background(
    file: Annotated[UploadFile, File()],
) -> JobResponse:
    """Crea un job para quitar el fondo de una imagen y responde 202 con el job en cola."""
    service.validate_source_extension(file.filename)

    job = jobs.create_job()
    try:
        source = service.save_upload(file, job)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    output_name = service.build_output_name(file.filename)
    snapshot = jobs.to_response(job)
    service.start_conversion(job, source, output_name)
    return snapshot


def _create_multi_file_job(files: list[UploadFile]) -> tuple[jobs.JobRecord, list]:
    validate_file_count(len(files), minimum=1)
    for upload in files:
        validate_extension(upload.filename, service.ALLOWED_FORMATS)
    job = jobs.create_job()
    try:
        sources = save_uploads(files, job, service.ALLOWED_FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise
    return job, sources


@router.post("/to-pdf", status_code=202, response_model=JobResponse)
def images_to_pdf(
    files: Annotated[list[UploadFile], File()],
) -> JobResponse:
    """Crea un job que junta una o varias fotos en un PDF, una por pagina."""
    job, sources = _create_multi_file_job(files)
    snapshot = jobs.to_response(job)
    service.start_images_to_pdf(job, sources)
    return snapshot


@router.post("/to-docx", status_code=202, response_model=JobResponse)
def images_to_docx(
    files: Annotated[list[UploadFile], File()],
    language: Annotated[str | None, Form()] = None,
) -> JobResponse:
    """Crea un job que extrae con OCR el texto de las fotos a un DOCX editable."""
    ocr_language = service.validate_ocr_language(language)
    job, sources = _create_multi_file_job(files)
    snapshot = jobs.to_response(job)
    service.start_images_to_docx(job, sources, ocr_language)
    return snapshot
