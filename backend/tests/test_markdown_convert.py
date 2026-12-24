import io

import pymupdf
from docx import Document
from openpyxl import Workbook

from app.core.config import settings


def post_markdown(client, name, content):
    return client.post(
        "/api/v1/markdown/convert",
        files={"file": (name, content, "application/octet-stream")},
    )


def finished_markdown(client, response, wait_for_job) -> str:
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    final = wait_for_job(client, job["job_id"], timeout=30.0)
    assert final["status"] == "done", final
    download = client.get(f"/api/v1/jobs/{job['job_id']}/download")
    assert download.status_code == 200
    assert ".md" in download.headers["content-disposition"]
    return download.content.decode("utf-8")


def docx_bytes() -> bytes:
    document = Document()
    document.add_heading("Informe anual", level=1)
    document.add_paragraph("Resultados del proyecto.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def xlsx_bytes() -> bytes:
    workbook = Workbook()
    ventas = workbook.active
    ventas.title = "Ventas"
    ventas.append(["Producto", "Total"])
    ventas.append(["Cafe", 120])
    gastos = workbook.create_sheet("Gastos")
    gastos.append(["Concepto", "Valor"])
    gastos.append(["Luz", 40])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def pdf_bytes(text: str | None) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((72, 72), text)
    else:
        page.draw_rect(pymupdf.Rect(50, 50, 200, 200), color=(0, 0, 0), fill=(0.5, 0.5, 0.5))
    data = document.tobytes()
    document.close()
    return data


def test_word_a_markdown(client, wait_for_job):
    markdown = finished_markdown(
        client, post_markdown(client, "informe.docx", docx_bytes()), wait_for_job
    )
    assert "# Informe anual" in markdown
    assert "Resultados del proyecto." in markdown


def test_excel_a_markdown_una_seccion_por_hoja(client, wait_for_job):
    markdown = finished_markdown(
        client, post_markdown(client, "datos.xlsx", xlsx_bytes()), wait_for_job
    )
    assert "## Ventas" in markdown
    assert "## Gastos" in markdown
    assert markdown.index("## Ventas") < markdown.index("## Gastos")
    assert "| Producto | Total |" in markdown
    assert "| Cafe | 120 |" in markdown


def test_pdf_a_markdown(client, wait_for_job):
    content = pdf_bytes("Texto del informe en PDF")
    markdown = finished_markdown(
        client, post_markdown(client, "informe.pdf", content), wait_for_job
    )
    assert "Texto del informe en PDF" in markdown


def test_pdf_escaneado_sin_texto(client, wait_for_job):
    response = post_markdown(client, "escaneo.pdf", pdf_bytes(None))
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"], timeout=30.0)
    assert final["status"] == "failed"
    assert final["error"] == "no_text_found"


def test_formato_no_soportado(client):
    response = post_markdown(client, "nota.txt", b"hola")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_pdf_con_contrasena(client, protected_pdf, wait_for_job):
    response = post_markdown(client, "privado.pdf", protected_pdf)
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"], timeout=30.0)
    assert final["status"] == "failed"
    assert final["error"] == "password_protected"


def test_archivo_corrupto(client, wait_for_job):
    response = post_markdown(client, "roto.xlsx", b"esto no es un excel")
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"], timeout=30.0)
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = post_markdown(client, "grande.pdf", b"0" * (2 * 1024 * 1024))
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
