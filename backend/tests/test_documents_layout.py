"""Maquetacion de la conversion PDF a DOCX (specs/documents/convert-documents.feature)."""

from __future__ import annotations

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from app.modules.documents.pdf_layout import MIN_PHOTO_BYTES, polish_docx
from app.modules.documents.service import _convert_pdf_to_docx

LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor "
    "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud "
    "exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. "
)


def convert(tmp_path, build_page):
    import pymupdf

    source = tmp_path / "entrada.pdf"
    document = pymupdf.open()
    build_page(document.new_page())
    document.save(str(source))
    document.close()
    destination = tmp_path / "salida.docx"
    assert _convert_pdf_to_docx(source, destination)
    return Document(str(destination))


def test_pdf_lado_a_lado_sin_columnas_de_seccion(tmp_path):
    import pymupdf

    def build(page):
        page.insert_textbox(pymupdf.Rect(50, 60, 290, 400), "COLUMNA IZQUIERDA. " + LOREM * 3)
        page.insert_textbox(pymupdf.Rect(310, 60, 550, 400), "COLUMNA DERECHA. " + LOREM * 3)

    document = convert(tmp_path, build)
    body = document.element.body

    assert not body.xpath(".//w:cols[@w:num>1]")
    assert all(section.start_type != 1 for section in document.sections)  # 1 = NEW_COLUMN

    tables = document.tables
    assert len(tables) == 1
    left, right = tables[0].rows[0].cells
    assert "COLUMNA IZQUIERDA" in left.text and "COLUMNA DERECHA" not in left.text
    assert "COLUMNA DERECHA" in right.text
    borders = tables[0]._tbl.tblPr.find(qn("w:tblBorders"))
    assert borders is not None
    assert all(edge.get(qn("w:val")) == "nil" for edge in borders)


def test_texto_alineado_sin_bordes_no_es_tabla(tmp_path):
    rows = [
        ("Descripcion", "Cant.", "Precio", "Total"),
        ("Martillo de una 16 oz", "2", "$25.000", "$50.000"),
        ("Caja de tornillos", "5", "$8.000", "$40.000"),
        ("Pintura blanca galon", "1", "$65.000", "$65.000"),
    ]

    def build(page):
        page.insert_text((50, 60), "Ferreteria El Martillo - Factura No. 000123", fontsize=14)
        for index, row in enumerate(rows):
            y = 110 + index * 18
            for x, value in zip((50, 300, 380, 470), row, strict=True):
                page.insert_text((x, y), value, fontsize=11)
        page.insert_text((50, 220), "Gracias por su compra.", fontsize=10)

    document = convert(tmp_path, build)

    assert document.tables == []
    assert "Martillo de una 16 oz" in "\n".join(p.text for p in document.paragraphs)


def test_tabla_con_bordes_conserva_anchos(tmp_path):

    edges = (60, 260, 340, 520)

    def build(page):
        top, row_height, rows = 80, 24, 3
        for x in edges:
            page.draw_line((x, top), (x, top + row_height * rows))
        for row in range(rows + 1):
            y = top + row * row_height
            page.draw_line((edges[0], y), (edges[-1], y))
        for row in range(rows):
            for col in range(3):
                page.insert_text(
                    (edges[col] + 4, top + row * row_height + 16), f"celda {row}-{col}"
                )

    document = convert(tmp_path, build)

    bordered = [t for t in document.tables if "celda 0-0" in t._tbl.xpath("string(.)")]
    assert bordered
    grid = [int(c.get(qn("w:w"))) for c in bordered[0]._tbl.tblGrid.findall(qn("w:gridCol"))]
    assert len(grid) == 3
    assert grid[0] > grid[1] * 2  # 200 pt frente a 80 pt en el PDF
    first_row = bordered[0]._tbl.findall(qn("w:tr"))[0]
    widths = [
        int(float(tc.tcPr.find(qn("w:tcW")).get(qn("w:w"))))
        for tc in first_row.findall(qn("w:tc"))
    ]
    assert grid == widths


@pytest.mark.parametrize(("private", "visible"), [("\uf0b7", "\u2022"), ("\uf0a7", "\u25aa")])
def test_vinetas_legibles(tmp_path, private, visible):
    path = tmp_path / "vinetas.docx"
    document = Document()
    paragraph = document.add_paragraph()
    bullet = paragraph.add_run(private)
    bullet.font.name = "Symbol"
    paragraph.add_run(" Primer punto")
    document.save(str(path))

    polish_docx(path)

    result = Document(str(path))
    assert result.paragraphs[0].text == f"{visible} Primer punto"
    assert result.paragraphs[0].runs[0].font.name is None


def test_imagen_con_texto_al_lado(tmp_path):
    import pymupdf

    image_path = tmp_path / "foto.png"
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 160), 0)
    pixmap.set_rect(pixmap.irect, (40, 90, 160))
    pixmap.save(str(image_path))

    def build(page):
        page.insert_image(pymupdf.Rect(50, 60, 170, 220), filename=str(image_path))
        page.insert_textbox(pymupdf.Rect(185, 60, 550, 220), "TEXTO AL LADO. " + LOREM * 2)
        page.insert_textbox(pymupdf.Rect(50, 240, 550, 400), "TEXTO DEBAJO. " + LOREM * 2)

    document = convert(tmp_path, build)
    body = document.element.body

    anchors = body.xpath(".//wp:anchor")
    assert len(anchors) == 1
    assert anchors[0].get("behindDoc") == "0"
    assert anchors[0].find(qn("wp:wrapSquare")) is not None
    assert not body.xpath(".//wp:inline")

    beside = next(p for p in document.paragraphs if p.text.startswith("TEXTO AL LADO"))
    assert (beside.paragraph_format.left_indent or 0) < Pt(20)
    assert any(p.text.startswith("TEXTO DEBAJO") for p in document.paragraphs)


def docx_images(document) -> list[bytes]:
    return [
        part.blob for part in document.part.package.iter_parts() if "/media/" in part.partname
    ]


def test_foto_grande_no_engorda_el_docx(tmp_path):
    import io

    import pymupdf
    from PIL import Image

    noise = Image.effect_noise((300, 200), 60).resize((2400, 1600))
    buffer = io.BytesIO()
    Image.merge("RGB", (noise, noise.rotate(180), noise)).save(buffer, "JPEG", quality=90)
    photo = buffer.getvalue()

    document = convert(
        tmp_path, lambda page: page.insert_image(pymupdf.Rect(72, 72, 372, 272), stream=photo)
    )

    (image,) = docx_images(document)
    assert Image.open(io.BytesIO(image)).size == (2400, 1600)
    assert (tmp_path / "salida.docx").stat().st_size < 1.5 * len(photo) + 50_000


def test_grafico_de_colores_planos_queda_sin_perdida(tmp_path):
    import io

    import pymupdf
    from PIL import Image, ImageDraw

    # Muchas barras finas: pesa mas del minimo, pero en JPEG no bajaria a la mitad.
    chart = Image.new("RGB", (2400, 1600), "white")
    draw = ImageDraw.Draw(chart)
    for x in range(0, 2400, 4):
        draw.rectangle((x, (x * 7919) % 1500, x + 1, 1599), fill=(x % 256, 80, 160))
    buffer = io.BytesIO()
    chart.save(buffer, "PNG")

    document = convert(
        tmp_path,
        lambda page: page.insert_image(
            pymupdf.Rect(72, 72, 372, 272), stream=buffer.getvalue()
        ),
    )

    (image,) = docx_images(document)
    assert len(image) > MIN_PHOTO_BYTES
    assert Image.open(io.BytesIO(image)).convert("RGB").tobytes() == chart.tobytes()
