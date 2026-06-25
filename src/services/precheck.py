"""Bước 9 (flow) — kiểm tra giáo án trước khi xuất (rule-based, không LLM).

Cảnh báo hai nhóm vấn đề thường gặp khi dạy thực tế:
- Tổng thời lượng tiến trình lệch thời lượng tiết.
- Học liệu phụ thuộc Internet (video/liên kết) -> cần phương án mất mạng.
"""
from __future__ import annotations

from typing import Any

from src.services.checklist import total_duration

# Từ khóa cho thấy học liệu cần Internet (quét tiêu đề/mục II + loại video).
_NET_KEYWORDS = ("video", "internet", "liên kết", "đường link", "online", "youtube", "mạng")


def _warn(message: str, suggestion: str = "") -> dict[str, str]:
    return {"message": message, "suggestion": suggestion}


def _has_internet_dependency(content: dict[str, Any]) -> bool:
    generated = content.get("generated_materials") or []
    if any(m.get("type") == "video" for m in generated):
        return True
    blob = " ".join(
        [
            *(str(m.get("title", "")) for m in generated),
            *(str(x) for x in (content.get("materials") or [])),
        ]
    ).lower()
    return any(k in blob for k in _NET_KEYWORDS)


def run_precheck(content: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Trả ``{total_minutes, target_minutes, warnings: [{message, suggestion}]}``."""
    total = total_duration(content)
    target = int(context.get("duration_minutes") or 45)
    warnings: list[dict[str, str]] = []

    if total == 0:
        warnings.append(
            _warn(
                "Tiến trình chưa có thời lượng cho các hoạt động.",
                "Điền số phút cho từng hoạt động ở mục III.",
            )
        )
    elif total > target:
        warnings.append(
            _warn(
                f"Tổng thời gian dự kiến {total} phút, vượt thời lượng tiết {target} phút "
                f"({total - target} phút).",
                "Giảm thời lượng một hoạt động hoặc chuyển bớt nội dung thành nhiệm vụ về nhà.",
            )
        )
    elif total < target:
        warnings.append(
            _warn(
                f"Tổng thời gian dự kiến {total} phút, thiếu {target - total} phút so với "
                f"thời lượng tiết {target} phút.",
                "Bổ sung hoặc kéo dài một hoạt động cho đủ thời lượng.",
            )
        )

    if _has_internet_dependency(content):
        warnings.append(
            _warn(
                "Có học liệu phụ thuộc Internet (video/liên kết).",
                "Tải video trước hoặc chuẩn bị chuỗi hình ảnh dự phòng khi mất mạng.",
            )
        )

    return {"total_minutes": total, "target_minutes": target, "warnings": warnings}
