import io
import threading
import time
import zipfile

import pymupdf
import pytest
from docx import Document

from app.core import jobs, security
from app.core.config import settings

# Ejecutable de Windows (cabecera MZ) disfrazado.
FAKE_EXE = b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 200


def post_one(client, endpoint, name, content):
    return client.post(
        f"/api/v1/{endpoint}", files={"file": (name, content, "application/octet-stream")}
    )


def failed_with(client, response, wait_for_job, code):
    assert response.status_code == 202
    final = wait_for_job(client, response.json()["job_id"], timeout=30.0)
    assert final["status"] == "failed"
    assert final["error"] == code


def pdf_bytes(pages=1) -> bytes:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page()
    data = document.tobytes()
    document.close()
    return data


def docx_bytes() -> bytes:
    buffer = io.BytesIO()
    Document().save(buffer)
    return buffer.getvalue()


def test_ejecutable_disfrazado_de_png(client, wait_for_job, monkeypatch):
    called = []
    monkeypatch.setattr(
        "app.modules.images.service._remove_background", lambda *a: called.append(a) or True
    )
    response = post_one(client, "images/remove-background", "foto.png", FAKE_EXE)
    failed_with(client, response, wait_for_job, "invalid_file")
    assert called == [], "el archivo no debe llegar al lector"


def test_pdf_disfrazado_de_word(client, wait_for_job):
    response = post_one(client, "markdown/convert", "informe.docx", pdf_bytes())
    failed_with(client, response, wait_for_job, "invalid_file")


def test_zip_cualquiera_disfrazado_de_word(client, wait_for_job):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("virus.exe", FAKE_EXE)
    response = post_one(client, "markdown/convert", "informe.docx", buffer.getvalue())
    failed_with(client, response, wait_for_job, "invalid_file")


def test_bomba_de_descompresion_en_word(client, wait_for_job, monkeypatch):
    monkeypatch.setattr(settings, "max_unpacked_mb", 1)
    buffer = io.BytesIO(docx_bytes())
    with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/media/relleno.bin", b"\x00" * (3 * 1024 * 1024))
    response = post_one(client, "markdown/convert", "informe.docx", buffer.getvalue())
    failed_with(client, response, wait_for_job, "file_too_complex")


def test_imagen_con_dimensiones_gigantes(client, wait_for_job, monkeypatch):
    from PIL import Image

    monkeypatch.setattr(settings, "max_image_pixels", 10_000)
    buffer = io.BytesIO()
    Image.new("L", (200, 200), 0).save(buffer, format="PNG")
    response = client.post(
        "/api/v1/images/to-pdf",
        files=[("files", ("grande.png", buffer.getvalue(), "image/png"))],
    )
    failed_with(client, response, wait_for_job, "file_too_complex")


def test_pdf_con_demasiadas_paginas(client, wait_for_job, monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_pages", 3)
    response = post_one(client, "pdf/split", "largo.pdf", pdf_bytes(pages=4))
    failed_with(client, response, wait_for_job, "file_too_complex")


def test_herramienta_externa_que_no_termina(monkeypatch):
    monkeypatch.setattr(settings, "tool_timeout_seconds", 1)
    started = time.monotonic()
    with pytest.raises(security.UnsafeFileError) as error:
        security.run_tool(["sleep", "5"])
    assert error.value.code == "timeout"
    assert time.monotonic() - started < 4


def test_timeout_no_deja_procesos_hijos(tmp_path, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr(settings, "tool_timeout_seconds", 1)
    pid_file = tmp_path / "hijo.pid"
    script = f"sleep 30 & echo $! > {pid_file}; wait"
    with pytest.raises(security.UnsafeFileError):
        security.run_tool(["sh", "-c", script])
    child = int(pid_file.read_text())
    time.sleep(0.2)
    status = Path(f"/proc/{child}/status")
    # Muerto: ya no existe, o queda como zombi a la espera de que init lo recoja.
    assert not status.exists() or "State:\tZ" in status.read_text()


def test_muchas_conversiones_a_la_vez(monkeypatch):
    monkeypatch.setattr(settings, "max_concurrent_jobs", 2)
    running = 0
    peak = 0
    lock = threading.Lock()
    release = threading.Event()
    finished = threading.Semaphore(0)

    def work():
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        release.wait(5)
        with lock:
            running -= 1
        finished.release()

    for _ in range(3):
        jobs.start_background(work)
    time.sleep(0.3)
    assert running == 2
    release.set()
    for _ in range(3):
        assert finished.acquire(timeout=5)
    assert peak == 2


@pytest.mark.parametrize(
    ("name", "content", "ok"),
    [
        ("a.pdf", b"%PDF-1.7 ...", True),
        ("a.png", b"\x89PNG\r\n\x1a\n...", True),
        ("a.jpg", b"\xff\xd8\xff\xe0...", True),
        ("a.webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ", True),
        ("a.mp3", b"ID3\x04...", True),
        ("a.wav", b"RIFF\x00\x00\x00\x00WAVEfmt ", True),
        ("a.ogg", b"OggS\x00...", True),
        ("a.flac", b"fLaC...", True),
        ("a.m4a", b"\x00\x00\x00\x20ftypM4A ", True),
        ("a.docx", b"PK\x03\x04...", True),
        ("a.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1...", True),
        ("a.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1...", True),
        ("a.xls", b"PK\x03\x04...", False),
        ("a.png", FAKE_EXE, False),
        ("a.pdf", b"<html>", False),
        ("a.mp3", b"#!/bin/sh\nrm -rf /", False),
    ],
)
def test_firmas_de_archivo(tmp_path, name, content, ok):
    path = tmp_path / name
    path.write_bytes(content)
    assert security.matches_extension(path) is ok
