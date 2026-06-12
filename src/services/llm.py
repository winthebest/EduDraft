"""Client LLM OpenAI-compatible + gọi-và-parse-JSON có retry per-call (mục 10).

Triết lý: generator gọi `call_json`. Nếu không có key thật hoặc lỗi sau retry,
caller bắt `LLMError` và rơi về mock fallback của riêng nhóm module đó.
"""
from __future__ import annotations

import json
import re

from src.config import get_settings


class LLMError(RuntimeError):
    """Gọi LLM thất bại sau khi đã retry, hoặc output không parse được JSON."""


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def llm_available() -> bool:
    return get_settings().llm_available


def get_llm():
    """Khởi tạo ChatOpenAI (lazy import để test không cần network)."""
    from langchain_openai import ChatOpenAI

    s = get_settings()
    kwargs: dict = {
        "model": s.resolved_model,
        "api_key": s.openai_api_key,
        "temperature": s.llm_temperature,
        "timeout": s.llm_timeout_seconds,
        "max_retries": 0,  # tự quản lý retry ở call_json
    }
    if s.openai_base_url.strip():
        kwargs["base_url"] = s.openai_base_url.strip()
    return ChatOpenAI(**kwargs)


def _extract_json(text: str) -> dict:
    """Lấy object JSON đầu tiên từ output LLM (bỏ code fence / chữ thừa)."""
    text = text.strip()
    fence = _FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fallback: cắt từ '{' đầu tiên tới '}' cuối cùng
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return json.loads(text[start : end + 1])
    raise LLMError("Không tìm thấy JSON hợp lệ trong output LLM")


def call_json(system_prompt: str, user_prompt: str, max_retries: int = 1) -> dict:
    """Gọi LLM, ép JSON object. Retry tối đa `max_retries` lần khi lỗi.

    Raise LLMError nếu không có key thật hoặc thất bại sau khi retry.
    """
    if not llm_available():
        raise LLMError("Chưa cấu hình OPENAI_API_KEY thật — dùng mock fallback")

    from langchain_core.messages import HumanMessage, SystemMessage

    llm = get_llm()
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]

    last_err: Exception | None = None
    for _ in range(max_retries + 1):
        try:
            resp = llm.invoke(messages)
            content = resp.content if isinstance(resp.content, str) else str(resp.content)
            data = _extract_json(content)
            if not isinstance(data, dict):
                raise LLMError("Output JSON không phải object")
            return data
        except Exception as exc:  # noqa: BLE001 - gom mọi lỗi để retry/fallback
            last_err = exc
            continue
    raise LLMError(f"Gọi LLM thất bại sau {max_retries + 1} lần: {last_err}")
