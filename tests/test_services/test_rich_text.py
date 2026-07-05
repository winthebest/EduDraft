"""Test rich text (RTE): sanitize/strip + walker HTML -> DOCX (string ASCII cho on dinh)."""
import io

from docx import Document as DocxDocument

from src.services.export_docx import build_docx
from src.services.rich_text import (
    html_to_text,
    is_rich,
    plain,
    plain_if_rich,
    sanitize_html,
    sanitize_rich_leaves,
)


def test_is_rich_only_matches_rte_blocks():
    assert is_rich("<p>noi dung</p>")
    assert is_rich("<ul><li>a</li></ul>")
    assert not is_rich("text thuong")
    assert not is_rich("<80% HS dat")  # chuoi so sanh, khong phai HTML
    assert not is_rich(None)
    assert not is_rich(123)


def test_sanitize_strips_dangerous_html():
    dirty = (
        '<p onclick="alert(1)">a<script>bad()</script>'
        '<span style="color:#ff0000;position:fixed">do</span>'
        '<a href="javascript:x">xau</a><a href="https://vd.vn">ok</a><img src="x"></p>'
    )
    out = sanitize_html(dirty)
    assert "script" not in out and "onclick" not in out and "<img" not in out
    assert "position" not in out and "color:#ff0000" in out
    assert 'href="https://vd.vn"' in out and "javascript" not in out


def test_html_to_text_lines_and_chem():
    html = "<p>Dong 1 <strong>dam</strong></p><ul><li>muc A</li><li>H<sub>2</sub>O</li></ul>"
    assert html_to_text(html) == "Dong 1 dam\n- muc A\n- H2O"
    assert plain("<p></p>") == ""  # o rich rong -> coi nhu thieu noi dung
    assert plain("text thuong") == "text thuong"
    assert plain_if_rich(45) == 45  # giu nguyen kieu khong phai chuoi


def test_sanitize_rich_leaves_walks_payload():
    payload = {
        "lesson_overview": "<p>tong quan <script>x()</script><b>dam</b></p>",
        "homework": "text thuong giu nguyen <khong phai tag>",
        "procedure": [
            {"to_chuc_thuc_hien": "<p><mark>note</mark></p>", "duration_minutes": 10}
        ],
    }
    out = sanitize_rich_leaves(payload)
    assert "script" not in out["lesson_overview"] and "<b>dam</b>" in out["lesson_overview"]
    assert out["homework"] == "text thuong giu nguyen <khong phai tag>"
    assert out["procedure"][0]["to_chuc_thuc_hien"] == "<p><mark>note</mark></p>"
    assert out["procedure"][0]["duration_minutes"] == 10


def _docx_text(data: bytes) -> str:
    doc = DocxDocument(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.extend(p.text for p in cell.paragraphs)
    return "\n".join(parts)


def test_build_docx_renders_rich_leaves():
    project = {"title": "Bai test RTE", "subject": "chemistry", "grade_level": 10}
    draft = {
        "lesson_overview": "<p>Tong quan <strong>quan trong</strong> ve H<sub>2</sub>SO<sub>4</sub></p>",
        "objectives": {"kien_thuc": ["Hieu axit"], "nang_luc": [], "pham_chat": []},
        "materials": ["He thong cau hoi"],
        "procedure": [
            {
                "phase": "Mo dau",
                "duration_minutes": 5,
                "muc_tieu": "<p>Khao sat <em>nhanh</em></p>",
                "noi_dung": "text thuong van chay nhanh cu",
                "san_pham": '<p>Cau tra loi <span style="color:#ff0000">dung</span></p>',
                "to_chuc_thuc_hien": (
                    "<p><strong>Buoc 1:</strong> giao nhiem vu</p>"
                    "<ul><li>nhom 1 lam thi nghiem</li><li>nhom 2 quan sat</li></ul>"
                    '<p>Xem them <a href="https://sgk.vn">tai lieu</a></p>'
                ),
            }
        ],
        "homework": "<ol><li>Bai 1 SGK</li><li>Bai 2 SGK</li></ol>",
    }
    data = build_docx(project, draft, [])
    text = _docx_text(data)
    # Khong con tag HTML tho trong file; noi dung van du.
    assert "<p>" not in text and "<strong>" not in text
    for needle in (
        "Tong quan quan trong",
        "Khao sat nhanh",
        "text thuong van chay nhanh cu",
        "Buoc 1:",
        "nhom 1 lam thi nghiem",
        "tai lieu",
        "Bai 1 SGK",
    ):
        assert needle in text, f"thieu: {needle}"


def test_build_docx_renders_rich_objectives():
    """Muc tieu (3 nhom) la rich text -> Word render dinh dang, khong in the tho."""
    project = {"title": "Bai muc tieu RTE", "subject": "chemistry", "grade_level": 10}
    draft = {
        "objectives": {
            "kien_thuc": ["<p>Neu duoc <strong>thanh phan</strong> nguyen tu</p>"],
            "nang_luc": ["<p>Tinh duoc so proton trong H<sub>2</sub>O</p>"],
            "pham_chat": ["Trung thuc"],
        },
        "materials": ["Bang tuan hoan"],
        "procedure": [
            {"phase": "Mo dau", "duration_minutes": 5, "muc_tieu": "x", "noi_dung": "y", "san_pham": "z"}
        ],
    }
    text = _docx_text(build_docx(project, draft, []))
    assert "<strong>" not in text and "<p>" not in text and "<sub>" not in text
    assert "Neu duoc thanh phan nguyen tu" in text
    assert "Tinh duoc so proton" in text
    assert "Trung thuc" in text


def test_build_docx_plain_draft_unchanged():
    """Draft cu (text thuan) phai export y nhu truoc — khong di nham nhanh rich."""
    project = {"title": "Bai cu", "subject": "chemistry", "grade_level": 10}
    draft = {
        "lesson_overview": "Tong quan thuong",
        "procedure": [
            {
                "phase": "Luyen tap",
                "muc_tieu": "Cung co",
                "noi_dung": "Bai tap SGK",
                "san_pham": "Vo ghi",
                "to_chuc_thuc_hien": "Buoc 1: giao bai\nBuoc 2: cham",
            }
        ],
        "homework": "On tap chuong 1",
    }
    text = _docx_text(build_docx(project, draft, []))
    assert "Tong quan thuong" in text and "Buoc 2: cham" in text
