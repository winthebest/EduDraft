"""Embedding adapter — Voyage AI (API) hoặc SentenceTransformers (local).

Provider chọn theo cấu hình: có VOYAGE_API_KEY + provider=voyage -> Voyage; ngược lại
fallback local (offline, miễn phí) để dev/test không cần mạng/key. Imports đều lazy để
app chạy được khi chưa cài thư viện tương ứng.

Voyage có ``input_type`` riêng cho document (lúc lưu) và query (lúc tìm) -> tách
``embed_documents`` / ``embed_query``.
"""
from __future__ import annotations

from functools import lru_cache

from src.config import get_settings

# Voyage giới hạn ≤1000 text/request -> chia lô để không vượt.
_VOYAGE_MAX_BATCH = 1000


@lru_cache
def _get_local_embedder():
    """Load SentenceTransformer model một lần mỗi process (đường local)."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: install `sentence-transformers` to enable local RAG."
        ) from exc

    return SentenceTransformer(get_settings().embedding_model_name)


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


def _embed_local(texts: list[str]) -> list[list[float]]:
    embeddings = _get_local_embedder().encode(texts, normalize_embeddings=True)
    return embeddings.tolist()


def _embed_voyage(texts: list[str], input_type: str) -> list[list[float]]:
    settings = get_settings()
    client = _get_voyage_client()
    out: list[list[float]] = []
    for start in range(0, len(texts), _VOYAGE_MAX_BATCH):
        batch = texts[start : start + _VOYAGE_MAX_BATCH]
        result = client.embed(
            batch,
            model=settings.voyage_model,
            input_type=input_type,
            output_dimension=settings.embedding_dimension,
        )
        out.extend(result.embeddings)
    return out


def _embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    if not texts:
        return []
    if get_settings().resolved_embedding_provider == "voyage":
        return _embed_voyage(texts, input_type)
    return _embed_local(texts)


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed các chunk để LƯU vào vector store (input_type='document')."""
    return _embed(texts, input_type="document")


def embed_query(query: str) -> list[float]:
    """Embed 1 câu truy vấn để TÌM (input_type='query')."""
    vectors = _embed([query], input_type="query")
    return vectors[0] if vectors else []
