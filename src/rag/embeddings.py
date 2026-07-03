"""Embedding adapter — Voyage AI (API).

Dự án chạy all-in Voyage (đường embedding local đã bỏ để image prod không kéo
torch/CUDA ~2GB -> nhẹ, tránh OOM 512MB Render free). Cần VOYAGE_API_KEY.

Voyage có ``input_type`` riêng cho document (lúc lưu) và query (lúc tìm) -> tách
``embed_documents`` / ``embed_query``.
"""
from __future__ import annotations

import logging
import random
import time
from functools import lru_cache

from src.config import get_settings

logger = logging.getLogger(__name__)

# Voyage giới hạn ≤1000 text/request -> chia lô để không vượt.
_VOYAGE_MAX_BATCH = 1000


@lru_cache
def _transient_errors() -> tuple[type[Exception], ...]:
    """Nhóm lỗi Voyage THOÁNG QUA (đáng retry): rate-limit, quá tải, 5xx, mạng/timeout.

    Import trong hàm (lru_cache 1 lần) để module vẫn nạp được khi thiếu ``voyageai`` (mock).
    Lỗi vĩnh viễn (AuthenticationError key sai, InvalidRequest...) KHÔNG nằm đây -> raise ngay.
    """
    from voyageai import error as ve

    return (
        ve.RateLimitError,
        ve.ServiceUnavailableError,
        ve.ServerError,
        ve.APIConnectionError,
    )


@lru_cache
def _get_voyage_client():
    """Khởi tạo Voyage client một lần mỗi process (đọc VOYAGE_API_KEY)."""
    try:
        import voyageai
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: install `voyageai` to enable Voyage embeddings."
        ) from exc

    return voyageai.Client(api_key=get_settings().voyage_api_key or None)


def _embed_call(client, batch: list[str], *, model: str, input_type: str, dimension: int):
    """Gọi ``client.embed`` với retry+backoff cho lỗi THOÁNG QUA (429/timeout/5xx).

    Lỗi vĩnh viễn (key sai / request hỏng) raise NGAY (không retry vô ích). Hết lượt thử
    vẫn transient -> raise cho tầng trên (``retrieve_or_degrade``) nuốt = sinh không kèm
    nguồn. Chạy trong threadpool nên ``time.sleep`` không chặn event loop.
    """
    settings = get_settings()
    transient = _transient_errors()
    for attempt in range(settings.voyage_max_retries + 1):
        try:
            return client.embed(
                batch, model=model, input_type=input_type, output_dimension=dimension
            )
        except transient as exc:  # noqa: PERF203 - retry loop, không phải hot path
            if attempt == settings.voyage_max_retries:
                raise
            delay = min(
                settings.voyage_retry_base_delay * (2 ** attempt),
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


def _embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    client = _get_voyage_client()
    out: list[list[float]] = []
    for start in range(0, len(texts), _VOYAGE_MAX_BATCH):
        batch = texts[start : start + _VOYAGE_MAX_BATCH]
        result = _embed_call(
            client,
            batch,
            model=settings.voyage_model,
            input_type=input_type,
            dimension=settings.embedding_dimension,
        )
        out.extend(result.embeddings)
    return out


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed các chunk để LƯU vào vector store (input_type='document')."""
    return _embed(texts, input_type="document")


def embed_query(query: str) -> list[float]:
    """Embed 1 câu truy vấn để TÌM (input_type='query')."""
    vectors = _embed([query], input_type="query")
    return vectors[0] if vectors else []


def embed_queries(queries: list[str]) -> list[list[float]]:
    """Embed NHIỀU câu query trong 1 request (input_type='query').

    Gộp các câu (vd 4 bucket retrieve) vào 1 call Voyage thay vì N call -> tính 1 suất
    trần RPM (Voyage đếm theo REQUEST, không theo số câu) + 1 round-trip mạng. Kết quả y
    hệt embed từng câu (embedding mỗi câu độc lập). Trả list vector CÙNG THỨ TỰ đầu vào.
    """
    return _embed(queries, input_type="query")
