from app.core.config import settings


def post_image(client, name, content):
    return client.post(
        "/api/v1/images/remove-background",
        files={"file": (name, content, "image/png")},
    )


def test_quitado_de_fondo_exitoso(client, sample_png, rembg, wait_for_job):
    response = post_image(client, "foto.png", sample_png.read_bytes())
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"

    final = wait_for_job(client, job["job_id"], timeout=180.0)
    assert final["status"] == "done"

    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    assert ".png" in download.headers["content-disposition"]
    assert download.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_formato_de_entrada_no_soportado(client):
    response = post_image(client, "nota.txt", b"hola")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_archivo_corrupto(client, wait_for_job):
    response = post_image(client, "rota.png", b"esto no es una imagen")
    assert response.status_code == 202

    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    contenido = b"0" * (2 * 1024 * 1024)
    response = post_image(client, "grande.png", contenido)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
