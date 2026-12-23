import pymupdf
import pytest


def make_pdf(sizes=((595, 842),) * 3, rotations=None, **save) -> bytes:
    document = pymupdf.open()
    for index, (width, height) in enumerate(sizes):
        page = document.new_page(width=width, height=height)
        page.insert_text((30, 30), f"p{index + 1}", fontsize=8)
        if rotations:
            page.set_rotation(rotations[index])
    data = document.tobytes(**save)
    document.close()
    return data


def post(client, content, name="informe.pdf", **options):
    return client.post(
        "/api/v1/pdf/watermark",
        files={"file": (name, content, "application/pdf")},
        data=options,
    )


def marked(client, response, wait_for_job):
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    final = wait_for_job(client, response.json()["job_id"])
    assert final["status"] == "done", final
    result = client.get(final["download_url"])
    assert "informe_marca.pdf" in result.headers["content-disposition"]
    return pymupdf.open(stream=result.content, filetype="pdf")


def ink(page, x0=0.0, y0=0.0, x1=1.0, y1=1.0) -> int:
    """Pixeles no blancos en una zona de la pagina vista, en fracciones de su tamano."""
    pixmap = page.get_pixmap(colorspace=pymupdf.csGRAY)
    width, height = pixmap.width, pixmap.height
    return sum(
        pixmap.pixel(x, y)[0] < 250
        for y in range(int(height * y0), int(height * y1))
        for x in range(int(width * x0), int(width * x1))
    )


def test_icono_por_defecto_en_el_centro(client, wait_for_job):
    document = marked(client, post(client, make_pdf()), wait_for_job)
    assert [page.get_text().strip() for page in document] == ["p1", "p2", "p3"]
    for page in document:
        assert ink(page, 0.25, 0.3, 0.75, 0.7) > 10_000
        assert ink(page, 0, 0.8, 1, 1) == 0


def test_icono_con_texto(client, wait_for_job):
    response = post(client, make_pdf(), text="Confidencial · Año 2026")
    for page in marked(client, response, wait_for_job):
        assert "Confidencial · Año 2026" in page.get_text()
        assert ink(page, 0.25, 0.3, 0.75, 0.6) > 10_000


def test_solo_texto_no_lleva_icono(client, wait_for_job):
    response = post(client, make_pdf(), text="Borrador", icon="false")
    for page in marked(client, response, wait_for_job):
        assert "Borrador" in page.get_text()
        assert ink(page, 0, 0.1, 1, 0.4) == 0


def test_posicion_repetida_cubre_toda_la_pagina(client, wait_for_job):
    response = post(client, make_pdf(), layout="tile", text="Copia")
    page = marked(client, response, wait_for_job)[0]
    assert page.get_text().count("Copia") > 5
    for row in range(3):
        for column in range(3):
            assert ink(page, column / 3, row / 3, (column + 1) / 3, (row + 1) / 3) > 100


def test_posicion_esquina(client, wait_for_job):
    page = marked(client, post(client, make_pdf(), layout="corner"), wait_for_job)[0]
    assert ink(page, 0.8, 0.85, 1, 1) > 100
    assert ink(page, 0, 0.1, 0.8, 1) == 0


def test_paginas_giradas_y_de_distinto_tamano(client, wait_for_job):
    sizes = [(595, 842), (595, 842), (842, 595), (300, 300)]
    response = post(client, make_pdf(sizes, [0, 90, 180, 270]), layout="corner")
    for page in marked(client, response, wait_for_job):
        assert ink(page, 0.8, 0.8, 1, 1) > 50
        assert ink(page, 0.3, 0.3, 0.7, 0.7) == 0


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"icon": "false", "text": "   "}, "empty_watermark"),
        ({"text": "x" * 61}, "watermark_text_too_long"),
        ({"layout": "arriba"}, "invalid_layout"),
    ],
)
def test_opciones_no_validas(client, options, code):
    response = post(client, make_pdf(), **options)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code


def test_pdf_protegido(client, wait_for_job):
    content = make_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="a")
    final = wait_for_job(client, post(client, content).json()["job_id"])
    assert (final["status"], final["error"]) == ("failed", "pdf_protected")


def test_formato_no_soportado(client):
    response = post(client, b"hola", name="nota.docx")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_archivo_corrupto(client, wait_for_job):
    final = wait_for_job(client, post(client, b"no soy un pdf").json()["job_id"])
    assert (final["status"], final["error"]) == ("failed", "invalid_file")
