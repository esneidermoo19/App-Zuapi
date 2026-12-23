"""Ajuste de pagina de un XLSX para que sus columnas no salgan partidas en el PDF.

Una hoja sin configuracion de impresion se imprime al 100 % y en vertical, asi que las
columnas que no caben acaban en paginas sueltas. Aqui se edita solo la configuracion de
pagina dentro del XLSX; el resto del archivo (graficos, imagenes, estilos) queda intacto.
"""

from __future__ import annotations

import math
import re
import zipfile
from pathlib import Path

from lxml import etree

# Ancho util en puntos de una hoja carta o A4 con margenes normales.
PORTRAIT_WIDTH = 490.0
LANDSCAPE_WIDTH = 690.0

# Por debajo de esta escala el texto de 11 pt deja de leerse bien.
MIN_SCALE = 0.45

DEFAULT_COLUMN_WIDTH = 8.43

# Hojas enormes: leer su XML entero en memoria costaria mas de lo que aporta el ajuste.
MAX_SHEET_BYTES = 150 * 1024 * 1024

# Elementos que, segun el esquema de SpreadsheetML, van despues de <pageSetup>.
AFTER_PAGE_SETUP = {
    "headerFooter", "rowBreaks", "colBreaks", "customProperties", "cellWatches",
    "ignoredErrors", "smartTags", "drawing", "legacyDrawing", "legacyDrawingHF",
    "drawingHF", "picture", "oleObjects", "controls", "webPublishItems", "tableParts",
    "extLst",
}  # fmt: skip



def fit_columns_to_page(source: Path) -> Path:
    """Devuelve una copia del XLSX lista para imprimir, o el original si no se puede ajustar."""
    destination = source.with_name(f"{source.stem}_print.xlsx")
    try:
        with (
            zipfile.ZipFile(source) as original,
            zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as adjusted,
        ):
            for item in original.infolist():
                data = original.read(item)
                if (
                    re.fullmatch(r"xl/worksheets/[^/]+\.xml", item.filename)
                    and item.file_size <= MAX_SHEET_BYTES
                ):
                    data = _fit_sheet(data)
                adjusted.writestr(item.filename, data)
    except Exception:
        # El ajuste es cosmetico: si falla, se imprime el archivo tal como llego.
        destination.unlink(missing_ok=True)
        return source
    return destination


def _fit_sheet(data: bytes) -> bytes:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    root = etree.fromstring(data, parser)
    namespace = f"{{{etree.QName(root).namespace}}}"
    if _has_own_print_layout(root, namespace):
        return data

    width = _used_width(root, namespace)
    setup = root.find(f"{namespace}pageSetup")
    if setup is None:
        setup = etree.Element(f"{namespace}pageSetup")
        _insert_before(root, setup, AFTER_PAGE_SETUP)
    if width > PORTRAIT_WIDTH:
        setup.set("orientation", "landscape")
    available = LANDSCAPE_WIDTH if setup.get("orientation") == "landscape" else PORTRAIT_WIDTH
    setup.set("fitToWidth", str(max(1, math.ceil(width * MIN_SCALE / available))))
    setup.set("fitToHeight", "0")

    properties = root.find(f"{namespace}sheetPr")
    if properties is None:
        properties = etree.Element(f"{namespace}sheetPr")
        root.insert(0, properties)
    flag = properties.find(f"{namespace}pageSetUpPr")
    if flag is None:
        flag = etree.SubElement(properties, f"{namespace}pageSetUpPr")
    flag.set("fitToPage", "1")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _has_own_print_layout(root: etree._Element, namespace: str) -> bool:
    """Indica si el autor ya decidio como se imprime la hoja."""
    flag = root.find(f"{namespace}sheetPr/{namespace}pageSetUpPr")
    if flag is not None and flag.get("fitToPage") in ("1", "true"):
        return True
    setup = root.find(f"{namespace}pageSetup")
    if setup is not None and setup.get("scale", "100") != "100":
        return True
    return root.find(f"{namespace}colBreaks/{namespace}brk") is not None


def _used_width(root: etree._Element, namespace: str) -> float:
    """Ancho en puntos desde la columna A hasta la ultima con contenido."""
    last = 0
    for row in root.iterfind(f"{namespace}sheetData/{namespace}row"):
        position = 0
        for cell in row.iterfind(f"{namespace}c"):
            reference = cell.get("r")
            position = _column_number(reference) if reference else position + 1
            if len(cell):
                last = max(last, position)

    sheet_format = root.find(f"{namespace}sheetFormatPr")
    default = DEFAULT_COLUMN_WIDTH
    if sheet_format is not None:
        default = float(sheet_format.get("defaultColWidth", default))
    total = last * _points(default)
    for column in root.iterfind(f"{namespace}cols/{namespace}col"):
        first, end = int(column.get("min")), min(int(column.get("max")), last)
        if end < first:
            continue
        hidden = column.get("hidden") in ("1", "true")
        width = 0.0 if hidden else _points(float(column.get("width", default)))
        total += (end - first + 1) * (width - _points(default))
    return total


def _points(characters: float) -> float:
    """Pasa el ancho de columna de Excel (caracteres) a puntos: 7 px por caracter a 96 ppp."""
    return characters * 7 * 0.75


def _column_number(reference: str) -> int:
    number = 0
    for char in reference:
        if not char.isalpha():
            break
        number = number * 26 + ord(char.upper()) - ord("A") + 1
    return number


def _insert_before(root: etree._Element, element: etree._Element, followers: set[str]) -> None:
    for index, child in enumerate(root):
        if isinstance(child.tag, str) and etree.QName(child).localname in followers:
            root.insert(index, element)
            return
    root.append(element)
