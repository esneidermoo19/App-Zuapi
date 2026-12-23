"""Compresion de un PDF en un proceso aparte: python -m app.modules.pdf.compressor."""

from __future__ import annotations

import sys
from dataclasses import dataclass

EXIT_PASSWORD_PROTECTED = 3

# Los escaneos en blanco y negro puro pesan poco y pierden legibilidad enseguida:
# solo se reducen si superan los 400 ppp, y nunca por debajo de 290.
BITONAL_THRESHOLD_DPI = 400
BITONAL_TARGET_DPI = 290


@dataclass(frozen=True)
class Level:
    """Las imagenes por encima de threshold_dpi se reducen sin bajar de target_dpi.

    MuPDF solo reduce por factores enteros (300 ppp pasa a 150 o a 100), por eso los
    objetivos quedan un poco por debajo de esos valores: con 150 exactos, un escaneo
    de 299 ppp no se reduciria.
    """

    threshold_dpi: int
    target_dpi: int
    jpeg_quality: int


LEVELS = {
    "low": Level(threshold_dpi=220, target_dpi=145, jpeg_quality=85),
    "medium": Level(threshold_dpi=170, target_dpi=110, jpeg_quality=70),
    "high": Level(threshold_dpi=130, target_dpi=92, jpeg_quality=50),
}


def _image_options(level: Level):
    from pymupdf import mupdf

    options = mupdf.PdfImageRewriterOptions()
    # Una imagen que creceria al recomprimirla se deja como esta.
    options.recompress_when = mupdf.FZ_RECOMPRESS_WHEN_SMALLER
    for kind in ("color_lossy", "color_lossless", "gray_lossy", "gray_lossless"):
        setattr(options, f"{kind}_image_recompress_method", mupdf.FZ_RECOMPRESS_JPEG)
        setattr(options, f"{kind}_image_recompress_quality", str(level.jpeg_quality))
        setattr(options, f"{kind}_image_subsample_method", mupdf.FZ_SUBSAMPLE_AVERAGE)
        setattr(options, f"{kind}_image_subsample_threshold", level.threshold_dpi)
        setattr(options, f"{kind}_image_subsample_to", level.target_dpi)
    options.bitonal_image_recompress_method = mupdf.FZ_RECOMPRESS_FAX
    options.bitonal_image_subsample_method = mupdf.FZ_SUBSAMPLE_AVERAGE
    options.bitonal_image_subsample_threshold = BITONAL_THRESHOLD_DPI
    options.bitonal_image_subsample_to = BITONAL_TARGET_DPI
    return options


def main(source: str, destination: str, level: str) -> int:
    import pymupdf

    document = pymupdf.open(source, filetype="pdf")
    try:
        if document.needs_pass:
            return EXIT_PASSWORD_PROTECTED
        if document.page_count == 0:
            return 1
        document.rewrite_images(options=_image_options(LEVELS[level]))
        document.save(
            destination,
            garbage=4,
            deflate=True,
            use_objstms=1,
            encryption=pymupdf.PDF_ENCRYPT_KEEP,
        )
    finally:
        document.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
