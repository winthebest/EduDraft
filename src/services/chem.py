"""Render công thức hóa học: chỉ số dưới (subscript) đúng chuẩn.

- UI nhận chuỗi có sẵn ký tự Unicode subscript (H₂O) -> render trực tiếp.
- DOCX cần tách thành các run normal / subscript -> dùng `formula_runs`.

Quy tắc: một chữ số là *subscript* nếu ký tự liền trước là chữ cái hoặc ')'.
Hệ số đứng đầu (vd "2NaOH") giữ nguyên cỡ thường.
"""

from __future__ import annotations

_NORMAL = "0123456789"
_SUB = "₀₁₂₃₄₅₆₇₈₉"
_TO_SUB = str.maketrans(_NORMAL, _SUB)
_SUB_TO_NORMAL = {s: n for s, n in zip(_SUB, _NORMAL)}


def to_unicode_subscript(text: str) -> str:
    """Chuyển 'H2SO4' -> 'H₂SO₄' theo quy tắc chữ số sau chữ cái/')'."""
    out: list[str] = []
    prev = ""
    for ch in text:
        if ch in _NORMAL and (prev.isalpha() or prev == ")"):
            out.append(ch.translate(_TO_SUB))
        else:
            out.append(ch)
        prev = ch
    return "".join(out)


def formula_runs(text: str) -> list[tuple[str, bool]]:
    """Tách chuỗi thành các run (đoạn_text, is_subscript) cho python-docx.

    Xử lý cả ký tự Unicode subscript có sẵn lẫn chữ số thường cần hạ xuống.
    """
    runs: list[tuple[str, bool]] = []
    prev = ""
    for ch in text:
        if ch in _SUB_TO_NORMAL:
            sub_char, is_sub = _SUB_TO_NORMAL[ch], True
        elif ch in _NORMAL and (prev.isalpha() or prev == ")"):
            sub_char, is_sub = ch, True
        else:
            sub_char, is_sub = ch, False
        # Gộp với run trước nếu cùng loại
        if runs and runs[-1][1] == is_sub:
            runs[-1] = (runs[-1][0] + sub_char, is_sub)
        else:
            runs.append((sub_char, is_sub))
        prev = ch
    return runs
