import io
import zipfile

import pymupdf
import pytest

from app.core.config import settings


def make_pdf(pages: int, label: str = "p") -> bytes:
    document = pymupdf.open()
    for number in range(1, pages + 1):
        page = document.new_page()
        page.insert_text((72, 72), f"{label}{number}")
    data = document.tobytes()
    document.close()
    return data


def page_texts(data: bytes) -> list[str]:
    document = pymupdf.open(stream=data, filetype="pdf")
    texts = [page.get_text().strip() for page in document]
    document.close()
    return texts


def page_count(data: bytes) -> int:
    return len(page_texts(data))


@pytest.fixture
def jpg_bytes():
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "blue").save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.fixture
def png_bytes():
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGBA", (30, 40), (255, 0, 0, 0)).save(buffer, format="PNG")
    return buffer.getvalue()


def post_merge(client, *files):
    return client.post(
        "/api/v1/pdf/merge",
        files=[("files", (name, content, "application/octet-stream")) for name, content in files],
    )


def post_split(client, name, content, ranges=None):
    data = {"ranges": ranges} if ranges is not None else {}
    return client.post(
        "/api/v1/pdf/split",
        files={"file": (name, content, "application/pdf")},
        data=data,
    )


def finished_download(client, response, wait_for_job):
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    final = wait_for_job(client, job["job_id"])
    assert final["status"] == "done", final
    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    return download


# --- Unir ---


def test_unir_dos_pdf(client, wait_for_job):
    response = post_merge(client, ("a.pdf", make_pdf(2, "a")), ("b.pdf", make_pdf(3, "b")))
    download = finished_download(client, response, wait_for_job)
    assert ".pdf" in download.headers["content-disposition"]
    assert page_texts(download.content) == ["a1", "a2", "b1", "b2", "b3"]


def test_unir_pdf_con_fotos(client, wait_for_job, jpg_bytes, png_bytes):
    response = post_merge(
        client, ("a.pdf", make_pdf(2)), ("foto.jpg", jpg_bytes), ("captura.png", png_bytes)
    )
    download = finished_download(client, response, wait_for_job)
    document = pymupdf.open(stream=download.content, filetype="pdf")
    assert document.page_count == 4
    assert len(document[2].get_images()) == 1
    assert len(document[3].get_images()) == 1
    document.close()


@pytest.mark.parametrize("name", ["x.jpg", "x.jpeg", "x.png", "x.webp", "x.pdf"])
def test_formatos_admitidos_al_unir(client, name):
    response = post_merge(client, ("a.pdf", make_pdf(1)), (name, b"contenido"))
    assert response.status_code == 202


def test_unir_menos_de_dos_archivos(client):
    response = post_merge(client, ("a.pdf", make_pdf(1)))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "not_enough_files"


def test_unir_demasiados_archivos(client):
    files = [(f"{n}.pdf", b"x") for n in range(settings.max_files_per_job + 1)]
    response = post_merge(client, *files)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "too_many_files"


def test_unir_formato_no_soportado(client):
    response = post_merge(client, ("a.pdf", make_pdf(1)), ("nota.txt", b"hola"))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_unir_pdf_con_contrasena(client, protected_pdf, wait_for_job):
    response = post_merge(client, ("a.pdf", make_pdf(1)), ("b.pdf", protected_pdf))
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "password_protected"


def test_unir_archivo_corrupto(client, wait_for_job):
    response = post_merge(client, ("a.pdf", make_pdf(1)), ("roto.pdf", b"esto no es un pdf"))
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_unir_archivos_demasiado_grandes_en_total(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    chunk = b"0" * (700 * 1024)
    response = post_merge(client, ("a.pdf", chunk), ("b.pdf", chunk))
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"


# --- Dividir ---


def zip_entries(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_dividir_por_cada_pagina(client, wait_for_job):
    response = post_split(client, "informe.pdf", make_pdf(3))
    download = finished_download(client, response, wait_for_job)
    assert ".zip" in download.headers["content-disposition"]
    entries = zip_entries(download.content)
    assert len(entries) == 3
    assert all(page_count(content) == 1 for content in entries.values())


def test_dividir_por_rangos(client, wait_for_job):
    response = post_split(client, "informe.pdf", make_pdf(10), "1-3,4-10")
    download = finished_download(client, response, wait_for_job)
    entries = zip_entries(download.content)
    assert [page_count(entries[name]) for name in sorted(entries)] == [3, 7]


def test_dividir_rangos_con_paginas_sueltas(client, wait_for_job):
    response = post_split(client, "informe.pdf", make_pdf(10), "1,5-6,10")
    download = finished_download(client, response, wait_for_job)
    entries = zip_entries(download.content)
    assert [
        page_count(entries[name]) for name in ("informe_1.pdf", "informe_5-6.pdf", "informe_10.pdf")
    ] == [1, 2, 1]


def test_dividir_nombres_del_zip(client, wait_for_job):
    response = post_split(client, "informe.pdf", make_pdf(10), "1-3,4-10")
    download = finished_download(client, response, wait_for_job)
    assert set(zip_entries(download.content)) == {"informe_1-3.pdf", "informe_4-10.pdf"}


@pytest.mark.parametrize("ranges", ["3-1,abc", "0-2", "1-", "1;2"])
def test_dividir_rangos_mal_escritos(client, ranges):
    response = post_split(client, "informe.pdf", make_pdf(3), ranges)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_ranges"


def test_dividir_rango_fuera_del_documento(client, wait_for_job):
    response = post_split(client, "informe.pdf", make_pdf(5), "4-8")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "page_out_of_range"


def test_dividir_formato_no_soportado(client):
    response = post_split(client, "nota.docx", b"PK")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_dividir_pdf_con_contrasena(client, protected_pdf, wait_for_job):
    response = post_split(client, "privado.pdf", protected_pdf)
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "password_protected"


def test_dividir_archivo_corrupto(client, wait_for_job):
    response = post_split(client, "roto.pdf", b"esto no es un pdf")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_dividir_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = post_split(client, "grande.pdf", b"0" * (2 * 1024 * 1024))
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
