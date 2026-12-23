"""Marca de agua para PDF: el icono de Zuapi, un texto o los dos, en todas las paginas."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.jobs import JobRecord
from app.core.uploads import JobError, http_error, job_workdir, start_job
from app.modules.pdf.protection import is_protected

FORMATS = ("pdf",)
LAYOUTS = ("center", "tile", "corner")
MAX_TEXT_LENGTH = 60

# Gris azulado: se distingue tanto sobre papel blanco como sobre fotos oscuras.
COLOR = (0.5, 0.54, 0.62)
# La marca de la esquina es pequena y puede ser mas intensa sin tapar el contenido.
OPACITY = {"center": 0.32, "tile": 0.32, "corner": 0.8}
TILE_ANGLE = 30

# Icono de Zuapi en una caja de 64x64: una Z con diagonal de rayo y la esquina doblada
# de una hoja. Es el mismo trazo que ZuapiMark en frontend/src/components/ZuapiMark.tsx.
ICON_BOX = 64
ICON_POINTS = (
    (10, 8), (44, 8), (54, 18), (54, 22), (38, 34), (50, 34), (28, 48),
    (54, 48), (54, 56), (10, 56), (10, 42), (26, 30), (14, 30), (36, 16), (10, 16),
)  # fmt: skip


@dataclass(frozen=True)
class Mark:
    text: str
    icon: bool
    layout: str


def parse_mark(text: str, icon: bool, layout: str) -> Mark:
    """Valida las opciones de la marca y normaliza los espacios del texto."""
    clean = " ".join(text.split())
    if layout not in LAYOUTS:
        raise http_error(
            422, "invalid_layout", f"Posición no válida. Permitidas: {', '.join(LAYOUTS)}."
        )
    if len(clean) > MAX_TEXT_LENGTH:
        raise http_error(
            422,
            "watermark_text_too_long",
            f"El texto de la marca admite hasta {MAX_TEXT_LENGTH} caracteres.",
        )
    if not icon and not clean:
        raise http_error(422, "empty_watermark", "Deja el icono o escribe un texto para la marca.")
    return Mark(clean, icon, layout)


class _MarkSheet:
    """Hoja transparente del tamano de la pagina con la marca ya colocada."""

    def __init__(self, width: float, height: float, mark: Mark) -> None:
        import pymupdf

        self.document = pymupdf.open()
        self.page = self.document.new_page(width=width, height=height)
        self.font = pymupdf.Font("hebo")
        self.mark = mark
        self.opacity = OPACITY[mark.layout]
        self.unit = min(width, height)
        getattr(self, f"_draw_{mark.layout}")(width, height)

    def _icon(self, x: float, y: float, size: float, matrix=None) -> None:
        import pymupdf

        scale = size / ICON_BOX
        points = [pymupdf.Point(x + px * scale, y + py * scale) for px, py in ICON_POINTS]
        if matrix is not None:
            points = [point * matrix for point in points]
        shape = self.page.new_shape()
        shape.draw_polyline(points)
        shape.finish(color=None, fill=COLOR, fill_opacity=self.opacity, closePath=True)
        shape.commit()

    def _text(self, x: float, baseline: float, size: float, matrix=None) -> None:
        import pymupdf

        origin = pymupdf.Point(x, baseline)
        morph = None
        if matrix is not None:
            # Se escribe derecho en su sitio final y se gira alrededor de ese punto.
            # morph usa el eje vertical del PDF (hacia arriba), por eso el signo contrario.
            origin *= matrix
            morph = (origin, pymupdf.Matrix(TILE_ANGLE))
        writer = pymupdf.TextWriter(self.page.rect, opacity=self.opacity, color=COLOR)
        writer.append(origin, self.mark.text, font=self.font, fontsize=size)
        writer.write_text(self.page, morph=morph)

    def _text_width(self, size: float) -> float:
        return self.font.text_length(self.mark.text, size) if self.mark.text else 0

    def _fit(self, wanted: float, max_width: float) -> float:
        """Tamano de letra que cabe en max_width sin pasar de wanted."""
        width = self._text_width(wanted)
        return wanted if width <= max_width else wanted * max_width / width

    def _draw_center(self, width: float, height: float) -> None:
        icon = self.unit * 0.5 if self.mark.icon else 0
        wanted = self.unit * (0.09 if self.mark.icon else 0.16)
        size = self._fit(wanted, width * 0.84) if self.mark.text else 0
        top = (height - icon - size) / 2
        if self.mark.icon:
            self._icon((width - icon) / 2, top, icon)
        if self.mark.text:
            self._text((width - self._text_width(size)) / 2, top + icon + size * 0.85, size)

    def _row(self, x: float, y: float, icon: float, size: float, matrix=None) -> None:
        """Icono y texto en linea, con (x, y) en la esquina superior izquierda."""
        if self.mark.icon:
            self._icon(x, y, icon, matrix)
            x += icon * 1.1
        if self.mark.text:
            self._text(x, y + icon / 2 + size * 0.36, size, matrix)

    def _row_width(self, icon: float, size: float) -> float:
        width = self._text_width(size)
        if self.mark.icon:
            width += icon * 1.1 if self.mark.text else icon
        return width

    def _draw_corner(self, width: float, height: float) -> None:
        icon = self.unit * 0.075
        margin = self.unit * 0.04
        available = width - 2 * margin - (icon * 1.1 if self.mark.icon else 0)
        size = self._fit(icon * 0.5, available) if self.mark.text else 0
        row = self._row_width(icon, size)
        self._row(width - margin - row, height - margin - icon, icon, size)

    def _draw_tile(self, width: float, height: float) -> None:
        import math

        import pymupdf

        icon = self.unit * 0.11
        size = icon * 0.42
        step_x = self._row_width(icon, size) + icon * 1.2
        step_y = icon * 2.1
        # La cuadricula cubre el circulo que rodea la pagina, asi al girarla no deja huecos.
        radius = math.hypot(width, height) / 2
        matrix = pymupdf.Matrix(-TILE_ANGLE) * pymupdf.Matrix(1, 0, 0, 1, width / 2, height / 2)
        page = self.page.rect
        rows = math.ceil(radius / step_y)
        columns = math.ceil(radius / step_x) + 1
        for row in range(-rows, rows + 1):
            for column in range(-columns, columns + 1):
                x = (column + (0.5 if row % 2 else 0)) * step_x - (step_x - icon * 1.2) / 2
                y = row * step_y - icon / 2
                box = pymupdf.Rect(x, y, x + step_x, y + icon) * matrix
                if box.intersects(page):
                    self._row(x, y, icon, size, matrix)


def watermark(source: Path, mark: Mark, destination: Path) -> Path:
    """Coloca la marca encima del contenido, para que tambien se vea en paginas escaneadas."""
    import pymupdf

    sheets: dict[tuple[int, int], _MarkSheet] = {}
    with pymupdf.open(str(source), filetype="pdf") as document:
        if is_protected(document):
            raise JobError("pdf_protected")
        if document.page_count == 0:
            raise JobError("invalid_file")
        for page in document:
            # page.rect ya tiene en cuenta el giro: es la pagina tal como se ve.
            key = (round(page.rect.width), round(page.rect.height))
            if key not in sheets:
                sheets[key] = _MarkSheet(page.rect.width, page.rect.height, mark)
            if not page.is_wrapped:
                page.wrap_contents()
            page.show_pdf_page(
                page.rect * page.derotation_matrix,
                sheets[key].document,
                0,
                keep_proportion=False,
                rotate=page.rotation,
            )
        document.save(str(destination), garbage=3, deflate=True)
    return destination


def start_watermark(job: JobRecord, source: Path, mark: Mark, stem: str) -> None:
    destination = job_workdir(job.job_id) / "output.pdf"
    start_job(job, lambda: watermark(source, mark, destination), f"{stem}_marca.pdf")
