"""SentenceTransformer embedding adapter.

Imports are lazy so the current app can keep running until `sentence-transformers`
is installed and the RAG adapter is switched over.
"""
from __future__ import annotations

from functools import lru_cache

from src.config import get_settings


@lru_cache
def get_embedder():
    """Load the configured SentenceTransformer model once per process."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: install `sentence-transformers` to enable real RAG."
        ) from exc

    return SentenceTransformer(get_settings().embedding_model_name)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return normalized embeddings for documents or queries."""
    if not texts:
        return []
    embeddings = get_embedder().encode(texts, normalize_embeddings=True)
    return embeddings.tolist()

