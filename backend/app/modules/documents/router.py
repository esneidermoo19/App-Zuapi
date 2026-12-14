from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.core import jobs
from app.core.jobs import JobResponse
from app.modules.documents import service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/convert", status_code=202, response_model=JobResponse)
def convert_document(
    file: Annotated[UploadFile, File()],
) -> JobResponse:
    """Crea un job de conversion de documentos y responde 202 con el job en cola."""
    source_format = service.validate_source_extension(file.filename)
    target_format = service.TARGET_BY_SOURCE[source_format]

    job = jobs.create_job()
    try:
        source = service.save_upload(file, job)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    output_name = service.build_output_name(file.filename, target_format)
    snapshot = jobs.to_response(job)
    service.start_conversion(job, source, target_format, output_name)
    return snapshot
