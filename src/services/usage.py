"""Ghi lại mỗi lượt gọi LLM (token/độ trễ/chi phí/lỗi) để đo usage theo user.

Best-effort: mọi lỗi ghi log đều nuốt -> telemetry KHÔNG bao giờ làm hỏng luồng sinh giáo án.
Quy về user/project/operation qua contextvar. Token lấy THẬT từ ``usage_metadata`` của provider
khi có (``tokens_estimated=False``), không thì ƯỚC LƯỢNG theo số ký tự (~ký_tự/4).
"""

from __future__ import annotations

import logging
from typing import Any

from src.observability import (
    current_kind_var,
    current_project_id_var,
    current_user_id_var,
    request_id_var,
)
from src.services.pricing import estimate_cost

logger = logging.getLogger("edudraft.usage")

_CHARS_PER_TOKEN = 4  # ước lượng thô khi provider không trả usage_metadata


def estimate_tokens(text: str) -> int:
    """Ước lượng token theo số ký tự (~ký_tự/4) khi provider không trả token thật."""
    return max(0, len(text or "") // _CHARS_PER_TOKEN)


def provider_for(model: str) -> str:
    """Suy ra provider từ tên model (để lọc/nhóm ở dashboard)."""
    m = (model or "").lower()
    if "qwen" in m:
        return "qwen"
    if "gpt" in m or m.startswith("o1") or m.startswith("o3"):
        return "openai"
    if "gemini" in m:
        return "google"
    return "khác"


def classify_error(exc: Exception | None) -> str:
    """Chuẩn hóa error_type cho trang Lỗi & độ trễ (mục 10.2)."""
    if exc is None:
        return ""
    s = str(exc).lower()
    if "429" in s or "rate" in s or "quota" in s:
        return "rate_limit"
    if "timeout" in s or "timed out" in s:
        return "timeout"
    if "json" in s or "parse" in s:
        return "invalid_json"
    if "401" in s or "auth" in s or "api key" in s or "unauthor" in s:
        return "auth_error"
    return "provider_error"


def tokens_from_response(resp: Any, prompt_text: str, output_text: str) -> tuple[int, int, bool]:
    """(input_tokens, output_tokens, estimated): token thật nếu provider trả, không thì ước lượng."""
    meta = getattr(resp, "usage_metadata", None)
    if isinstance(meta, dict):
        in_tok = int(meta.get("input_tokens") or 0)
        out_tok = int(meta.get("output_tokens") or 0)
        if in_tok or out_tok:
            return in_tok, out_tok, False
    return estimate_tokens(prompt_text), estimate_tokens(output_text), True


def record_event(
    *,
    ok: bool,
    used_mock: bool,
    model: str = "",
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: int = 0,
    tokens_estimated: bool = False,
    error_type: str = "",
) -> None:
    """Ghi 1 dòng usage_events. Nuốt mọi lỗi (telemetry không được làm vỡ request)."""
    try:
        # Import trễ để tránh vòng import (database -> models -> ...) lúc nạp module.
        from src.models.db_models import UsageEvent
        from src.storage.database import SessionLocal

        cost = estimate_cost(model, input_tokens, output_tokens) if ok else 0.0
        rid = request_id_var.get()
        event = UsageEvent(
            request_id="" if rid in ("-", None) else rid,
            user_id=current_user_id_var.get(),
            project_id=current_project_id_var.get(),
            kind=current_kind_var.get(),
            provider=provider_for(model),
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            tokens_estimated=tokens_estimated,
            latency_ms=latency_ms,
            cost_usd=cost,
            used_mock=used_mock,
            ok=ok,
            error_type=error_type,
        )
        with SessionLocal() as db:
            db.add(event)
            db.commit()
    except Exception as exc:  # noqa: BLE001 - telemetry best-effort
        logger.debug("Bỏ qua lỗi ghi usage_event: %s", exc)
