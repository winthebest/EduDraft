"""FR-02 — Trích text từ file PDF nguồn (SGK, tài liệu tham khảo).

Chỉ xử lý PDF dạng text (pypdf). PDF scan ảnh sẽ trả ít/không có text -> cờ
``low_confidence`` để frontend nhắc giáo viên rà lại / nhập tay. Không gọi vision LLM.
"""

from __future__ import annotations

import base64
import io
import logging
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.config import get_settings
from src.services.llm import LLMError, call_vision, llm_available

logger = logging.getLogger(__name__)

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
# Dưới ngưỡng này coi như trích được quá ít text (PDF scan/ảnh) -> low_confidence
MIN_CHARS_PER_PAGE = 40

# --- Phát hiện text-layer HỎNG (font subset thiếu ToUnicode) ---------------------
# Một số SGK có lớp text nhúng nhưng ánh xạ ký tự sai: pypdf trả ra tên glyph "/uniXXXX"
# và mã bị xáo thành chữ Cyrillic (ứng -> "/uni1EE9ng", "Tính chất" -> "7tQKFKҩW"). Char
# count vẫn CAO nên không bị bắt bởi ngưỡng MIN_CHARS_PER_PAGE -> phải nhận diện riêng để
# rơi xuống OCR (giống PDF scan) thay vì đưa rác vào RAG.
_UNI_GLYPH_RE = re.compile(r"/uni[0-9A-Fa-f]{4}")
_CYRILLIC_RE = re.compile(r"[Ѐ-ӿ]")  # tiếng Việt không dùng Cyrillic
_GARBLE_CYRILLIC_RATIO = 0.02  # >2% ký tự Cyrillic = lớp text hỏng


def _decode_uni_glyphs(text: str) -> str:
    """Đổi tên glyph '/uniXXXX' thành ký tự Unicode thật (cứu phần chữ có dấu đọc được)."""
    return _UNI_GLYPH_RE.sub(lambda m: chr(int(m.group(0)[4:], 16)), text)


def _looks_garbled(text: str) -> bool:
    """True nếu lớp text bị mã hoá hỏng (nhiều '/uniXXXX' hoặc lẫn Cyrillic bất thường).

    Vietnamese/Hóa hợp lệ: ~0 Cyrillic, không có '/uni'. Ký hiệu Hy Lạp (α, Δ) là U+03xx,
    KHÁC dải Cyrillic nên không dính nhầm."""
    if not text:
        return False
    if len(_UNI_GLYPH_RE.findall(text)) >= 8:
        return True
    letters = sum(1 for c in text if c.isalpha())
    if letters and len(_CYRILLIC_RE.findall(text)) / letters > _GARBLE_CYRILLIC_RATIO:
        return True
    return False
# Số trang tối đa đẩy qua vision OCR (chặn chi phí/độ trễ với file dày)
MAX_OCR_PAGES = 15
# DPI render trang PDF -> ảnh cho vision
OCR_RENDER_DPI = 180

# --- Gác cổng môn học: chặn tài liệu nguồn KHÔNG thuộc môn Hóa (vd import nhầm đề Python) ---
# Từ khóa miền Hóa học THPT, ĐÃ BỎ DẤU để so khớp không phụ thuộc dấu. Đủ phổ biến để tài
# liệu Hóa thật luôn trúng nhiều từ, còn tài liệu lạc môn gần như trúng 0.
_CHEM_KEYWORDS = (
    "hoa hoc",
    "phan ung",
    "nguyen tu",
    "phan tu",
    "nguyen to",
    "electron",
    "proton",
    "notron",
    "neutron",
    "ion",
    "lien ket",
    "orbital",
    "obitan",
    "chu ki",
    "chu ky",
    "bang tuan hoan",
    "hop chat",
    "don chat",
    "oxi hoa",
    "hoa tri",
    "so oxi hoa",
    "dung dich",
    "kim loai",
    "phi kim",
    "axit",
    "acid",
    "bazo",
    "muoi",
    "mol",
    "cau hinh electron",
    "lop vo",
    "hidro",
    "hydro",
    "cacbon",
    "dong vi",
    "hat nhan",
    "do am dien",
    "cong thuc hoa hoc",
    "phuong trinh hoa hoc",
    "nang luong ion hoa",
    "chat khi",
)
# Ký hiệu công thức/phản ứng hóa học mạnh: chỉ số dưới Unicode (H₂O), mũi tên phản ứng.
_CHEM_SYMBOL_CHARS = "₀₁₂₃₄₅₆₇₈₉→⇌⇋"
# Khớp theo RANH GIỚI TỪ để "ion" không ăn nhầm "function"/"option" trong đề lập trình.
_CHEM_RE = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in _CHEM_KEYWORDS) + r")\b")
# Text ngắn hơn ngưỡng này (OCR hỏng / scan trắng) -> không đủ căn cứ, KHÔNG chặn.
_TOPIC_MIN_CHARS = 200
# Cần ít nhất bấy nhiêu tín hiệu Hóa (đếm loại khác nhau) mới coi là ĐÚNG môn.
_TOPIC_MIN_HITS = 2


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def subject_off_topic(text: str) -> bool:
    """Đoán tài liệu KHÔNG thuộc môn Hóa để chặn nguồn lạc môn.

    Thận trọng để không chặn nhầm tài liệu Hóa thật: chỉ kết luận "lạc môn" khi text ĐỦ
    DÀI (đọc được) mà gần như không có tín hiệu Hóa học nào. Text quá ngắn / OCR hỏng ->
    trả False (không đủ căn cứ để chặn — để bước rà giáo án lo).
    """
    if not text or len(text.strip()) < _TOPIC_MIN_CHARS:
        return False
    norm = _strip_accents(text.lower())
    hits = len(set(_CHEM_RE.findall(norm)))
    if any(ch in text for ch in _CHEM_SYMBOL_CHARS):
        hits += 2  # có công thức/mũi tên phản ứng -> gần như chắc là Hóa
    return hits < _TOPIC_MIN_HITS


_OCR_SYSTEM = (
    "Bạn là công cụ OCR cho sách giáo khoa Hóa học THPT lớp 10 tiếng Việt. "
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
    # Cứu phần chữ có dấu bị pypdf trả dạng tên glyph '/uniXXXX' (font subset thiếu ToUnicode).
    text = _decode_uni_glyphs(text)

    avg_chars = (len(text) / num_pages) if num_pages else 0
    # low_confidence khi: 0 trang · quá ít text (scan ảnh) · HOẶC lớp text bị mã hoá hỏng
    # (font sai) -> extract_pdf_smart sẽ rơi xuống OCR cho ra chữ sạch thay vì rác.
    low_confidence = num_pages == 0 or avg_chars < MIN_CHARS_PER_PAGE or _looks_garbled(text)

    return PdfExtractResult(text=text, num_pages=num_pages, low_confidence=low_confidence)


def ocr_pdf(data: bytes) -> PdfExtractResult:
    """OCR PDF scan ảnh bằng vision LLM (FR-02). Render từng trang -> ảnh -> gọi VISION_MODEL.

    Raises:
        PdfIngestError: thiếu PyMuPDF hoặc PDF không render được.
        LLMError: chưa có API key thật / gọi vision lỗi.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - phụ thuộc môi trường
        raise PdfIngestError("Thiếu thư viện pymupdf để OCR PDF scan (pip install pymupdf).") from exc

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


def _azure_analyze(client: Any, pdf_bytes: bytes, retries: int = 2) -> Any:
    """Gọi prebuilt-layout (output Markdown) với retry/backoff (F0 hay bị throttle 429).

    Dùng prebuilt-layout thay prebuilt-read để giữ cấu trúc trang: tiêu đề -> heading
    Markdown (#), bảng -> bảng Markdown, bớt số trang/footer rác. ``result.content`` trả
    về Markdown của cả cụm trang gửi lên.
    """
    from azure.ai.documentintelligence.models import DocumentContentFormat

    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            poller = client.begin_analyze_document(
                "prebuilt-layout",
                body=pdf_bytes,
                content_type="application/pdf",
                output_content_format=DocumentContentFormat.MARKDOWN,
            )
            return poller.result()
        except Exception as exc:  # noqa: BLE001 - gom để retry
            last_err = exc
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise last_err  # type: ignore[misc]


def ocr_pdf_azure(data: bytes) -> PdfExtractResult:
    """OCR PDF scan bằng Azure Document Intelligence (FR-02, engine chuyên dụng).

    Không bị filter RECITATION như vision LLM. Gói Free F0 chỉ xử lý 2 trang/tài
    liệu nên tách PDF thành từng cụm ``azure_max_pages_per_call`` trang. Một trang
    lỗi không làm hỏng cả file; trang trống được đánh dấu để giáo viên nhập tay.

    Raises:
        PdfIngestError: thiếu PyMuPDF hoặc PDF không mở được.
        LLMError: chưa cấu hình endpoint/key Azure.
    """
    s = get_settings()
    if not s.azure_ocr_available:
        raise LLMError("Chưa cấu hình Azure Document Intelligence (endpoint/key).")

    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - phụ thuộc môi trường
        raise PdfIngestError("Thiếu thư viện pymupdf (pip install pymupdf).") from exc

    from azure.ai.documentintelligence import DocumentIntelligenceClient
    from azure.core.credentials import AzureKeyCredential

    try:
        src = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfIngestError("Không mở được PDF để OCR.") from exc

    total_pages = src.page_count
    n = min(total_pages, MAX_OCR_PAGES)
    client = DocumentIntelligenceClient(
        s.azure_document_intelligence_endpoint,
        AzureKeyCredential(s.azure_document_intelligence_key),
    )
    step = max(1, s.azure_max_pages_per_call)

    # prebuilt-layout trả Markdown cho cả cụm (result.content), không tách theo trang
    # như prebuilt-read. Vì vậy gom theo cụm: cụm OK -> giữ Markdown; cụm lỗi/rỗng ->
    # đánh dấu từng trang để giáo viên nhập tay (khớp _OCR_FAIL_MARKER_RE ở chunking.py).
    parts: list[str] = []
    failed: list[int] = []
    any_text = False
    for start in range(0, n, step):
        end = min(start + step, n)  # exclusive, 0-based
        chunk = fitz.open()
        chunk.insert_pdf(src, from_page=start, to_page=end - 1)
        md = ""
        try:
            result = _azure_analyze(client, chunk.tobytes())
            md = (result.content or "").strip()
        except Exception as exc:  # noqa: BLE001 - cả cụm lỗi -> đánh dấu trang, đi tiếp
            logger.warning("Azure OCR lỗi trang %d-%d: %s", start + 1, end, exc)

        if md:
            any_text = True
            parts.append(md)
        else:
            for page_no in range(start + 1, end + 1):
                failed.append(page_no)
                parts.append(f"[Trang {page_no}: không trích được — cần nhập tay]")

    text = "\n\n".join(parts).strip()

    # low_confidence nếu có trang fail hoặc rỗng hoàn toàn -> giáo viên rà kỹ
    return PdfExtractResult(
        text=text,
        num_pages=total_pages,
        low_confidence=bool(failed) or not any_text,
        used_ocr=True,
    )


def extract_pdf_smart(data: bytes) -> PdfExtractResult:
    """Trích text PDF: ưu tiên text-layer (pypdf); nếu là scan ảnh (low_confidence)
    thì OCR bằng engine cấu hình (Azure mặc định, fallback vision LLM nếu cần).
    Không engine nào khả dụng -> trả kết quả pypdf để giáo viên tự nhập tay.
    """
    result = extract_pdf_text(data)
    if not result.low_confidence:
        return result

    s = get_settings()
    # Thứ tự thử theo engine cấu hình; engine còn lại làm fallback.
    if s.ocr_engine == "azure":
        order = [("azure", s.azure_ocr_available), ("qwen", llm_available())]
    else:
        order = [("qwen", llm_available()), ("azure", s.azure_ocr_available)]

    for engine, available in order:
        if not available:
            continue
        try:
            ocr = ocr_pdf_azure(data) if engine == "azure" else ocr_pdf(data)
            if ocr.text:
                return ocr
        except (PdfIngestError, LLMError) as exc:
            logger.warning("OCR engine %s lỗi: %s", engine, exc)

    return result  # mọi engine hỏng/không có -> giữ kết quả pypdf
