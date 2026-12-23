import pymupdf
import pytest

from app.core.config import settings


def make_pdf(pages: int, rotation: int = 0) -> bytes:
    document = pymupdf.open()
    for number in range(1, pages + 1):
        page = document.new_page()
        page.insert_text((72, 72), f"pagina-{number}")
        page.set_rotation(rotation)
    document.set_toc([[1, f"Capitulo {n}", n] for n in range(1, pages + 1)])
    data = document.tobytes()
    document.close()
    return data


def post_organize(client, content, pages, name="informe.pdf"):
    return client.post(
        "/api/v1/pdf/organize",
        files={"file": (name, content, "application/pdf")},
        data={"pages": pages},
    )


@pytest.fixture
def organize(client, wait_for_job):
    """Organiza un PDF y devuelve la respuesta de la descarga."""

    def _organize(content, pages):
        response = post_organize(client, content, pages)
        assert response.status_code == 202
        assert response.json()["status"] == "queued"
        job_id = response.json()["job_id"]
        final = wait_for_job(client, job_id)
        assert final["status"] == "done", final
        return client.get(f"/api/v1/jobs/{job_id}/download")

    return _organize


def read_pages(data: bytes) -> list[tuple[str, int]]:
    with pymupdf.open(stream=data, filetype="pdf") as document:
        return [(page.get_text().strip(), page.rotation) for page in document]


def test_reordenar_paginas(organize):
    download = organize(make_pdf(3), "3,1,2")
    assert read_pages(download.content) == [("pagina-3", 0), ("pagina-1", 0), ("pagina-2", 0)]


def test_quitar_paginas_elimina_su_contenido(organize):
    download = organize(make_pdf(3), "1,3")
    assert [text for text, _ in read_pages(download.content)] == ["pagina-1", "pagina-3"]
    with pymupdf.open(stream=download.content, filetype="pdf") as document:
        streams = [
            document.xref_stream(xref)
            for xref in range(1, document.xref_length())
            if document.xref_is_stream(xref)
        ]
        # PyMuPDF escribe el texto en hexadecimal dentro del contenido de la pagina.
        assert any("pagina-1".encode().hex().encode() in stream for stream in streams)
        assert not any("pagina-2".encode().hex().encode() in stream for stream in streams)


def test_girar_paginas(organize):
    download = organize(make_pdf(2), "1:90,2")
    assert read_pages(download.content) == [("pagina-1", 90), ("pagina-2", 0)]


def test_girar_una_pagina_que_ya_estaba_girada(organize):
    download = organize(make_pdf(1, rotation=270), "1:180")
    assert [rotation for _, rotation in read_pages(download.content)] == [90]


def test_nombre_del_archivo(organize):
    download = organize(make_pdf(1), "1:90")
    assert "informe_organizado.pdf" in download.headers["content-disposition"]


@pytest.mark.parametrize("pages", ["", "abc", "0", "1:45", "1-3", "1,1", "1,", "9" * 5000])
def test_lista_de_paginas_mal_escrita(client, pages):
    response = post_organize(client, make_pdf(3), pages)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_pages"


def test_pagina_fuera_del_documento(client, wait_for_job):
    response = post_organize(client, make_pdf(2), "1,3")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "page_out_of_range"


def test_formato_no_soportado(client):
    response = post_organize(client, b"hola", "1", name="nota.docx")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_archivo_corrupto(client, wait_for_job):
    response = post_organize(client, b"esto no es un pdf", "1")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_pdf_con_demasiadas_paginas(client, wait_for_job, monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_pages", 2)
    response = post_organize(client, make_pdf(3), "1")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "failed"
    assert final["error"] == "file_too_complex"


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = post_organize(client, b"0" * (2 * 1024 * 1024), "1")
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
