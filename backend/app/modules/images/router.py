from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.core import jobs
from app.core.jobs import JobResponse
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
