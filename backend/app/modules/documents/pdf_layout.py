"""Ajustes de maquetacion para la conversion PDF a DOCX con pdf2docx.

pdf2docx, por defecto, produce documentos que se ven desordenados en Word:

- Cuando detecta contenido lado a lado (barra lateral, cabecera con dos
  bloques, texto a dos columnas) usa secciones de Word con columnas y saltos
  de columna. Word, Google Docs y LibreOffice los pintan distinto y el
  contenido acaba saltando de pagina o mezclado.
- Las "tablas de flujo" (texto alineado sin bordes) se convierten en tablas
  invisibles que descolocan el texto.
- Las vinetas llegan como caracteres privados de fuentes Symbol/Wingdings que
  se ven como cuadros.
- Las tablas con bordes guardan anchos de rejilla repartidos a partes iguales,
  y Word estira las columnas.

- Una imagen con texto al lado acababa metida dentro de una linea de texto,
  con el parrafo partido y un hueco enorme.
- Todas las imagenes se guardan en PNG, y las fotos multiplican el peso del Word.

Este modulo corrige esos puntos sin cambiar la API de conversion.
"""

from __future__ import annotations

import io
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

# Opciones de pdf2docx: sin tablas de flujo, que son la causa principal del
# texto descolocado. Las tablas con bordes se siguen detectando.
CONVERT_OPTIONS = {"parse_stream_table": False}

# Caracteres privados (PUA) de Symbol/Wingdings que se usan como vinetas.
BULLET_MAP = {
    "\uf0b7": "\u2022",  # Symbol: punto
    "\uf0a7": "\u25aa",  # Wingdings: cuadrado pequeno
    "\uf06e": "\u25a0",  # Wingdings: cuadrado
    "\uf0d8": "\u27a2",  # Wingdings: flecha
    "\uf076": "\u2756",  # Wingdings: rombo
    "\uf0fc": "\u2713",  # Wingdings: check
    "\uf0a8": "\u25a1",  # Wingdings: cuadrado vacio
    "\uf02d": "-",
    "\uf0be": "\u2014",
}

# Orden de hijos de w:tblPr segun el esquema de OOXML. Word puede dar el
# archivo por danado si no se respeta.
TBLPR_ORDER = [
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
    "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd",
    "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook", "tblCaption",
    "tblDescription",
]

# Separacion (pt) entre una imagen con texto al lado y ese texto.
WRAP_GAP_PT = 6.0

# Las imagenes PNG que pesan menos que esto se dejan como estan.
MIN_PHOTO_BYTES = 100 * 1024
PHOTO_JPEG_QUALITY = 90

_patched = False
_original_identify_floating_images = None
_original_extract_images = None


def _set_borderless_layout(table, widths: list[float]) -> None:
    """Tabla invisible de ancho fijo y sin margenes para colocar columnas."""
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        borders.append(element)
    tbl_pr.append(borders)
    margins = OxmlElement("w:tblCellMar")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:w"), "0")
        element.set(qn("w:type"), "dxa")
        margins.append(element)
    tbl_pr.append(margins)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)
    table.autofit = False
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Pt(width)
        for cell in column.cells:
            cell.width = Pt(width)


def _drop_leading_empty_paragraph(cell) -> None:
    """python-docx crea cada celda con un parrafo vacio; sobra si hay contenido."""
    children = cell._tc.xpath("./w:p|./w:tbl")
    first = children[0] if children else None
    if (
        len(children) > 1
        and first is not None
        and first.tag == qn("w:p")
        and not first.xpath("string(.)")
        and not first.xpath(".//w:drawing")
    ):
        first.getparent().remove(first)


def _sections_make_docx(self, doc) -> None:
    """Sustituye a ``pdf2docx.layout.Sections.make_docx``.

    Escribe todas las zonas de la pagina en el flujo normal del documento.
    Una zona de una columna va como parrafos; una zona de dos columnas va como
    una tabla invisible de dos celdas, que se ve igual en cualquier editor.
    """
    from pdf2docx.common import constants
    from pdf2docx.common.docx import reset_paragraph_format

    if not self:
        return
    first_paragraph = len(doc.paragraphs)
    wrapped = [
        image for image in self.parent.float_images if getattr(image, "zuapi_wrap_text", False)
    ]
    for index, section in enumerate(self):
        if index or section.before_space > constants.MINOR_DIST:
            spacer = doc.add_paragraph()
            height = max(min(section.before_space, 11), constants.MIN_LINE_SPACING)
            paragraph_format = reset_paragraph_format(spacer, line_spacing=Pt(height))
            paragraph_format.space_after = Pt(max(section.before_space - height, 0))
        if len(section) == 1:
            _release_indents_beside_images(section[0].blocks, wrapped)
            section[0].blocks.make_docx(doc)
            continue
        widths = [column.bbox[2] - column.bbox[0] for column in section]
        table = doc.add_table(rows=1, cols=len(section))
        _set_borderless_layout(table, widths)
        for cell, column in zip(table.rows[0].cells, section, strict=True):
            column.blocks.make_docx(cell)
            _drop_leading_empty_paragraph(cell)
    if len(doc.paragraphs) <= first_paragraph:
        doc.add_paragraph()
    for image in self.parent.float_images:
        anchor_paragraph = doc.paragraphs[first_paragraph]
        image.make_docx(anchor_paragraph)
        if getattr(image, "zuapi_wrap_text", False):
            _wrap_text_around(anchor_paragraph)


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _identify_wrapped_images(self, float_image_ignorable_gap: float):
    """Sustituye a ``Blocks._identify_floating_images``.

    Ademas de las imagenes que se solapan con texto (las del original), saca
    del flujo las imagenes que tienen texto al lado. Si se quedan en el
    flujo, pdf2docx las mete dentro de una linea de texto y el parrafo queda
    partido con un hueco enorme. Fuera del flujo se colocan como imagen
    flotante con el texto rodeandola.
    """
    from pdf2docx.image.ImageBlock import ImageBlock

    _original_identify_floating_images(self, float_image_ignorable_gap)

    lines = list(self._instances)
    text_lines = [line for line in lines if not line.image_spans and line.bbox.get_area()]
    for line in lines:
        if not line.image_spans or len(line.spans) != 1 or not line.bbox.get_area():
            continue
        x0, y0, x1, y1 = line.bbox
        beside = any(
            _overlap(y0, y1, other.bbox[1], other.bbox[3])
            > 0.5 * (other.bbox[3] - other.bbox[1])
            and _overlap(x0, x1, other.bbox[0], other.bbox[2]) == 0
            for other in text_lines
        )
        if not beside:
            continue
        image = ImageBlock().from_image(line.spans[0])
        image.set_float_image_block()
        image.zuapi_wrap_text = True
        self._floating_image_blocks.append(image)
        line.update_bbox((0, 0, 0, 0))
    return self


def _release_indents_beside_images(blocks, images) -> None:
    """Quita la sangria que pdf2docx pone al texto que esta al lado de una imagen.

    Con la imagen flotante, Word ya aparta el texto; si ademas se deja la
    sangria, el texto queda corrido el doble y no ocupa el ancho de la pagina
    cuando termina la imagen.
    """
    for block in blocks:
        if not getattr(block, "is_text_block", False):
            continue
        bx0, by0, bx1, by1 = block.bbox
        for image in images:
            ix0, iy0, ix1, iy1 = image.bbox
            if not _overlap(by0, by1, iy0, iy1):
                continue
            if bx0 >= ix1 - 1:
                block.left_space = max(0.0, round(bx0 - ix1 - WRAP_GAP_PT, 1))
            elif bx1 <= ix0 + 1:
                block.right_space = max(0.0, round(ix0 - bx1 - WRAP_GAP_PT, 1))


def _wrap_text_around(paragraph) -> None:
    """Convierte la ultima imagen flotante del parrafo en 'cuadrado' con texto alrededor."""
    anchors = paragraph._p.xpath(".//wp:anchor")
    if not anchors:
        return
    anchor = anchors[-1]
    anchor.set("behindDoc", "0")
    gap = str(int(Pt(WRAP_GAP_PT)))
    anchor.set("distL", gap)
    anchor.set("distR", gap)
    anchor.set("distB", gap)
    wrap_none = anchor.find(qn("wp:wrapNone"))
    if wrap_none is not None:
        wrap_square = OxmlElement("wp:wrapSquare")
        wrap_square.set("wrapText", "bothSides")
        wrap_none.addprevious(wrap_square)
        anchor.remove(wrap_none)


def _lighten_photo(png: bytes) -> bytes:
    """Pasa a JPEG una imagen opaca si asi pesa menos de la mitad.

    Las fotos bajan mucho mas que eso; los graficos y capturas, que en JPEG perderian
    nitidez, comprimen bien en PNG y se quedan sin perdida.
    """
    from PIL import Image

    if len(png) < MIN_PHOTO_BYTES:
        return png
    with Image.open(io.BytesIO(png)) as image:
        if image.mode not in ("RGB", "L"):
            return png
        buffer = io.BytesIO()
        image.save(
            buffer,
            format="JPEG",
            quality=PHOTO_JPEG_QUALITY,
            icc_profile=image.info.get("icc_profile"),
        )
    jpeg = buffer.getvalue()
    return jpeg if len(jpeg) * 2 < len(png) else png


def _extract_light_images(self, *args, **kwargs):
    """Envuelve ``ImagesExtractor.extract_images`` para aligerar las fotos."""
    images = _original_extract_images(self, *args, **kwargs)
    for image in images:
        image["image"] = _lighten_photo(image["image"])
    return images


def apply_patches() -> None:
    """Aplica una sola vez los reemplazos de maquetacion y de imagenes."""
    global _patched
    if _patched:
        return
    global _original_identify_floating_images, _original_extract_images
    from pdf2docx.image.ImagesExtractor import ImagesExtractor
    from pdf2docx.layout.Blocks import Blocks
    from pdf2docx.layout.Sections import Sections

    Sections.make_docx = _sections_make_docx
    _original_identify_floating_images = Blocks._identify_floating_images
    Blocks._identify_floating_images = _identify_wrapped_images
    _original_extract_images = ImagesExtractor.extract_images
    ImagesExtractor.extract_images = _extract_light_images
    _patched = True


def _fix_bullets(body) -> None:
    for text in body.iter(qn("w:t")):
        value = text.text or ""
        if any(char in BULLET_MAP for char in value):
            text.text = "".join(BULLET_MAP.get(char, char) for char in value)
            run = text.getparent()
            run_pr = run.find(qn("w:rPr"))
            fonts = run_pr.find(qn("w:rFonts")) if run_pr is not None else None
            if fonts is not None:
                run_pr.remove(fonts)


def _fix_table_grid(tbl) -> None:
    """Copia el ancho real de las celdas a la rejilla de la tabla."""
    grid = tbl.find(qn("w:tblGrid"))
    if grid is None:
        return
    grid_cols = grid.findall(qn("w:gridCol"))
    widths: list[int | None] = [None] * len(grid_cols)
    for row in tbl.findall(qn("w:tr")):
        position = 0
        for cell in row.findall(qn("w:tc")):
            cell_pr = cell.find(qn("w:tcPr"))
            span_el = cell_pr.find(qn("w:gridSpan")) if cell_pr is not None else None
            span = int(span_el.get(qn("w:val"))) if span_el is not None else 1
            width_el = cell_pr.find(qn("w:tcW")) if cell_pr is not None else None
            if (
                span == 1
                and width_el is not None
                and width_el.get(qn("w:type")) == "dxa"
                and position < len(widths)
                and widths[position] is None
            ):
                widths[position] = int(float(width_el.get(qn("w:w"))))
            position += span
    if any(width is None for width in widths):
        return
    for grid_col, width in zip(grid_cols, widths, strict=True):
        grid_col.set(qn("w:w"), str(width))


def _fix_table_properties(tbl) -> None:
    tbl_pr = tbl.find(qn("w:tblPr"))
    if tbl_pr is None:
        return
    indent = tbl_pr.find(qn("w:tblInd"))
    if indent is not None and indent.get(qn("w:w")) is not None:
        indent.set(qn("w:w"), str(round(float(indent.get(qn("w:w"))))))
    order = {f"{{{tbl_pr.nsmap['w']}}}{name}": i for i, name in enumerate(TBLPR_ORDER)}
    children = sorted(tbl_pr, key=lambda child: order.get(child.tag, len(order)))
    for child in children:
        tbl_pr.append(child)


def polish_docx(path: Path) -> None:
    """Retoca el DOCX generado: vinetas legibles y tablas con anchos reales."""
    document = Document(str(path))
    body = document.element.body
    _fix_bullets(body)
    for tbl in body.iter(qn("w:tbl")):
        _fix_table_grid(tbl)
        _fix_table_properties(tbl)
    document.save(str(path))
