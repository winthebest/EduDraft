"""Sinh ẢNH minh họa cho học liệu loại 'image' (DashScope Tongyi Wanxiang / qwen-image).

Đồng bộ: POST multimodal-generation -> URL ảnh OSS (hết hạn ~24h) -> tải về bytes -> trả
base64 data URI để nhúng THẲNG vào draft (Render free không có storage bền, URL lại hết hạn).

Phụ trợ, KHÔNG được làm gãy luồng sinh học liệu: thiếu key / chưa cấu hình endpoint / lỗi /
timeout -> trả None, caller bỏ qua (học liệu vẫn còn phần mô tả + câu hỏi bằng chữ).
"""
from __future__ import annotations

import base64
import logging

import httpx

from src.config import get_settings
from src.services.llm import llm_available

logger = logging.getLogger(__name__)


def image_gen_available() -> bool:
    """True khi có API key thật + đã cấu hình IMAGE_API_URL (cùng provider DashScope)."""
    return llm_available() and bool(get_settings().image_api_url.strip())


def generate_image(prompt: str) -> str | None:
    """Sinh 1 ảnh từ prompt, trả base64 data URI ('data:image/png;base64,...') hoặc None.

    None khi: chưa cấu hình/không có key, hoặc bất kỳ lỗi nào (network/HTTP/parse/timeout).
    """
    s = get_settings()
    if not image_gen_available():
        return None
    payload = {
        "model": s.image_model,
        "input": {"messages": [{"role": "user", "content": [{"text": prompt}]}]},
        "parameters": {"size": s.image_size, "n": 1},
    }
    headers = {
        "Authorization": f"Bearer {s.openai_api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=s.image_timeout_seconds) as client:
            resp = client.post(s.image_api_url.strip(), json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            url = data["output"]["choices"][0]["message"]["content"][0]["image"]
            img = client.get(url)
            img.raise_for_status()
            b64 = base64.b64encode(img.content).decode("ascii")
            logger.info("image_gen OK model=%s (%d bytes)", s.image_model, len(img.content))
            return f"data:image/png;base64,{b64}"
    except Exception as exc:  # noqa: BLE001 - phụ trợ, nuốt lỗi để caller fallback mô tả chữ
        logger.warning("image_gen lỗi model=%s: %s", s.image_model, exc)
        return None
