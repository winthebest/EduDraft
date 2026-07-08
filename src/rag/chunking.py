"""Document chunking utilities for RAG.

Chunk theo mục (heading Markdown) + gộp đoạn tới ~max_chars có overlap, lọc nhiễu
Markdown và gắn content_type cho mỗi chunk. Thiết kế cho OCR prebuilt-layout của SGK
(nhiều dòng trống, tag <figure>, comment trang) — tránh băm vụn như bản RAG-lite cũ.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from src.rag.ids import stable_chunk_id
from src.rag.schemas import RagChunk, RagDocument

# Marker do OCR chèn cho trang không trích được (xem ingest.ocr_pdf_azure). Không
# nên nhúng vào vector store -> bỏ qua khi chunk để RAG không trả về dòng rác này.
_OCR_FAIL_MARKER_RE = re.compile(
    r"^\s*\[Trang\s+\d+:.*?(?:không trích được|cần nhập tay).*?\]\s*$",
    re.IGNORECASE,
)

# --- Lọc nhiễu Markdown do prebuilt-layout sinh ra (xem Bài_2_ocr.md) ---
# Comment trang (PageHeader/PageFooter/PageBreak) và tag <figure>/</figure> đứng riêng:
# không phải nội dung học -> bỏ trước khi chunk.
_HTML_COMMENT_RE = re.compile(r"^\s*<!--.*-->\s*$")
# Marker sang trang do OCR (Azure prebuilt-layout) chèn -> đếm để gắn số TRANG cho chunk.
_PAGEBREAK_RE = re.compile(r"<!--\s*PageBreak\s*-->", re.IGNORECASE)
_FIGURE_TAG_RE = re.compile(r"^\s*</?figure>\s*$", re.IGNORECASE)
# <figcaption>...</figcaption>: giữ phần text bên trong (thường là "Hình x.y ..."), bỏ tag.
_FIGCAPTION_RE = re.compile(r"<figcaption>(.*?)</figcaption>", re.IGNORECASE | re.DOTALL)

# --- Bảng HTML do prebuilt-layout sinh (xem bai7_ocr.md: <table><tr><td>...) ---
# prebuilt-layout xuất bảng thành HTML, mỗi tag 1 dòng -> nếu để nguyên, từng ô <td>X</td>
# thành 1 "đoạn" rác trong vector store. Gộp cả block thành text gọn: ô cách nhau " | ",
# hàng xuống dòng, cả bảng là 1 KHỐI (không dòng trống bên trong) để chunk không băm vụn.
_TABLE_BLOCK_RE = re.compile(r"<table>(.*?)</table>", re.IGNORECASE | re.DOTALL)
_TABLE_ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
_TABLE_CELL_RE = re.compile(r"<t[dh]>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
# Tag bảng đứng lẻ 1 dòng (bảng méo, thiếu </table> -> regex block không khớp) -> lọc fallback.
_TABLE_TAG_RE = re.compile(r"^\s*</?(?:table|tr|td|th)\b[^>]*>\s*$", re.IGNORECASE)

# Ký tự OCR render hỏng: ô checkbox ☐/☑/☒ thay cho ký hiệu/hình không đọc được (Bài 7: 29 lần,
# tạo chunk rác "Ge As Se ☒ Br ☒ ☒..."). Dòng chỉ toàn ô này -> bỏ; lẫn trong câu -> gỡ.
_BALLOT_ONLY_RE = re.compile(r"^[\s☐☑☒]+$")
_BALLOT_INLINE_RE = re.compile(r"\s*[☐☑☒]+\s*")


def _collapse_html_tables(text: str) -> str:
    """Gộp mỗi block ``<table>..</table>`` thành text gọn (giữ dữ liệu, bỏ rác tag).

    Mỗi ``<tr>`` -> 1 hàng, ô (``<td>``/``<th>``) nối bằng ``" | "``; bỏ ô rỗng; cả bảng
    thành 1 khối nhiều dòng (không chèn dòng trống) để ``chunk_documents`` giữ nguyên khối.
    Bảng không có ô nào -> rỗng (coi như bỏ).
    """

    def _repl(match: re.Match[str]) -> str:
        rows: list[str] = []
        for row in _TABLE_ROW_RE.findall(match.group(1)):
            cells = [c.strip() for c in _TABLE_CELL_RE.findall(row)]
            cells = [c for c in cells if c]
            if cells:
                rows.append(" | ".join(cells))
        return "\n".join(rows)

    return _TABLE_BLOCK_RE.sub(_repl, text)


# Luật gắn content_type cho từng chunk (rule-based trên heading Markdown + đầu đoạn).
# Giá trị khớp ContentType trong schema.py để sau này nối thẳng. Khớp đầu tiên thắng;
# không khớp -> "core_knowledge" (mặc định cho nội dung kiến thức). Nhãn sai vẫn an toàn
# vì retrieval lọc content_type theo kiểu mềm + fallback (xem vector_store.query_chunks).
_CONTENT_TYPE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"mục\s*tiêu|học\s*xong\s*bài", re.IGNORECASE), "objectives"),
    (re.compile(r"bài\s*tập|luyện\s*tập|vận\s*dụng|thực\s*hành", re.IGNORECASE), "exercise"),
    (re.compile(r"khởi\s*động|mở\s*đầu|xác\s*định\s*vấn\s*đề|dẫn\s*nhập", re.IGNORECASE), "warmup"),
    (re.compile(r"ghi\s*nhớ|tóm\s*tắt|kết\s*luận|em\s*đã\s*học", re.IGNORECASE), "summary"),
    (re.compile(r"em\s*có\s*biết|mở\s*rộng|tìm\s*hiểu\s*thêm", re.IGNORECASE), "enrichment"),
    (re.compile(r"câu\s*hỏi", re.IGNORECASE), "activity_question"),
    (re.compile(r"ví\s*dụ", re.IGNORECASE), "example"),
]
# Trang bài tập: các mục "Bài 1.", "Bài 2:" ... (khác tiêu đề bài học "Bài 2" không dấu câu).
_EXERCISE_ITEM_RE = re.compile(r"^\s*Bài\s+\d+\s*[.:]", re.IGNORECASE | re.MULTILINE)
# Caption hình: dòng bắt đầu bằng "Hình 4.1 ..." (rule rất ổn định với SGK).
_FIGURE_CAPTION_RE = re.compile(r"^\s*hình\s+\d", re.IGNORECASE)

# Heading mục đánh số ("1 THÀNH PHẦN", "II KHỐI LƯỢNG", "2. Cấu trúc") -> kết thúc vùng MỞ ĐẦU.
# Warm-up SGK là câu hỏi mở đầu NẰM TRƯỚC mục 1, thường không có heading riêng -> dò theo vị trí.
_SECTION_HEADING_RE = re.compile(r"^\s*(?:\d+|[IVXLCDM]+)\b")
# Tín hiệu câu hỏi/đề bài mở đầu (warm-up thường là yêu cầu "Hãy...", "Quan sát...", có dấu ?).
_WARMUP_CUE_RE = re.compile(r"\bhãy\b|\?|quan\s*sát|em\s*có\s*nhận\s*xét", re.IGNORECASE)

# Dòng quảng cáo do nguồn web chèn (cào từ kenhgiaovien/fidutech...) -> bỏ khi làm sạch.
_AD_LINE_RE = re.compile(
    r"kenhgiaovien|fidutech|zalo|"
    r"giáo\s*án\s*(word|powerpoint|điện\s*tử)|"
    r"^\s*=>.*giáo\s*án|^\s*có\s*giáo\s*án\s*điện\s*tử",
    re.IGNORECASE,
)


def clean_ocr_text(text: str) -> str:
    """Làm sạch text OCR trước khi chunk/ingest.

    Tái dùng bộ lọc của ``chunk_documents`` (marker trang lỗi, comment trang, tag
    ``<figure>``, giữ text trong figcaption) + bỏ dòng quảng cáo nguồn web. Gộp nhiều
    dòng trống liên tiếp. Dùng cho luồng INGEST persistent (cũng dùng được cho ephemeral).
    """
    out: list[str] = []
    for raw in _collapse_html_tables(text).splitlines():
        stripped = raw.strip()
        if _OCR_FAIL_MARKER_RE.match(raw):
            continue
        if _FIGURE_TAG_RE.match(stripped) or _HTML_COMMENT_RE.match(stripped):
            continue
        if _TABLE_TAG_RE.match(stripped):
            continue  # tag bảng sót (bảng méo) -> bỏ
        if _BALLOT_ONLY_RE.match(stripped):
            continue  # dòng chỉ toàn ô OCR hỏng ☒ -> bỏ
        if _AD_LINE_RE.search(stripped):
            continue
        line = _FIGCAPTION_RE.sub(lambda m: m.group(1), raw)
        line = _TABLE_CELL_RE.sub(lambda m: m.group(1), line)  # gỡ <td>X</td> sót -> X
        line = _BALLOT_INLINE_RE.sub(" ", line)  # gỡ ☒ lẫn trong câu
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


_DEFAULT_CONTENT_TYPE = "core_knowledge"


def _clean_heading(raw_heading: str) -> str | None:
    """Chuẩn hoá text heading; trả None nếu là rác (icon OCR đọc nhầm: '8', '88', '?').

    SGK scan có nhiều ô icon/câu hỏi bị OCR thành heading vô nghĩa -> loại để không tạo
    ranh giới chunk giả và không thành heading rác.
    """
    text = raw_heading.lstrip("#").strip()
    if sum(c.isalpha() for c in text) < 2:
        return None
    return text


def classify_content_type(heading: str, text: str) -> str:
    """Gắn nhãn loại nội dung cho 1 chunk từ heading + nội dung.

    Tín hiệu mạnh nhất là heading (prebuilt-layout xuất heading thành '#'); ngoài ra dò
    "Bài N." (trang bài tập) trong toàn text và "Hình x.y" ở đầu (caption).
    """
    head = heading.strip()
    body = text.strip()
    first_line = body.splitlines()[0] if body else ""
    if _FIGURE_CAPTION_RE.match(head) or _FIGURE_CAPTION_RE.match(first_line):
        return "figure_caption"
    if _EXERCISE_ITEM_RE.search(body):
        return "exercise"
    probe = f"{head}\n{body[:200]}"
    for pattern, content_type in _CONTENT_TYPE_RULES:
        if pattern.search(probe):
            return content_type
    return _DEFAULT_CONTENT_TYPE


def document_from_dict(data: dict[str, Any]) -> RagDocument:
    """Convert the existing repository document dict into a typed document."""
    return RagDocument(
        id=data.get("id"),
        project_id=data.get("project_id"),
        filename=data.get("filename", ""),
        content=data.get("content", "") or "",
        metadata=data.get("metadata") or data.get("metadata_json") or {},
    )


def _overlap_tail(text: str, overlap: int) -> str:
    """Lấy đuôi ~overlap ký tự của chunk để vắt sang chunk sau (giữ mạch ngữ cảnh)."""
    if overlap <= 0 or len(text) <= overlap:
        return text if overlap > 0 else ""
    tail = text[-overlap:]
    # cắt gọn về ranh giới từ để không đứt giữa chữ
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail


def chunk_documents(
    documents: Iterable[RagDocument | dict[str, Any]],
    *,
    max_chars: int = 800,
    overlap: int = 120,
) -> list[RagChunk]:
    """Chunk theo MỤC (heading Markdown) + gộp đoạn tới ~max_chars, có overlap.

    Khác bản RAG-lite cũ (cắt ở mỗi dòng trống -> chunk vụn): gộp các đoạn trong cùng một
    mục cho tới khi đạt ``max_chars`` rồi mới chốt, vắt ``overlap`` ký tự sang chunk sau.
    Heading mới là ranh giới cứng (chốt chunk, không vắt overlap qua mục) để giữ tín hiệu
    heading -> content_type. Lọc nhiễu Markdown (comment trang, tag <figure>, heading rác).
    """
    chunks: list[RagChunk] = []

    for doc_like in documents:
        doc = document_from_dict(doc_like) if isinstance(doc_like, dict) else doc_like
        heading = ""
        intro_zone = True  # còn ở vùng mở đầu (trước mục đánh số 1) -> nơi có warm-up
        chunk_index = 0
        current_page = 1  # tăng mỗi <!-- PageBreak --> -> số trang (theo file) của chunk
        buf_parts: list[str] = []  # các đoạn của chunk đang gom
        buf_len = 0
        para_lines: list[str] = []  # các dòng của đoạn đang đọc

        def flush(*, carry_overlap: bool) -> None:
            """Chốt buffer hiện tại thành 1 chunk; giữ phần overlap cuối nếu carry_overlap."""
            nonlocal chunk_index, buf_parts, buf_len
            text = "\n\n".join(buf_parts).strip()
            if not text:
                buf_parts, buf_len = [], 0
                return

            content_type = classify_content_type(heading, text)
            # Warm-up SGK = câu hỏi mở đầu trước mục 1, thường không có heading -> classify ra
            # mặc định core_knowledge. Ở vùng mở đầu + có tín hiệu câu hỏi -> đánh dấu warmup
            # (không động tới objectives/exercise... đã nhận đúng để khỏi phá nhãn khác).
            if intro_zone and content_type == _DEFAULT_CONTENT_TYPE and _WARMUP_CUE_RE.search(text):
                content_type = "warmup"
            chunk_metadata = {
                **(doc.metadata or {}),
                "content_type": content_type,
                "page": current_page,  # số trang (theo file OCR) để hiển thị nguồn
                "chunk_index": chunk_index,  # thứ tự đoạn trong tài liệu -> "Đoạn N"
            }
            chunk_data = {
                "project_id": doc.project_id,
                "doc_id": doc.id,
                "filename": doc.filename,
                "heading": heading,
                "text": text,
                "chunk_index": chunk_index,
                "metadata": chunk_metadata,
            }
            chunks.append(RagChunk(id=stable_chunk_id(chunk_data), **chunk_data))
            chunk_index += 1

            tail = _overlap_tail(text, overlap) if carry_overlap else ""
            buf_parts = [tail] if tail else []
            buf_len = len(tail)

        def end_paragraph() -> None:
            """Kết thúc đoạn đang gom (para_lines) và đẩy vào buffer chunk."""
            nonlocal buf_parts, buf_len, para_lines
            para = "\n".join(para_lines).strip()
            para_lines = []
            if not para:
                return
            # đoạn mới làm chunk vượt ngưỡng -> chốt chunk hiện tại trước (giữ overlap)
            if buf_len and buf_len + len(para) > max_chars:
                flush(carry_overlap=True)
            buf_parts.append(para)
            buf_len += len(para) + 2

        # Gộp bảng HTML thành text gọn TRƯỚC khi tách dòng (xem _collapse_html_tables).
        for raw in _collapse_html_tables(doc.content).splitlines():
            if _OCR_FAIL_MARKER_RE.match(raw):
                continue  # bỏ marker trang OCR lỗi
            stripped = raw.strip()
            if _PAGEBREAK_RE.search(stripped):
                current_page += 1  # sang trang mới (đếm trước khi bỏ comment)
                continue
            if _FIGURE_TAG_RE.match(stripped) or _HTML_COMMENT_RE.match(stripped):
                continue  # bỏ tag <figure>/</figure> và comment trang
            if _TABLE_TAG_RE.match(stripped):
                continue  # tag bảng sót (bảng méo, thiếu </table>) -> bỏ rác
            if _BALLOT_ONLY_RE.match(stripped):
                continue  # dòng chỉ toàn ô OCR hỏng ☒ -> bỏ
            line = _FIGCAPTION_RE.sub(lambda m: m.group(1), raw)  # giữ text trong figcaption
            line = _TABLE_CELL_RE.sub(lambda m: m.group(1), line)  # gỡ <td>X</td> sót -> X
            line = _BALLOT_INLINE_RE.sub(" ", line)  # gỡ ☒ lẫn trong câu

            if line.lstrip().startswith("#"):
                cleaned = _clean_heading(line)
                if cleaned is None:
                    continue  # heading rác (icon OCR) -> bỏ, không tạo ranh giới giả
                end_paragraph()
                flush(carry_overlap=False)  # sang mục mới -> không vắt overlap
                heading = cleaned
                if _SECTION_HEADING_RE.match(cleaned):
                    intro_zone = False  # đã vào mục đánh số -> hết vùng mở đầu
            elif stripped == "":
                end_paragraph()
            else:
                para_lines.append(line)

        end_paragraph()
        flush(carry_overlap=False)

    return chunks
