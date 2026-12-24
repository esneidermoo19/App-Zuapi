import io
import shutil

import pymupdf
import pytest
from docx import Document

from app.core.config import settings


@pytest.fixture
def tesseract():
    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract no esta instalado")


def text_photo(text: str) -> bytes:
    """Foto PNG con texto impreso grande, generada con PyMuPDF."""
    document = pymupdf.open()
    page = document.new_page(width=700, height=200)
    page.insert_text((30, 110), text, fontsize=36)
    data = page.get_pixmap(dpi=150).tobytes("png")
    document.close()
    return data


def plain_photo(color="green", mode="RGB", size=(60, 40), fmt="PNG") -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def post(client, endpoint, *files, data=None):
    return client.post(
        f"/api/v1/images/{endpoint}",
        files=[("files", (name, content, "application/octet-stream")) for name, content in files],
        data=data or {},
    )


def finished_download(client, response, wait_for_job, timeout=30.0):
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    final = wait_for_job(client, job["job_id"], timeout=timeout)
    assert final["status"] == "done", final
    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    return download


def docx_paragraphs(data: bytes) -> list[str]:
    return [p.text for p in Document(io.BytesIO(data)).paragraphs]


# --- Fotos a PDF ---


def test_una_foto_a_pdf(client, wait_for_job):
    response = post(client, "to-pdf", ("foto.jpg", plain_photo(fmt="JPEG")))
    download = finished_download(client, response, wait_for_job)
    assert ".pdf" in download.headers["content-disposition"]
    document = pymupdf.open(stream=download.content, filetype="pdf")
    assert document.page_count == 1
    document.close()


def test_varias_fotos_a_pdf_en_orden(client, wait_for_job):
    response = post(
        client,
        "to-pdf",
        ("1.jpg", plain_photo(size=(10, 10), fmt="JPEG")),
        ("2.png", plain_photo(size=(20, 20))),
        ("3.webp", plain_photo(size=(30, 30), fmt="WEBP")),
    )
    download = finished_download(client, response, wait_for_job)
    document = pymupdf.open(stream=download.content, filetype="pdf")
    assert [round(page.rect.width) for page in document] == [10, 20, 30]
    document.close()


def test_foto_con_transparencia_sobre_fondo_blanco(client, wait_for_job):
    response = post(client, "to-pdf", ("logo.png", plain_photo((255, 0, 0, 0), "RGBA")))
    download = finished_download(client, response, wait_for_job)
    document = pymupdf.open(stream=download.content, filetype="pdf")
    pixel = document[0].get_pixmap().pixel(5, 5)
    document.close()
    assert pixel == (255, 255, 255)


def noisy_image(width: int, height: int):
    """Imagen con detalle, para que el peso se parezca al de una foto real."""
    from PIL import Image

    noise = Image.effect_noise((width // 8, height // 8), 60).resize((width, height))
    return Image.merge("RGB", (noise, noise.rotate(180), noise))


def encoded(image, fmt: str, **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def test_foto_vertical_de_celular_sale_derecha(client, wait_for_job):
    from PIL import Image

    # Derecha es 60x80 con la mitad de arriba roja; se guarda acostada con orientacion EXIF 6.
    upright = Image.new("RGB", (60, 80), "blue")
    upright.paste("red", (0, 0, 60, 40))
    exif = Image.Exif()
    exif[0x0112] = 6
    photo = encoded(upright.transpose(Image.Transpose.ROTATE_90), "JPEG", exif=exif)

    response = post(client, "to-pdf", ("celular.jpg", photo))
    download = finished_download(client, response, wait_for_job)
    with pymupdf.open(stream=download.content, filetype="pdf") as document:
        page = document[0].get_pixmap()
    assert (page.width, page.height) == (60, 80)
    top, bottom = page.pixel(30, 10), page.pixel(30, 70)
    assert top[0] > 200 and top[2] < 50
    assert bottom[2] > 200 and bottom[0] < 50


@pytest.mark.parametrize("size", [(4000, 3000), (3000, 4000)])
def test_foto_grande_cabe_en_a4_sin_engordar(client, wait_for_job, size):
    photo = encoded(noisy_image(*size), "JPEG", quality=90)
    response = post(client, "to-pdf", ("grande.jpg", photo))
    download = finished_download(client, response, wait_for_job)
    with pymupdf.open(stream=download.content, filetype="pdf") as document:
        rect = document[0].rect
        _, _, width, height, *_ = document[0].get_images()[0]
    assert min(rect.width, rect.height) <= 595.5
    assert max(rect.width, rect.height) <= 842.5
    assert (rect.width > rect.height) == (size[0] > size[1])
    assert (width, height) == size
    assert len(download.content) < 1.5 * len(photo)


def test_captura_png_sin_perdida_ni_peso_extra(client, wait_for_job):
    from PIL import Image

    capture = Image.new("RGB", (1600, 1000), "white")
    capture.paste(noisy_image(400, 400), (100, 100))
    data = encoded(capture, "PNG")
    response = post(client, "to-pdf", ("captura.png", data))
    download = finished_download(client, response, wait_for_job)
    with pymupdf.open(stream=download.content, filetype="pdf") as document:
        pixmap = pymupdf.Pixmap(document, document[0].get_images()[0][0])
    assert pixmap.samples == capture.tobytes()
    assert len(download.content) < 2 * len(data)


@pytest.mark.parametrize("endpoint", ["to-pdf", "to-docx"])
def test_demasiados_archivos(client, endpoint):
    files = [(f"{n}.jpg", b"x") for n in range(settings.max_files_per_job + 1)]
    response = post(client, endpoint, *files)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "too_many_files"


@pytest.mark.parametrize("endpoint", ["to-pdf", "to-docx"])
def test_formato_no_soportado(client, endpoint):
    response = post(client, endpoint, ("nota.txt", b"hola"))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


@pytest.mark.parametrize("endpoint", ["to-pdf", "to-docx"])
def test_archivo_corrupto(client, endpoint, wait_for_job, tesseract):
    response = post(client, endpoint, ("rota.png", b"no es una imagen"))
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


@pytest.mark.parametrize("endpoint", ["to-pdf", "to-docx"])
def test_archivos_demasiado_grandes_en_total(client, endpoint, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    chunk = b"0" * (700 * 1024)
    response = post(client, endpoint, ("a.jpg", chunk), ("b.jpg", chunk))
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"


# --- Fotos a DOCX (OCR) ---


def test_una_foto_con_texto_a_docx(client, wait_for_job, tesseract):
    response = post(client, "to-docx", ("pagina.png", text_photo("Factura numero 2024")))
    download = finished_download(client, response, wait_for_job)
    assert ".docx" in download.headers["content-disposition"]
    text = " ".join(docx_paragraphs(download.content))
    assert "Factura" in text
    assert "2024" in text


def test_varias_fotos_una_pagina_por_foto(client, wait_for_job, tesseract):
    response = post(
        client,
        "to-docx",
        ("p1.png", text_photo("Primera pagina")),
        ("p2.png", text_photo("Segunda pagina")),
    )
    download = finished_download(client, response, wait_for_job)
    document = Document(io.BytesIO(download.content))
    text = "\n".join(p.text for p in document.paragraphs)
    assert text.index("Primera") < text.index("Segunda")
    assert 'w:type="page"' in document.element.xml


def test_elegir_idioma_ingles(client, wait_for_job, tesseract):
    response = post(
        client, "to-docx", ("page.png", text_photo("Hello world")), data={"language": "eng"}
    )
    download = finished_download(client, response, wait_for_job)
    assert "Hello" in " ".join(docx_paragraphs(download.content))


def test_idioma_no_soportado(client):
    response = post(client, "to-docx", ("pagina.jpg", b"x"), data={"language": "fra"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_language"


def test_foto_sin_texto(client, wait_for_job, tesseract):
    response = post(client, "to-docx", ("paisaje.png", plain_photo(size=(400, 300))))
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"], timeout=30.0)
    assert final["status"] == "failed"
    assert final["error"] == "no_text_found"
