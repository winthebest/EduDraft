"""Client LLM OpenAI-compatible + gọi-và-parse-JSON có retry per-call (mục 10).

Triết lý: generator gọi `call_json`. Nếu không có key thật hoặc lỗi sau retry,
caller bắt `LLMError` và rơi về mock fallback của riêng nhóm module đó.
"""
from __future__ import annotations

import json
import logging
import re
import time

from src.config import get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Gọi LLM thất bại sau khi đã retry, hoặc output không parse được JSON."""


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def llm_available() -> bool:
    return get_settings().llm_available


def get_llm(temperature: float | None = None, model: str | None = None):
    """Khởi tạo ChatOpenAI (lazy import để test không cần network).

    ``temperature`` ghi đè cấu hình mặc định — dùng cho tác vụ cần tất định
    (vd phân loại loại bài FR-18 nên đặt ≈ 0).
    ``model`` ghi đè model mặc định — cho phép định tuyến model theo tác vụ
    (classify vs generator) khi vẫn dùng chung 1 provider/base_url.
    """
    from langchain_openai import ChatOpenAI

    s = get_settings()
    kwargs: dict = {
        "model": model or s.resolved_model,
        "api_key": s.openai_api_key,
        "temperature": s.llm_temperature if temperature is None else temperature,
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


def call_vision(prompt: str, images_b64: list[str], system: str | None = None) -> str:
    """Gọi model vision (FR-02 OCR). Trả text thuần (không ép JSON).

    Dùng VISION_MODEL (mặc định gpt-4o) — gpt-4o-mini không đủ cho SGK scan.
    Raise LLMError nếu không có key thật.
    """
    if not llm_available():
        raise LLMError("Chưa cấu hình OPENAI_API_KEY thật — không OCR được.")

    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    s = get_settings()
    kwargs: dict = {
        "model": s.vision_model,
        "api_key": s.openai_api_key,
        "temperature": 0,  # OCR cần ổn định
        "timeout": s.llm_timeout_seconds,
        "max_retries": 0,
    }
    if s.openai_base_url.strip():
        kwargs["base_url"] = s.openai_base_url.strip()
    llm = ChatOpenAI(**kwargs)

    content: list[dict] = [{"type": "text", "text": prompt}]
    for b64 in images_b64:
        content.append(
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
        )
    messages = []
    if system:
        messages.append(SystemMessage(content=system))
    messages.append(HumanMessage(content=content))

    try:
        resp = llm.invoke(messages)
    except Exception as exc:  # noqa: BLE001 - gom lỗi để caller fallback
        raise LLMError(f"Gọi vision thất bại: {exc}") from exc
    return resp.content if isinstance(resp.content, str) else str(resp.content)


def call_json(
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 1,
    temperature: float | None = None,
    model: str | None = None,
) -> dict:
    """Gọi LLM, ép JSON object. Retry tối đa `max_retries` lần khi lỗi.

    ``model`` ghi đè model mặc định (định tuyến theo tác vụ).
    Raise LLMError nếu không có key thật hoặc thất bại sau khi retry.
    """
    if not llm_available():
        raise LLMError("Chưa cấu hình OPENAI_API_KEY thật — dùng mock fallback")

    from langchain_core.messages import HumanMessage, SystemMessage

    llm = get_llm(temperature=temperature, model=model)
    used_model = model or get_settings().resolved_model
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]

    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        start = time.perf_counter()
        try:
            resp = llm.invoke(messages)
            content = resp.content if isinstance(resp.content, str) else str(resp.content)
            data = _extract_json(content)
            if not isinstance(data, dict):
                raise LLMError("Output JSON không phải object")
            logger.info(
                "LLM call_json model=%s trong %.2fs (lần %d, %d ký tự out)",
                used_model,
                time.perf_counter() - start,
                attempt + 1,
                len(content),
            )
            return data
        except Exception as exc:  # noqa: BLE001 - gom mọi lỗi để retry/fallback
            logger.warning(
                "LLM call_json LỖI model=%s lần %d sau %.2fs: %s",
                used_model,
                attempt + 1,
                time.perf_counter() - start,
                exc,
            )
            last_err = exc
            continue
    raise LLMError(f"Gọi LLM thất bại sau {max_retries + 1} lần: {last_err}")
