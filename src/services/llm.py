"""Client LLM OpenAI-compatible + gọi-và-parse-JSON có retry per-call (mục 10).

Triết lý: generator gọi `call_json`. Nếu không có key thật hoặc lỗi sau retry,
caller bắt `LLMError` và rơi về mock fallback của riêng nhóm module đó.
"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from typing import Any

from src.config import get_settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Gọi LLM thất bại sau khi đã retry, hoặc output không parse được JSON."""


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)

# Dấu hiệu lỗi TRANSIENT (đáng chờ-rồi-thử-lại) vs lỗi cứng (parse JSON -> thử lại ngay).
# Gồm rate-limit/quota (429, RESOURCE_EXHAUSTED) VÀ quá tải máy chủ (503 UNAVAILABLE,
# "high demand", "overloaded", "try again later") — Gemini hay trả 503 lúc cao điểm.
_TRANSIENT_MARKERS = (
    "429",
    "rate limit",
    "rate_limit",
    "ratelimit",
    "quota",
    "resource_exhausted",
    "resourceexhausted",
    "too many requests",
    "503",
    "unavailable",
    "overloaded",
    "high demand",
    "try again later",
    "temporarily",
)
_BACKOFF_BASE_S = 2.0  # chờ ~2s, 4s, 8s... giữa các lần thử khi lỗi transient
_BACKOFF_CAP_S = 20.0
_RETRY_AFTER_CAP_S = 60.0  # tôn trọng Retry-After của server nhưng không chờ quá lâu

# Nhà cung cấp gợi ý thời gian chờ: header HTTP `Retry-After` hoặc, với Gemini, trường
# `"retryDelay": "12s"` trong body lỗi 429. Bắt cả hai dạng để chờ ĐÚNG thay vì đoán.
_RETRY_AFTER_RE = re.compile(
    r'retry[-_ ]?(?:after|delay)"?\s*[:=]?\s*"?(\d+(?:\.\d+)?)s?|try again in\s+(\d+(?:\.\d+)?)',
    re.IGNORECASE,
)


def _is_transient(exc: Exception) -> bool:
    """True nếu lỗi tạm thời (rate-limit/quota 429 hoặc quá tải 503) -> nên backoff rồi thử
    lại. Lỗi khác (parse JSON, sai prompt) -> retry ngay vô ích, để raise sớm."""
    return any(m in str(exc).lower() for m in _TRANSIENT_MARKERS)


def _retry_after_seconds(exc: Exception) -> float | None:
    """Lấy thời gian chờ nhà cung cấp đề nghị (giây) nếu có: ưu tiên header `Retry-After`
    của response, fallback dò trong message lỗi (vd Gemini `"retryDelay": "12s"`)."""
    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None)
    if headers:
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if raw:
            try:
                return float(raw)
            except (TypeError, ValueError):
                pass
    m = _RETRY_AFTER_RE.search(str(exc))
    if m:
        val = m.group(1) or m.group(2)
        if val:
            return float(val)
    return None


def llm_available() -> bool:
    """True nếu đã cấu hình key LLM thật (không rơi về mock fallback)."""
    return get_settings().llm_available


def get_llm(temperature: float | None = None, model: str | None = None) -> Any:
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

    # Model thinking chạy nhánh streaming (xem _invoke_collecting) -> yêu cầu trả usage trong
    # chunk cuối để vẫn đếm được token thật thay vì ước lượng.
    if _is_thinking_model(kwargs["model"]):
        kwargs["stream_usage"] = True

    # Tùy chọn opt-in cho model lạ (vd Qwen3.5 trên NVIDIA NIM).
    if s.llm_max_tokens > 0:
        kwargs["max_tokens"] = s.llm_max_tokens  # NIM mặc định ~128 -> JSON bị cắt
    if s.llm_json_mode:
        kwargs["model_kwargs"] = {"response_format": {"type": "json_object"}}
    if s.llm_disable_thinking:
        # extra_body là tham số top-level của ChatOpenAI; chat_template_kwargs đẩy vào
        # template chat của NIM/SGLang. Gửi cả 2 tên khóa phổ biến (thinking /
        # enable_thinking) — khóa thừa không dùng tới được bỏ qua.
        kwargs["extra_body"] = {"chat_template_kwargs": {"thinking": False, "enable_thinking": False}}
    return ChatOpenAI(**kwargs)


def _is_thinking_model(model_name: str | None) -> bool:
    """True nếu là model 'thinking' chuyên biệt (Qwen3 *-thinking, QwQ). Các provider này
    (DashScope) BẮT BUỘC stream mode — không stream sẽ trả lỗi 'only supports stream mode'.
    Dùng tên model để tự nhận diện -> chỉ những call này mới đi nhánh streaming."""
    name = (model_name or "").lower()
    return "thinking" in name or "qwq" in name


def _invoke_collecting(llm: Any, messages: list, model_name: str | None) -> Any:
    """Gọi LLM trả về 1 message hoàn chỉnh.

    - Model thường: ``invoke`` (non-streaming) như cũ.
    - Model thinking: ``stream`` rồi gom các chunk lại (DashScope ép stream). Nội dung suy
      luận đi ở ``reasoning_content`` (additional_kwargs), KHÔNG nằm trong ``.content`` — nên
      ``.content`` gom được chính là câu trả lời cuối, ``_extract_json`` parse bình thường.
    """
    if not _is_thinking_model(model_name):
        return llm.invoke(messages)
    acc = None
    for chunk in llm.stream(messages):
        acc = chunk if acc is None else acc + chunk
    if acc is None:
        raise LLMError("Model thinking không trả nội dung nào qua streaming")
    return acc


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

    Dùng VISION_MODEL (mặc định qwen-vl-max qua DashScope) — model nhẹ không đủ cho SGK scan.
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
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
    messages = []
    if system:
        messages.append(SystemMessage(content=system))
    messages.append(HumanMessage(content=content))

    try:
        from src.services.rate_limit import llm_slot

        with llm_slot(s.vision_model):  # OCR vision cũng theo làn RPM riêng của vision model
            resp = llm.invoke(messages)
    except Exception as exc:  # noqa: BLE001 - gom lỗi để caller fallback
        raise LLMError(f"Gọi vision thất bại: {exc}") from exc
    return resp.content if isinstance(resp.content, str) else str(resp.content)


def call_json(
    system_prompt: str,
    user_prompt: str,
    max_retries: int = 2,
    temperature: float | None = None,
    model: str | None = None,
) -> dict:
    """Gọi LLM, ép JSON object. Retry tối đa `max_retries` lần khi lỗi.

    Lỗi rate-limit/quota (429) -> **backoff tăng dần** (2s, 4s...) rồi thử lại — đây là
    nguyên nhân hay nhất khiến nhóm rơi mock (Gemini free tier). Lỗi khác (parse/timeout)
    -> thử lại ngay. Mọi lần thử đều LOG (model, lần, thời gian, có phải rate-limit) để
    trace ngược khi rơi mock. ``model`` ghi đè model mặc định (định tuyến theo tác vụ).
    Raise LLMError nếu không có key thật hoặc thất bại sau khi retry.
    """
    if not llm_available():
        from src.services.usage import record_event

        record_event(ok=True, used_mock=True, model=get_settings().resolved_model)
        raise LLMError("Chưa cấu hình OPENAI_API_KEY thật — dùng mock fallback")

    from langchain_core.messages import HumanMessage, SystemMessage

    llm = get_llm(temperature=temperature, model=model)
    used_model = model or get_settings().resolved_model
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]

    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        start = time.perf_counter()
        try:
            from src.services.rate_limit import llm_slot

            with llm_slot(used_model):  # xếp hàng theo RPM + đồng thời RIÊNG model (no-op nếu tắt)
                resp = _invoke_collecting(llm, messages, used_model)
            content = resp.content if isinstance(resp.content, str) else str(resp.content)
            data = _extract_json(content)
            if not isinstance(data, dict):
                raise LLMError("Output JSON không phải object")
            from src.services.usage import record_event, tokens_from_response

            in_tok, out_tok, estimated = tokens_from_response(resp, f"{system_prompt}\n{user_prompt}", content)
            record_event(
                ok=True,
                used_mock=False,
                model=used_model,
                input_tokens=in_tok,
                output_tokens=out_tok,
                tokens_estimated=estimated,
                latency_ms=int((time.perf_counter() - start) * 1000),
            )
            logger.info(
                "LLM call_json OK model=%s trong %.2fs (lần %d/%d, %d ký tự out)",
                used_model,
                time.perf_counter() - start,
                attempt + 1,
                max_retries + 1,
                len(content),
            )
            return data
        except Exception as exc:  # noqa: BLE001 - gom mọi lỗi để retry/fallback
            last_err = exc
            transient = _is_transient(exc)
            logger.warning(
                "LLM call_json LỖI model=%s lần %d/%d sau %.2fs (transient=%s): %s",
                used_model,
                attempt + 1,
                max_retries + 1,
                time.perf_counter() - start,
                transient,
                exc,
            )
            # Còn lượt + lỗi transient (429/503) -> chờ backoff (retry ngay vô ích vì vẫn lỗi).
            if attempt < max_retries and transient:
                retry_after = _retry_after_seconds(exc)
                if retry_after is not None:
                    delay = min(retry_after, _RETRY_AFTER_CAP_S)
                    reason = f"Retry-After={retry_after:.0f}s"
                else:
                    delay = min(_BACKOFF_BASE_S * (2**attempt) + random.uniform(0, 0.5), _BACKOFF_CAP_S)
                    reason = "backoff lũy thừa"
                logger.info(
                    "LLM lỗi transient model=%s -> chờ %.1fs (%s) rồi thử lại",
                    used_model,
                    delay,
                    reason,
                )
                time.sleep(delay)
            continue
    from src.services.usage import classify_error, record_event

    record_event(
        ok=False,
        used_mock=False,
        model=used_model,
        error_type=classify_error(last_err),
    )
    raise LLMError(f"Gọi LLM thất bại sau {max_retries + 1} lần (model={used_model}): {last_err}")
