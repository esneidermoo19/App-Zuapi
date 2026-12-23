import subprocess
import zipfile

import pymupdf
import pytest
from openpyxl import Workbook
from openpyxl.worksheet.pagebreak import Break, ColBreak

from app.core.config import settings
from app.modules.documents import service
from app.modules.documents.sheet_layout import fit_columns_to_page


def convert(client, wait_for_job, name, content):
    response = client.post(
        "/api/v1/documents/convert",
        files={"file": (name, content, "application/octet-stream")},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    return job_id, wait_for_job(client, job_id, timeout=90.0)


def convert_to_pdf(client, wait_for_job, name, content):
    job_id, final = convert(client, wait_for_job, name, content)
    assert final["status"] == "done", final
    download = client.get(f"/api/v1/jobs/{job_id}/download")
    assert ".pdf" in download.headers["content-disposition"]
    return pymupdf.open(stream=download.content, filetype="pdf")


def save_workbook(path, columns, rows=5, width=12, configure=None):
    workbook = Workbook()
    sheet = workbook.active
    for row in range(1, rows + 1):
        for column in range(1, columns + 1):
            sheet.cell(row, column, f"f{row}c{column}x")
    for column in range(1, columns + 1):
        sheet.column_dimensions[sheet.cell(1, column).column_letter].width = width
    if configure:
        configure(sheet)
    workbook.save(path)
    return path


def old_format(libreoffice, source, target):
    """Crea un .doc o .xls real a partir de su version moderna."""
    profile = source.parent / "perfil"
    subprocess.run(
        [
            libreoffice,
            "--headless",
            f"-env:UserInstallation={profile.as_uri()}",
            "--convert-to",
            target,
            "--outdir",
            str(source.parent),
            str(source),
        ],
        check=True,
        capture_output=True,
    )
    return source.with_suffix(f".{target}")


def test_excel_a_pdf_incluye_todas_las_hojas_visibles(
    client, tmp_path, libreoffice_calc, wait_for_job
):
    workbook = Workbook()
    workbook.active["A1"] = "Ventas de enero"
    workbook.create_sheet("Gastos")["A1"] = "Gastos de enero"
    hidden = workbook.create_sheet("Notas")
    hidden["A1"] = "Nota interna"
    hidden.sheet_state = "hidden"
    path = tmp_path / "ventas.xlsx"
    workbook.save(path)

    pdf = convert_to_pdf(client, wait_for_job, "ventas.xlsx", path.read_bytes())
    text = "".join(page.get_text() for page in pdf)
    assert "Ventas de enero" in text
    assert "Gastos de enero" in text
    assert "Nota interna" not in text


def test_doc_antiguo_a_pdf(client, sample_docx, libreoffice, wait_for_job):
    path = old_format(libreoffice, sample_docx, "doc")
    pdf = convert_to_pdf(client, wait_for_job, "carta.doc", path.read_bytes())
    assert "Documento de prueba" in pdf[0].get_text()


def test_xls_antiguo_ancho_a_pdf(client, tmp_path, libreoffice_calc, wait_for_job):
    source = save_workbook(tmp_path / "ventas.xlsx", columns=12)
    path = old_format(libreoffice_calc, source, "xls")
    pdf = convert_to_pdf(client, wait_for_job, "ventas.xls", path.read_bytes())
    assert len(pdf) == 1
    assert "f5c12x" in pdf[0].get_text()


def test_hoja_ancha_sale_horizontal_con_todas_sus_columnas(
    client, tmp_path, libreoffice_calc, wait_for_job
):
    path = save_workbook(tmp_path / "ancha.xlsx", columns=14, rows=80)
    pdf = convert_to_pdf(client, wait_for_job, "ancha.xlsx", path.read_bytes())
    for page in pdf:
        assert page.rect.width > page.rect.height
        text = page.get_text()
        rows = {word.split("c")[0] for word in text.split()}
        assert all(f"{row}c1x" in text and f"{row}c14x" in text for row in rows)


def test_hoja_demasiado_ancha_se_reparte_con_tamano_legible(
    client, tmp_path, libreoffice_calc, wait_for_job
):
    path = save_workbook(tmp_path / "enorme.xlsx", columns=60)
    pdf = convert_to_pdf(client, wait_for_job, "enorme.xlsx", path.read_bytes())
    assert len(pdf) > 1
    sizes = [
        span["size"]
        for page in pdf
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
    ]
    assert min(sizes) >= 4.5


def _fit_to_page(sheet):
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToHeight = 1


def _scale(sheet):
    sheet.page_setup.scale = 70


def _column_break(sheet):
    sheet.col_breaks = ColBreak()
    sheet.col_breaks.append(Break(id=3))


@pytest.mark.parametrize("configure", [_fit_to_page, _scale, _column_break])
def test_respeta_la_configuracion_de_impresion_propia(tmp_path, configure):
    path = save_workbook(tmp_path / "propia.xlsx", columns=20, configure=configure)
    adjusted = fit_columns_to_page(path)
    name = "xl/worksheets/sheet1.xml"
    with zipfile.ZipFile(path) as before, zipfile.ZipFile(adjusted) as after:
        assert before.read(name) == after.read(name)


@pytest.mark.parametrize("name", ["roto.docx", "roto.doc", "roto.xlsx", "roto.xls"])
def test_archivo_de_office_corrupto(client, libreoffice, wait_for_job, name):
    _, final = convert(client, wait_for_job, name, b"esto no es un archivo de Office")
    assert final["status"] == "failed"
    assert final["error"] == "invalid_file"


def test_word_con_extension_de_excel(client, sample_docx, libreoffice, wait_for_job):
    _, final = convert(client, wait_for_job, "falso.xlsx", sample_docx.read_bytes())
    assert final["error"] == "invalid_file"


@pytest.mark.parametrize("name", ["clave.docx", "clave.xlsx"])
def test_archivo_con_contrasena(client, libreoffice, wait_for_job, name):
    # Office guarda los archivos cifrados en un contenedor OLE con este flujo.
    content = (
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        + b"\0" * 512
        + "EncryptedPackage".encode("utf-16-le")
    )
    _, final = convert(client, wait_for_job, name, content)
    assert final["status"] == "failed"
    assert final["error"] == "password_protected"


def test_la_conversion_tarda_demasiado(client, tmp_path, sample_docx, monkeypatch, wait_for_job):
    slow = tmp_path / "soffice"
    slow.write_text("#!/bin/sh\nsleep 30\n")
    slow.chmod(0o755)
    monkeypatch.setattr(service, "_find_libreoffice", lambda: str(slow))
    monkeypatch.setattr(settings, "tool_timeout_seconds", 1)

    _, final = convert(client, wait_for_job, "lento.docx", sample_docx.read_bytes())
    assert final["status"] == "failed"
    assert final["error"] == "timeout"


def test_bomba_de_descompresion_en_un_excel(client, tmp_path, wait_for_job):
    path = save_workbook(tmp_path / "bomba.xlsx", columns=2)
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/media/relleno.bin", b"0" * (20 * 1024 * 1024))
    _, final = convert(client, wait_for_job, "bomba.xlsx", path.read_bytes())
    assert final["status"] == "failed"
    assert final["error"] == "file_too_complex"
