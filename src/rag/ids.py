"""Stable identifiers for vector-store chunks."""
from __future__ import annotations

import hashlib
from typing import Any

from src.rag.schemas import RagChunk


def stable_chunk_id(chunk: RagChunk | dict[str, Any]) -> str:
    """Return a deterministic id for a chunk.

    Chroma upsert needs stable IDs so repeated generate runs update existing
    vectors instead of creating duplicates.
    """
    if isinstance(chunk, RagChunk):
        raw = "|".join(
            [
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
                str(chunk.get("project_id") or ""),
                str(chunk.get("doc_id") or chunk.get("id") or ""),
                str(chunk.get("filename", "")),
                str(chunk.get("heading", "")),
                str(chunk.get("chunk_index", "")),
                str(chunk.get("text", "")),
            ]
        )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()

