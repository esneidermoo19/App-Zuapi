"""Validacion del contenido de archivos de Office antes de pasarlos a LibreOffice."""

from __future__ import annotations

import zipfile
from pathlib import Path

from app.core.uploads import JobError

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# Nombre del flujo OLE en el que Office guarda un DOCX o XLSX cifrado.
ENCRYPTED_STREAM = "EncryptedPackage".encode("utf-16-le")

MAIN_FOLDER = {".docx": "word/", ".xlsx": "xl/"}


def ensure_valid_office_file(source: Path) -> None:
    """LibreOffice abre casi cualquier cosa como texto; validamos antes el formato real."""
    with source.open("rb") as handle:
        is_ole = handle.read(len(OLE_MAGIC)) == OLE_MAGIC

    folder = MAIN_FOLDER.get(source.suffix)
    if folder is None:
        if not is_ole:
            raise JobError("invalid_file")
        return

    if is_ole and ENCRYPTED_STREAM in source.read_bytes():
        raise JobError("password_protected")
    try:
        with zipfile.ZipFile(source) as archive:
            names = archive.namelist()
    except (zipfile.BadZipFile, OSError) as error:
        raise JobError("invalid_file") from error
    if not any(name.startswith(folder) for name in names):
        raise JobError("invalid_file")
