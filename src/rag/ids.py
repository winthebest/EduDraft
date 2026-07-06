"""Stable identifiers for vector-store chunks."""
from __future__ import annotations

import hashlib
from typing import Any

from src.config import get_settings
from src.rag.schemas import RagChunk


def stable_chunk_id(chunk: RagChunk | dict[str, Any]) -> str:
    """Return a deterministic id for a chunk.

    Chroma/pgvector upsert needs stable IDs so repeated generate runs update existing
    vectors instead of creating duplicates.

    Id MANG THEO model embedding: đổi provider/model (vd Voyage -> text-embedding-v4) thì id
    đổi -> chunk cũ thành "thừa" và bị ensure_ingested dọn, chunk mới embed lại bằng model mới.
    Nhờ vậy kho KHÔNG lẫn vector 2 model (khác không gian -> tìm kiếm sai).
    """
    model_tag = get_settings().resolved_embedding_model
    if isinstance(chunk, RagChunk):
        raw = "|".join(
            [
                model_tag,
                str(chunk.project_id or ""),
                str(chunk.doc_id or ""),
                chunk.filename,
                chunk.heading,
                str(chunk.chunk_index),
                chunk.text,
            ]
        )
    else:
        raw = "|".join(
            [
                model_tag,
                str(chunk.get("project_id") or ""),
                str(chunk.get("doc_id") or chunk.get("id") or ""),
                str(chunk.get("filename", "")),
                str(chunk.get("heading", "")),
                str(chunk.get("chunk_index", "")),
                str(chunk.get("text", "")),
            ]
        )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()

