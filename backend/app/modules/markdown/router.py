from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.core import jobs
from app.core.jobs import JobResponse
from app.core.uploads import safe_stem, save_uploads, validate_extension
from app.modules.markdown import service

router = APIRouter(prefix="/markdown", tags=["markdown"])


@router.post("/convert", status_code=202, response_model=JobResponse)
def convert_markdown(
    file: Annotated[UploadFile, File()],
) -> JobResponse:
    """Crea un job que convierte un XLSX, PDF o DOCX a Markdown."""
    validate_extension(file.filename, service.ALLOWED_FORMATS)

    job = jobs.create_job()
    try:
        (source,) = save_uploads([file], job, service.ALLOWED_FORMATS)
    except Exception:
        jobs.delete_job(job.job_id)
        raise

    snapshot = jobs.to_response(job)
    service.start_conversion(job, source, f"{safe_stem(file.filename, 'documento')}.md")
    return snapshot
