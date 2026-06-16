"""FR-02 — Test endpoint trích text PDF (/api/v1/documents/extract-pdf)."""
import io

from pypdf import PdfWriter


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


async def test_extract_pdf_requires_auth(client):
    res = await client.post(
        "/api/v1/documents/extract-pdf",
        files={"file": ("a.pdf", b"x", "application/pdf")},
    )
    assert res.status_code == 401


async def test_extract_pdf_rejects_non_pdf_extension(auth_client):
    res = await auth_client.post(
        "/api/v1/documents/extract-pdf",
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 400


async def test_extract_pdf_rejects_invalid_pdf(auth_client):
    res = await auth_client.post(
        "/api/v1/documents/extract-pdf",
        files={"file": ("broken.pdf", b"not really a pdf", "application/pdf")},
    )
    assert res.status_code == 422


async def test_extract_pdf_blank_is_low_confidence(auth_client):
    res = await auth_client.post(
        "/api/v1/documents/extract-pdf",
        files={"file": ("sgk.pdf", _blank_pdf_bytes(), "application/pdf")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["filename"] == "sgk.pdf"
    assert body["num_pages"] == 1
    # Trang trắng -> không có text -> cờ low_confidence để giáo viên rà lại
    assert body["low_confidence"] is True
    assert body["text"] == ""
