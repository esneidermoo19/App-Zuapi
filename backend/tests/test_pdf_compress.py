import io

import pymupdf
import pytest

from app.core.config import settings
from app.modules.pdf import service


@pytest.fixture(scope="module")
def heavy_pdf() -> bytes:
    """Una pagina A5 con una imagen con textura a 300 ppp y texto real encima."""
    from PIL import Image

    noise = Image.effect_noise((1240, 1748), 40).convert("RGB")
    buffer = io.BytesIO()
    noise.save(buffer, format="JPEG", quality=95)
    document = pymupdf.open()
    page = document.new_page(width=420, height=595)
    page.insert_image(page.rect, stream=buffer.getvalue())
    page.insert_text((72, 72), "Contrato de prueba")
    page.insert_link(
        {
            "kind": pymupdf.LINK_URI,
            "from": pymupdf.Rect(70, 60, 200, 80),
            "uri": "https://example.com/",
        }
    )
    document.new_page().insert_text((72, 72), "Segunda pagina")
    document.set_toc([[1, "Inicio", 1], [1, "Final", 2]])
    data = document.tobytes()
    document.close()
    return data


def post_compress(client, name, content, level=None):
    return client.post(
        "/api/v1/pdf/compress",
        files={"file": (name, content, "application/pdf")},
        data={"level": level} if level is not None else {},
    )


def finish(client, response, wait_for_job):
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    return wait_for_job(client, response.json()["job_id"])


def compressed(client, wait_for_job, content, level=None) -> bytes:
    job = finish(client, post_compress(client, "escaneo.pdf", content, level), wait_for_job)
    assert job["status"] == "done", job
    download = client.get(job["download_url"])
    assert job["result_size"] == len(download.content)
    assert "escaneo_comprimido.pdf" in download.headers["content-disposition"]
    return download.content


def test_comprimir_imagenes_pesadas(client, wait_for_job, heavy_pdf):
    assert len(compressed(client, wait_for_job, heavy_pdf)) < len(heavy_pdf) / 2


def test_comprimir_mas_nivel_pesa_menos(client, wait_for_job, heavy_pdf):
    low, medium, high = (
        len(compressed(client, wait_for_job, heavy_pdf, level))
        for level in ("low", "medium", "high")
    )
    assert len(heavy_pdf) > low > medium > high


def test_comprimir_conserva_texto_enlaces_y_marcadores(client, wait_for_job, heavy_pdf):
    result = pymupdf.open(stream=compressed(client, wait_for_job, heavy_pdf), filetype="pdf")
    assert [page.get_text().strip() for page in result] == ["Contrato de prueba", "Segunda pagina"]
    assert [link["uri"] for link in result[0].get_links()] == ["https://example.com/"]
    assert [entry[1] for entry in result.get_toc()] == ["Inicio", "Final"]
    assert len(result[0].get_images()) == 1
    result.close()


def test_comprimir_pdf_ya_optimizado_devuelve_el_original(client, wait_for_job):
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Solo texto")
    data = document.tobytes()
    document.close()
    optimized = compressed(client, wait_for_job, data)
    assert len(optimized) < len(data)
    assert compressed(client, wait_for_job, optimized) == optimized


def test_comprimir_nivel_no_soportado(client, sample_pdf):
    response = post_compress(client, "informe.pdf", sample_pdf.read_bytes(), "extremo")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_level"


def test_comprimir_pdf_con_contrasena(client, wait_for_job):
    document = pymupdf.open()
    document.new_page()
    data = document.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secreta", owner_pw="secreta"
    )
    document.close()
    job = finish(client, post_compress(client, "privado.pdf", data), wait_for_job)
    assert (job["status"], job["error"]) == ("failed", "password_protected")


def test_comprimir_tarda_demasiado(client, wait_for_job, sample_pdf, monkeypatch):
    monkeypatch.setattr(service, "COMPRESS_TIMEOUT_SECONDS", 0.001)
    job = finish(client, post_compress(client, "a.pdf", sample_pdf.read_bytes()), wait_for_job)
    assert (job["status"], job["error"]) == ("failed", "timeout")


def test_comprimir_formato_no_soportado(client):
    response = post_compress(client, "nota.docx", b"PK")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_comprimir_archivo_corrupto(client, wait_for_job):
    job = finish(client, post_compress(client, "roto.pdf", b"esto no es un pdf"), wait_for_job)
    assert (job["status"], job["error"]) == ("failed", "invalid_file")


def test_comprimir_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = post_compress(client, "grande.pdf", b"0" * (2 * 1024 * 1024))
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
