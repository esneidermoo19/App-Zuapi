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

    final = wait_for_job(client, job["job_id"], timeout=60.0)
    assert final["status"] == "done"

    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    assert ".pdf" in download.headers["content-disposition"]
    assert download.content[:5] == b"%PDF-"


def test_conversiones_simultaneas_docx_a_pdf(client, sample_docx, libreoffice, wait_for_job):
    first = post_document(client, "a.docx", sample_docx.read_bytes())
    second = post_document(client, "b.docx", sample_docx.read_bytes())
    assert first.status_code == 202
    assert second.status_code == 202

    first_final = wait_for_job(client, first.json()["job_id"], timeout=60.0)
    second_final = wait_for_job(client, second.json()["job_id"], timeout=60.0)
    assert first_final["status"] == "done"
    assert second_final["status"] == "done"

    first_download = client.get(f"/api/v1/jobs/{first.json()['job_id']}/download")
    second_download = client.get(f"/api/v1/jobs/{second.json()['job_id']}/download")
    assert first_download.status_code == 200
    assert second_download.status_code == 200


def test_conversion_docx_a_pdf_con_storage_relativo(
    tmp_path, monkeypatch, client, sample_docx, libreoffice, wait_for_job
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(settings, "storage_dir", "storage")

    response = post_document(client, "informe.docx", sample_docx.read_bytes())
    assert response.status_code == 202

    final = wait_for_job(client, response.json()["job_id"], timeout=60.0)
    assert final["status"] == "done"

    download = client.get(f"/api/v1/jobs/{response.json()['job_id']}/download")
    assert download.status_code == 200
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


def test_pdf_con_contrasena(client, sample_pdf, wait_for_job):
    import pymupdf

    with pymupdf.open(str(sample_pdf)) as document:
        protected = document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="clave", owner_pw="clave"
        )
    response = post_document(client, "privado.pdf", protected)
    assert response.status_code == 202

    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "password_protected"


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    contenido = b"0" * (2 * 1024 * 1024)
    response = post_document(client, "grande.pdf", contenido)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
