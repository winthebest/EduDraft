"""FR-02 — Trích text từ file PDF nguồn (SGK, tài liệu tham khảo).

Chỉ xử lý PDF dạng text (pypdf). PDF scan ảnh sẽ trả ít/không có text -> cờ
``low_confidence`` để frontend nhắc giáo viên rà lại / nhập tay. Không gọi vision LLM.
"""
from __future__ import annotations

import base64
import io
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.config import get_settings
from src.services.llm import LLMError, call_vision, llm_available

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
# Dưới ngưỡng này coi như trích được quá ít text (PDF scan/ảnh) -> low_confidence
MIN_CHARS_PER_PAGE = 40
# Số trang tối đa đẩy qua vision OCR (chặn chi phí/độ trễ với file dày)
MAX_OCR_PAGES = 15
# DPI render trang PDF -> ảnh cho vision
OCR_RENDER_DPI = 180

_OCR_SYSTEM = (
    "Bạn là công cụ OCR cho sách giáo khoa Hóa học THCS tiếng Việt. "
    "Trích NGUYÊN VĂN nội dung trong ảnh, giữ tiếng Việt có dấu. "
    "TUYỆT ĐỐI không sửa lỗi, không bổ sung, không diễn giải, không tóm tắt và "
    "không suy đoán chữ. Chữ mờ hoặc không đọc được thì ghi [không đọc được], "
    "không tự đoán thành từ gần giống. "
    "Công thức và phương trình hóa học dùng chỉ số dưới Unicode (H₂SO₄, Fe₃O₄), "
    "mũi tên phản ứng dùng →. Chỉ trả nội dung trích được, không thêm bình luận."
)
_OCR_PROMPT = "Trích toàn bộ chữ trong ảnh trang sách này."


class PdfIngestError(ValueError):
    """File không phải PDF hợp lệ hoặc không đọc được."""


@dataclass
class PdfExtractResult:
    text: str
    num_pages: int
    low_confidence: bool
    used_ocr: bool = False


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


def ocr_pdf(data: bytes) -> PdfExtractResult:
    """OCR PDF scan ảnh bằng vision LLM (FR-02). Render từng trang -> ảnh -> gọi gpt-4o.

    Raises:
        PdfIngestError: thiếu PyMuPDF hoặc PDF không render được.
        LLMError: chưa có API key thật / gọi vision lỗi.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - phụ thuộc môi trường
        raise PdfIngestError(
            "Thiếu thư viện pymupdf để OCR PDF scan (pip install pymupdf)."
        ) from exc

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfIngestError("Không mở được PDF để OCR.") from exc

    total_pages = doc.page_count
    n = min(total_pages, MAX_OCR_PAGES)

    # Render từng trang -> PNG base64. Bước này CPU-bound và nhanh nên làm tuần tự.
    images_b64: list[str] = []
    for i in range(n):
        pix = doc[i].get_pixmap(dpi=OCR_RENDER_DPI)
        images_b64.append(base64.b64encode(pix.tobytes("png")).decode("ascii"))

    def _ocr_page(b64: str) -> str:
        return call_vision(_OCR_PROMPT, [b64], system=_OCR_SYSTEM).strip()

    # Gọi vision song song để giảm độ trễ với PDF nhiều trang; giới hạn concurrency
    # để tránh rate-limit. ThreadPoolExecutor.map giữ đúng thứ tự trang và ném lỗi
    # (LLMError) ngay khi gặp -> caller fallback như cũ.
    max_workers = max(1, min(get_settings().ocr_max_concurrency, n))
    if max_workers <= 1:
        page_texts = [_ocr_page(b64) for b64 in images_b64]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            page_texts = list(pool.map(_ocr_page, images_b64))

    pages = [t for t in page_texts if t]
    text = "\n\n".join(pages).strip()
    return PdfExtractResult(
        text=text,
        num_pages=total_pages,
        low_confidence=not text,
        used_ocr=True,
    )


def extract_pdf_smart(data: bytes) -> PdfExtractResult:
    """Trích text PDF: ưu tiên text-layer (pypdf); nếu là scan ảnh (low_confidence)
    và có API key thì OCR bằng vision. Không có key -> trả kết quả pypdf như cũ.
    """
    result = extract_pdf_text(data)
    if result.low_confidence and llm_available():
        try:
            ocr = ocr_pdf(data)
            if ocr.text:
                return ocr
        except (PdfIngestError, LLMError):
            pass  # OCR hỏng -> giữ kết quả pypdf để giáo viên tự nhập tay
    return result
