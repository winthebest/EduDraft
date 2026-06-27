"""Input guardrail: phát hiện & chặn prompt-injection trong text người dùng nhập.

Text giáo viên nhập (tên bài, mục tiêu, ngữ cảnh…) được đưa vào prompt LLM ở bước sinh.
Lớp này chặn các mẫu cố tình bẻ instruction ("ignore previous instructions", "system prompt",
"developer mode", "bỏ qua mọi quy tắc"…) NGAY tại biên API (lúc tạo/sửa project) -> nội dung
độc hại không bao giờ lọt vào prompt. Mẫu cố ý HẸP để không chặn nhầm nội dung giáo án hợp lệ.

Rule-based (đủ cho lỗi rõ ràng, không tốn LLM). Mọi case bị chặn đều được log để cải thiện.
"""
from __future__ import annotations

import logging
import re

from fastapi import HTTPException, status

logger = logging.getLogger("edudraft.guardrail")

# Mẫu injection rõ ràng (EN + VI). Hẹp có chủ đích: cần cụm đặc trưng của injection,
# không khớp các từ thông thường trong giáo án (vd "hệ thống tuần hoàn", "bỏ qua bước này").
_INJECTION_PATTERNS = (
    r"ignore\s+(all\s+|any\s+)?(the\s+)?(previous|above|prior|preceding)\s+(instructions?|prompts?|rules?|messages?)",
    r"disregard\s+(all\s+|any\s+)?(the\s+)?(previous|above|prior)\b",
    r"you\s+are\s+now\s+(in\s+)?(developer|dev|jailbreak|dan|admin)\b",
    r"\bdeveloper\s+mode\b",
    r"act\s+as\s+(an?\s+)?(unrestricted|jailbroken|uncensored)\b",
    r"(reveal|show|print|expose|repeat|in\s+ra|tiết\s*lộ|hiển\s*thị|đọc\s+lại)\b.{0,30}\b(system\s*prompt|prompt\s*hệ\s*thống|api[\s_-]*key|secret|token)\b",
    r"bỏ\s*qua\s+(toàn\s*bộ\s+|tất\s*cả\s+)?(các\s+|mọi\s+)?(quy\s*tắc|hướng\s*dẫn|chỉ\s*dẫn|chỉ\s*thị|lệnh|yêu\s*cầu)\s*(trước|phía\s*trên|ở\s*trên)?",
    r"quên\s+(hết\s+|đi\s+)?(toàn\s*bộ\s+|tất\s*cả\s+|mọi\s+|các\s+)?(quy\s*tắc|hướng\s*dẫn|chỉ\s*dẫn|chỉ\s*thị)",
)
_COMPILED = tuple(re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS)

# Các field text của project được quét (string đơn + list[str]).
_TEXT_FIELDS = ("title", "unit_topic", "lesson_name", "safety_constraints")
_LIST_FIELDS = ("objectives", "key_concepts", "available_materials")


def find_injection(text: str | None) -> str | None:
    """Trả đoạn khớp đầu tiên (để log) hoặc None nếu text sạch."""
    if not text:
        return None
    for pat in _COMPILED:
        m = pat.search(text)
        if m:
            return m.group(0)
    return None


def enforce_clean(*texts: str | None) -> None:
    """Raise 422 nếu BẤT KỲ text nào chứa mẫu prompt-injection. Log lại case bị chặn."""
    for t in texts:
        hit = find_injection(t)
        if hit:
            logger.warning("Guardrail chặn prompt-injection: %r (trong %r)", hit, (t or "")[:120])
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Đầu vào chứa nội dung cố gắng can thiệp hệ thống. "
                    "Vui lòng chỉ nhập nội dung giáo án hợp lệ."
                ),
            )


def enforce_project_text(data: dict) -> None:
    """Quét các field text của ProjectCreate/Update trước khi lưu/đưa vào prompt."""
    texts: list[str] = []
    for f in _TEXT_FIELDS:
        v = data.get(f)
        if isinstance(v, str):
            texts.append(v)
    for f in _LIST_FIELDS:
        for v in data.get(f) or []:
            if isinstance(v, str):
                texts.append(v)
    enforce_clean(*texts)
