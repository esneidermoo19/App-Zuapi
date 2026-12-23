import pymupdf
import pytest

from app.core.config import settings


def make_pdf(pages: int = 2, **save) -> bytes:
    document = pymupdf.open()
    for number in range(1, pages + 1):
        document.new_page().insert_text((72, 72), f"p{number}")
    data = document.tobytes(**save)
    document.close()
    return data


def encrypted(user: str = "secreta", owner: str = "secreta") -> bytes:
    return make_pdf(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw=user,
        owner_pw=owner,
        permissions=pymupdf.PDF_PERM_PRINT,
    )


def post(client, action, content, password="secreta", name="contrato.pdf"):
    return client.post(
        f"/api/v1/pdf/{action}",
        files={"file": (name, content, "application/pdf")},
        data={"password": password},
    )


def finish(client, response, wait_for_job):
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    return wait_for_job(client, response.json()["job_id"])


def download(client, response, wait_for_job, filename):
    final = finish(client, response, wait_for_job)
    assert final["status"] == "done", final
    result = client.get(final["download_url"])
    assert filename in result.headers["content-disposition"]
    return pymupdf.open(stream=result.content, filetype="pdf")


def test_poner_contrasena(client, wait_for_job):
    response = post(client, "protect", make_pdf(), "clave-segura")
    document = download(client, response, wait_for_job, "contrato_protegido.pdf")
    assert document.needs_pass
    assert not document.authenticate("")
    assert not document.authenticate("otra")
    assert document.authenticate("clave-segura")
    assert "256-bit AES" in document.metadata["encryption"]
    assert [page.get_text().strip() for page in document] == ["p1", "p2"]


def test_contrasena_con_espacios_tildes_y_ene(client, wait_for_job):
    response = post(client, "protect", make_pdf(), "ñandú de día")
    document = download(client, response, wait_for_job, "contrato_protegido.pdf")
    assert document.authenticate("ñandú de día")


@pytest.mark.parametrize("action", ["protect", "unlock"])
@pytest.mark.parametrize("password", ["", "x" * 41])
def test_contrasena_vacia_o_larga(client, action, password):
    response = post(client, action, make_pdf(), password)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_password"
    assert not password or password not in response.text


@pytest.mark.parametrize("content", [encrypted(), encrypted(user="", owner="dueno")])
def test_poner_contrasena_a_un_pdf_ya_protegido(client, wait_for_job, content):
    final = finish(client, post(client, "protect", content), wait_for_job)
    assert (final["status"], final["error"]) == ("failed", "pdf_protected")


def test_quitar_contrasena(client, wait_for_job):
    response = post(client, "unlock", encrypted())
    document = download(client, response, wait_for_job, "contrato_sin_contrasena.pdf")
    assert not document.needs_pass
    assert not document.metadata["encryption"]
    assert [page.get_text().strip() for page in document] == ["p1", "p2"]


def test_quitar_con_contrasena_equivocada(client, wait_for_job):
    final = finish(client, post(client, "unlock", encrypted(), "otra"), wait_for_job)
    assert (final["status"], final["error"]) == ("failed", "wrong_password")


def test_quitar_restricciones_de_propietario(client, wait_for_job):
    content = encrypted(user="", owner="dueno")
    final = finish(client, post(client, "unlock", content, "otra"), wait_for_job)
    assert final["error"] == "wrong_password"
    response = post(client, "unlock", content, "dueno")
    document = download(client, response, wait_for_job, "contrato_sin_contrasena.pdf")
    assert not document.metadata["encryption"]


def test_quitar_contrasena_de_un_pdf_sin_proteger(client, wait_for_job):
    final = finish(client, post(client, "unlock", make_pdf()), wait_for_job)
    assert (final["status"], final["error"]) == ("failed", "not_protected")


@pytest.mark.parametrize("action", ["protect", "unlock"])
def test_formato_no_soportado(client, action):
    response = post(client, action, b"hola", name="nota.docx")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


@pytest.mark.parametrize("action", ["protect", "unlock"])
def test_archivo_corrupto(client, wait_for_job, action):
    final = finish(client, post(client, action, b"no soy un pdf"), wait_for_job)
    assert (final["status"], final["error"]) == ("failed", "invalid_file")


@pytest.mark.parametrize("action", ["protect", "unlock"])
def test_archivo_demasiado_grande(client, monkeypatch, action):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    response = post(client, action, make_pdf())
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"


@pytest.mark.parametrize(("action", "content"), [("protect", make_pdf()), ("unlock", encrypted())])
def test_pdf_con_demasiadas_paginas(client, wait_for_job, monkeypatch, action, content):
    monkeypatch.setattr(settings, "max_pdf_pages", 1)
    final = finish(client, post(client, action, content), wait_for_job)
    assert (final["status"], final["error"]) == ("failed", "file_too_complex")
