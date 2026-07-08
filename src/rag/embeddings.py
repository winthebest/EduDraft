"""Embedding adapter — DashScope (Alibaba text-embedding-v4) mặc định, Voyage tùy chọn.

Provider chọn qua ``EMBEDDING_PROVIDER``:

- ``dashscope`` (mặc định): gọi text-embedding-v4 qua endpoint OpenAI-compatible — DÙNG CHUNG
  ``OPENAI_API_KEY`` / ``OPENAI_BASE_URL`` với LLM Qwen (không cần key riêng), free 1M token
  90 ngày (Singapore). 100+ ngôn ngữ (có tiếng Việt), dim linh hoạt (mặc định 1024), batch ≤10.
- ``voyage``: Voyage AI API (cần ``VOYAGE_API_KEY``). Có ``input_type`` document/query.

Đường embedding local (SentenceTransformers) đã bỏ để image prod không kéo torch (~2GB).
"""

from __future__ import annotations

import logging
import random
import time
from functools import lru_cache
from typing import Any

from src.config import get_settings

logger = logging.getLogger(__name__)

# Voyage ≤1000 text/request; DashScope text-embedding-v4 ≤10 text/request.
_VOYAGE_MAX_BATCH = 1000
_DASHSCOPE_MAX_BATCH = 10


# --------------------------------------------------------------------------- #
# DashScope (Alibaba text-embedding-v4) — OpenAI-compatible
# --------------------------------------------------------------------------- #
@lru_cache
def _get_openai_client() -> Any:
    """OpenAI client trỏ DashScope (dùng chung key/base_url với LLM). 1 lần/process."""
    try:
        from openai import OpenAI
    except ImportError as exc:  # openai là dep của langchain_openai -> gần như luôn có
        raise RuntimeError("Missing dependency: `openai` cần cho embedding DashScope.") from exc

    s = get_settings()
    kwargs: dict = {"api_key": s.openai_api_key or None}
    if s.openai_base_url.strip():
        kwargs["base_url"] = s.openai_base_url.strip()
    return OpenAI(**kwargs)


@lru_cache
def _openai_transient_errors() -> tuple[type[Exception], ...]:
    """Lỗi OpenAI/DashScope THOÁNG QUA đáng retry (rate-limit/quá tải/mạng). Import trong hàm
    để module vẫn nạp khi thiếu ``openai`` (test mock)."""
    from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

    return (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)


def _dashscope_embed(texts: list[str]) -> list[list[float]]:
    """Embed danh sách text qua text-embedding-v4 (chia lô ≤10, retry lỗi thoáng qua).

    Không tách input_type document/query (endpoint OpenAI-compat không nhận) — cả hai chung
    một không gian vector, sai khác chất lượng không đáng kể cho ngữ liệu SGK.
    """
    if not texts:
        return []
    s = get_settings()
    client = _get_openai_client()
    transient = _openai_transient_errors()
    out: list[list[float]] = []
    for start in range(0, len(texts), _DASHSCOPE_MAX_BATCH):
        batch = texts[start : start + _DASHSCOPE_MAX_BATCH]
        for attempt in range(s.voyage_max_retries + 1):  # tái dùng cấu hình retry chung
            try:
                resp = client.embeddings.create(
                    model=s.resolved_embedding_model,
                    input=batch,
                    dimensions=s.embedding_dimension,
                )
                # DashScope trả data theo đúng thứ tự input (có field index) -> sort cho chắc.
                items = sorted(resp.data, key=lambda d: d.index)
                out.extend([list(d.embedding) for d in items])
                break
            except transient as exc:  # noqa: PERF203 - retry loop, không phải hot path
                if attempt == s.voyage_max_retries:
                    raise
                delay = min(s.voyage_retry_base_delay * (2**attempt), s.voyage_retry_max_delay)
                delay += random.uniform(0, delay * 0.25)
                logger.warning(
                    "DashScope embed %s, thử lại sau %.2fs (lần %d/%d)",
                    type(exc).__name__,
                    delay,
                    attempt + 1,
                    s.voyage_max_retries,
                )
                time.sleep(delay)
    return out


# --------------------------------------------------------------------------- #
# Voyage AI
# --------------------------------------------------------------------------- #
@lru_cache
def _transient_errors() -> tuple[type[Exception], ...]:
    """Nhóm lỗi Voyage THOÁNG QUA (đáng retry): rate-limit, quá tải, 5xx, mạng/timeout."""
    from voyageai import error as ve

    return (
        ve.RateLimitError,
        ve.ServiceUnavailableError,
        ve.ServerError,
        ve.APIConnectionError,
    )


@lru_cache
def _get_voyage_client() -> Any:
    """Khởi tạo Voyage client một lần mỗi process (đọc VOYAGE_API_KEY)."""
    try:
        import voyageai
    except ImportError as exc:
        raise RuntimeError("Missing dependency: install `voyageai` to enable Voyage embeddings.") from exc

    return voyageai.Client(api_key=get_settings().voyage_api_key or None)


def _voyage_embed_call(client: Any, batch: list[str], *, model: str, input_type: str, dimension: int) -> Any:
    """Gọi ``client.embed`` với retry+backoff cho lỗi THOÁNG QUA (429/timeout/5xx)."""
    settings = get_settings()
    transient = _transient_errors()
    for attempt in range(settings.voyage_max_retries + 1):
        try:
            return client.embed(batch, model=model, input_type=input_type, output_dimension=dimension)
        except transient as exc:  # noqa: PERF203 - retry loop, không phải hot path
            if attempt == settings.voyage_max_retries:
                raise
            delay = min(
                settings.voyage_retry_base_delay * (2**attempt),
                settings.voyage_retry_max_delay,
            )
            delay += random.uniform(0, delay * 0.25)  # jitter chống nhiều call đồng pha
            logger.warning(
                "Voyage %s, thử lại sau %.2fs (lần %d/%d)",
                type(exc).__name__,
                delay,
                attempt + 1,
                settings.voyage_max_retries,
            )
            time.sleep(delay)


def _voyage_embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    client = _get_voyage_client()
    out: list[list[float]] = []
    for start in range(0, len(texts), _VOYAGE_MAX_BATCH):
        batch = texts[start : start + _VOYAGE_MAX_BATCH]
        result = _voyage_embed_call(
            client,
            batch,
            model=settings.voyage_model,
            input_type=input_type,
            dimension=settings.embedding_dimension,
        )
        out.extend(result.embeddings)
    return out


# --------------------------------------------------------------------------- #
# Public API — dispatch theo provider
# --------------------------------------------------------------------------- #
def _embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    if get_settings().embedding_provider == "voyage":
        return _voyage_embed(texts, input_type=input_type)
    return _dashscope_embed(texts)


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed các chunk để LƯU vào vector store."""
    return _embed(texts, input_type="document")


def embed_query(query: str) -> list[float]:
    """Embed 1 câu truy vấn để TÌM."""
    vectors = _embed([query], input_type="query")
    return vectors[0] if vectors else []


def embed_queries(queries: list[str]) -> list[list[float]]:
    """Embed NHIỀU câu query trong 1 lần (gộp call). Trả list vector CÙNG THỨ TỰ đầu vào."""
    return _embed(queries, input_type="query")
