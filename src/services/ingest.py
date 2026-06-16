"""FR-02 — Trích text từ file PDF nguồn (SGK, tài liệu tham khảo).

Chỉ xử lý PDF dạng text (pypdf). PDF scan ảnh sẽ trả ít/không có text -> cờ
``low_confidence`` để frontend nhắc giáo viên rà lại / nhập tay. Không gọi vision LLM.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
# Dưới ngưỡng này coi như trích được quá ít text (PDF scan/ảnh) -> low_confidence
MIN_CHARS_PER_PAGE = 40


class PdfIngestError(ValueError):
    """File không phải PDF hợp lệ hoặc không đọc được."""


@dataclass
class PdfExtractResult:
    text: str
    num_pages: int
    low_confidence: bool


def extract_pdf_text(data: bytes) -> PdfExtractResult:
    """Trích text từ bytes PDF.

    Raises:
        PdfIngestError: file rỗng, quá lớn, hoặc không đọc được như PDF.
    """
    if not data:
        raise PdfIngestError("File rỗng.")
    if len(data) > MAX_PDF_BYTES:
        raise PdfIngestError("File PDF quá lớn (tối đa 10 MB).")

    try:
        reader = PdfReader(io.BytesIO(data))
    except (PdfReadError, OSError) as exc:
        raise PdfIngestError("Không đọc được file PDF.") from exc

    if reader.is_encrypted:
        # Thử mở PDF không mật khẩu; nếu vẫn khóa -> báo lỗi rõ ràng.
        try:
            reader.decrypt("")
        except Exception as exc:  # pypdf ném nhiều loại lỗi khác nhau
            raise PdfIngestError("PDF được bảo vệ bằng mật khẩu.") from exc

    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append((page.extract_text() or "").strip())
        except Exception:
            # 1 trang lỗi không nên làm hỏng cả file
            pages.append("")

    num_pages = len(pages)
    # Nối các trang, phân tách rõ để giáo viên dễ rà
    text = "\n\n".join(p for p in pages if p).strip()

    avg_chars = (len(text) / num_pages) if num_pages else 0
    low_confidence = num_pages == 0 or avg_chars < MIN_CHARS_PER_PAGE

    return PdfExtractResult(text=text, num_pages=num_pages, low_confidence=low_confidence)
