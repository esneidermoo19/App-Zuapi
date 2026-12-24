import shutil
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    return TestClient(app)


@pytest.fixture
def ffmpeg():
    path = shutil.which("ffmpeg")
    if path is None:
        pytest.skip("ffmpeg no esta instalado")
    return path


@pytest.fixture
def sample_mp3(tmp_path, ffmpeg):
    path = tmp_path / "ejemplo.mp3"
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(path)],
        check=True,
        capture_output=True,
    )
    return path


@pytest.fixture
def libreoffice():
    from app.modules.documents.service import _find_libreoffice

    path = _find_libreoffice()
    if path is None:
        pytest.skip("LibreOffice no esta instalado")
    return path


@pytest.fixture
def libreoffice_calc(libreoffice):
    """Calc es un paquete aparte de Writer: sin el, LibreOffice no abre hojas de calculo."""
    program = Path(libreoffice).resolve().parent
    if not any(program.glob("*sclo.*")):
        pytest.skip("LibreOffice Calc no esta instalado")
    return libreoffice


@pytest.fixture
def sample_pdf(tmp_path):
    import pymupdf

    path = tmp_path / "informe.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Informe de prueba para conversion a Word.")
    document.save(str(path))
    document.close()
    return path


@pytest.fixture
def sample_docx(tmp_path):
    from docx import Document

    path = tmp_path / "informe.docx"
    document = Document()
    document.add_heading("Informe", level=1)
    document.add_paragraph("Documento de prueba para conversion a PDF.")
    document.save(str(path))
    return path


@pytest.fixture
def sample_png(tmp_path):
    from PIL import Image

    path = tmp_path / "foto.png"
    image = Image.new("RGB", (64, 64), "white")
    image.paste("red", (16, 16, 48, 48))
    image.save(str(path))
    return path


@pytest.fixture
def rembg():
    pytest.importorskip("rembg")
    return True


@pytest.fixture
def wait_for_job():
    def _wait(client, job_id, timeout=15.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            body = client.get(f"/api/v1/jobs/{job_id}").json()
            if body["status"] in ("done", "failed"):
                return body
            time.sleep(0.2)
        raise AssertionError(f"El job {job_id} no termino en {timeout}s")

    return _wait


@pytest.fixture
def protected_pdf(sample_pdf) -> bytes:
    """PDF que pide contrasena al abrirse."""
    import pymupdf

    with pymupdf.open(str(sample_pdf)) as document:
        return document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="clave", owner_pw="clave"
        )
