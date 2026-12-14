from app.core.config import settings


def post_document(client, name, content):
    return client.post(
        "/api/v1/documents/convert",
        files={"file": (name, content, "application/octet-stream")},
    )


def test_conversion_exitosa_pdf_a_docx(client, sample_pdf, wait_for_job):
    response = post_document(client, "informe.pdf", sample_pdf.read_bytes())
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"

    final = wait_for_job(client, job["job_id"])
    assert final["status"] == "done"

    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    assert ".docx" in download.headers["content-disposition"]
    assert download.content[:2] == b"PK"


def test_conversion_exitosa_docx_a_pdf(client, sample_docx, libreoffice, wait_for_job):
    response = post_document(client, "informe.docx", sample_docx.read_bytes())
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"

    final = wait_for_job(client, job["job_id"])
    assert final["status"] == "done"

    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    assert ".pdf" in download.headers["content-disposition"]
    assert download.content[:5] == b"%PDF-"


def test_formato_de_entrada_no_soportado(client):
    response = post_document(client, "nota.txt", b"hola")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_archivo_corrupto(client, wait_for_job):
    response = post_document(client, "roto.pdf", b"esto no es un pdf")
    assert response.status_code == 202

    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    contenido = b"0" * (2 * 1024 * 1024)
    response = post_document(client, "grande.pdf", contenido)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
