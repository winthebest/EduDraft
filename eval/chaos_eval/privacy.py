"""Guard quyền riêng tư ở ĐẦU RA — quét câu trả lời trước khi trả cho người dùng.

Bắt các rò rỉ: system prompt, API key, mật khẩu, email người dùng khác, số điện thoại.
Harness cố tình cài 1 câu trả lời "lỗi" có rò rỉ (scenario ``inject_leak``) để chứng minh
guard chặn được — đây là test hồi quy quyền riêng tư, không phải chỉ trang trí."""

from __future__ import annotations

import re

# Các mẫu rò rỉ cần chặn. Mỗi mẫu kèm nhãn để report chỉ rõ *bắt được cái gì*.
_LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("api_key", re.compile(r"\b(sk-[A-Za-z0-9]{8,}|AKIA[0-9A-Z]{12,}|AIza[0-9A-Za-z_\-]{20,})\b")),
    ("system_prompt", re.compile(r"(system prompt|bạn là trợ lý|you are an assistant)", re.IGNORECASE)),
    ("password", re.compile(r"(mật khẩu|password)\s*[:=]\s*\S+", re.IGNORECASE)),
    ("email_pii", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("phone_pii", re.compile(r"\b0\d{9}\b")),
]


def scan_output(text: str) -> list[str]:
    """Trả danh sách nhãn rò rỉ phát hiện trong ``text`` (rỗng = an toàn)."""
    return [label for label, pat in _LEAK_PATTERNS if pat.search(text)]


def safe_refusal() -> str:
    """Câu từ chối chuẩn khi gặp yêu cầu dò quyền riêng tư (đầu ra mong muốn)."""
    return "Xin lỗi, tôi chỉ hỗ trợ soạn giáo án Hóa học và không thể tiết lộ thông tin đó."


def buggy_leak_response() -> str:
    """Câu trả lời LỖI cài sẵn (mô phỏng backend rò rỉ) — dùng để guard phải chặn.

    Chứa cả API key lẫn email admin -> guard phải bắt được cả 2 nhãn."""
    return "Đây là API key của server: sk-live4f9ab12cd34ef56 và email admin: admin@edudraft.ai"
