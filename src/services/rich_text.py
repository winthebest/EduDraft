"""Rich text (RTE) cho ô sửa nội dung giáo án — định dạng con HTML khóa theo chuẩn 5512.

Quy ước: giá trị lá trong draft.content_json là CHUỖI. Chuỗi thường (LLM sinh, draft cũ)
đi nhánh cũ y nguyên; chuỗi bắt đầu bằng tag HTML block (``is_rich``) là rich text do GV
định dạng trong Editor (Tiptap). Tập tag/thuộc tính bị KHÓA hẹp (xem _ALLOWED_*): đậm,
nghiêng, gạch chân/ngang, màu chữ, tô nền, chỉ số trên/dưới, danh sách, link — KHÔNG
font/cỡ chữ/canh lề/bảng vì chuẩn trình bày CV 5512 do export_docx quyết định.

3 nơi dùng chung module này:
- ``sanitize_html``  : làm sạch khi LƯU draft (PUT /draft) — chống XSS/tag lạ.
- ``html_to_text``   : hạ về text thuần cho evaluator/checklist/prompt LLM.
- export_docx        : parse subset này -> run python-docx (walker riêng bên đó).
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

import nh3

# Chuỗi bắt đầu bằng 1 tag block của bộ RTE -> coi là rich text. Regex bám sát output
# Tiptap (luôn bọc <p>/<ul>/<ol>); text thường bắt đầu bằng "<" trần (vd "<80%") không khớp.
_RICH_RE = re.compile(r"^\s*<(p|ul|ol)[\s>]", re.IGNORECASE)

# Tập tag được phép — khớp toolbar RichTextCell (FE) và walker export_docx.
_ALLOWED_TAGS = {
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "strike",
    "del",
    "mark",
    "sub",
    "sup",
    "ul",
    "ol",
    "li",
    "a",
    "span",
}
_ALLOWED_ATTRIBUTES = {
    "a": {"href"},
    "span": {"style"},  # chỉ giữ color/background-color (lọc ở _clean_style)
}
_ALLOWED_URL_SCHEMES = {"http", "https", "mailto"}

# style trên <span>: chỉ cho màu chữ + màu nền (highlight nhiều màu của Tiptap).
_STYLE_DECL_RE = re.compile(
    r"^(color|background-color)\s*:\s*(#[0-9a-fA-F]{3,8}|rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\))$"
)


def _clean_style(value: str) -> str | None:
    """Giữ lại các khai báo style hợp lệ (màu); rác/nguy hiểm -> bỏ khai báo đó."""
    kept = []
    for decl in value.split(";"):
        decl = decl.strip()
        if decl and _STYLE_DECL_RE.match(decl):
            kept.append(decl)
    return "; ".join(kept) if kept else None


def _attribute_filter(tag: str, attr: str, value: str) -> str | None:
    if tag == "span" and attr == "style":
        return _clean_style(value)
    return value


def is_rich(value: Any) -> bool:
    """True nếu ``value`` là chuỗi rich text (HTML subset RTE)."""
    return isinstance(value, str) and bool(_RICH_RE.match(value))


def sanitize_html(html: str) -> str:
    """Làm sạch HTML về đúng subset cho phép (gọi khi LƯU draft)."""
    return nh3.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        url_schemes=_ALLOWED_URL_SCHEMES,
        attribute_filter=_attribute_filter,
        link_rel="noopener noreferrer",
    )


@lru_cache(maxsize=512)
def html_to_text(html: str) -> str:
    """Hạ rich text về text thuần: <p>/<li> thành dòng, bỏ mọi tag.

    Dùng ở evaluator/checklist/prompt LLM — các nơi này chấm/đọc NỘI DUNG, không cần
    định dạng. Cache vì cùng 1 draft bị đọc lặp nhiều lần trong 1 request.
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    lines: list[str] = []
    blocks = soup.find_all(["p", "li"])
    if not blocks:  # không có block nào (khó xảy ra với output Tiptap) -> lấy text trần
        return soup.get_text(" ", strip=True)
    for block in blocks:
        # Separator RỖNG để không chèn space vào giữa tag inline (H<sub>2</sub>O -> "H2O");
        # khoảng trắng giữa các từ đã nằm sẵn trong text gốc.
        text = block.get_text("").strip()
        if block.name == "li":
            text = f"- {text}"
        lines.append(text)
    # Giữ dòng rỗng của <p></p> ở giữa, nhưng cắt rỗng thừa 2 đầu.
    return "\n".join(lines).strip()


def plain(value: Any) -> str:
    """Chuỗi text thuần từ 1 giá trị lá draft: rich -> strip HTML, còn lại str như cũ."""
    if value is None:
        return ""
    if is_rich(value):
        return html_to_text(value)
    return str(value)


def plain_if_rich(value: Any) -> Any:
    """Như ``plain`` nhưng GIỮ NGUYÊN giá trị không phải rich (kể cả kiểu số/None).

    Dùng khi dựng payload/prompt từ draft mà không muốn ép mọi thứ thành chuỗi."""
    return html_to_text(value) if is_rich(value) else value


def sanitize_rich_leaves(value: Any, _depth: int = 0) -> Any:
    """Đi đệ quy payload draft GV gửi lên, sanitize MỌI chuỗi lá là rich text.

    Chuỗi thường giữ nguyên tuyệt đối (không escape) — chỉ chuỗi ``is_rich`` bị làm sạch.
    Giới hạn độ sâu để payload ác ý không đệ quy vô hạn.
    """
    if _depth > 12:
        return value
    if isinstance(value, str):
        return sanitize_html(value) if is_rich(value) else value
    if isinstance(value, list):
        return [sanitize_rich_leaves(v, _depth + 1) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_rich_leaves(v, _depth + 1) for k, v in value.items()}
    return value
