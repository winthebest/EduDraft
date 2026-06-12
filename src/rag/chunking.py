"""Document chunking utilities for RAG.

The first implementation mirrors the current RAG-lite behavior: split Markdown
sources by headings and paragraphs. The max/overlap arguments are reserved for
the next pass when long sections need sliding-window chunks.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from src.rag.ids import stable_chunk_id
from src.rag.schemas import RagChunk, RagDocument


def document_from_dict(data: dict[str, Any]) -> RagDocument:
    """Convert the existing repository document dict into a typed document."""
    return RagDocument(
        id=data.get("id"),
        project_id=data.get("project_id"),
        filename=data.get("filename", ""),
        content=data.get("content", "") or "",
        metadata=data.get("metadata") or data.get("metadata_json") or {},
    )


def chunk_documents(
    documents: Iterable[RagDocument | dict[str, Any]],
    *,
    max_chars: int = 800,
    overlap: int = 120,
) -> list[RagChunk]:
    """Split documents into chunks by Markdown heading and blank-line paragraph."""
    del max_chars, overlap  # Reserved for sliding-window chunking.

    chunks: list[RagChunk] = []
    for doc_like in documents:
        doc = document_from_dict(doc_like) if isinstance(doc_like, dict) else doc_like
        heading = ""
        buf: list[str] = []

        def flush() -> None:
            text = "\n".join(buf).strip()
            if not text:
                return
            chunk = RagChunk(
                id="",
                project_id=doc.project_id,
                doc_id=doc.id,
                filename=doc.filename,
                heading=heading,
                text=text,
                chunk_index=len(chunks),
                metadata=doc.metadata,
            )
            chunks.append(
                RagChunk(
                    id=stable_chunk_id(chunk),
                    project_id=chunk.project_id,
                    doc_id=chunk.doc_id,
                    filename=chunk.filename,
                    heading=chunk.heading,
                    text=chunk.text,
                    chunk_index=chunk.chunk_index,
                    metadata=chunk.metadata,
                )
            )

        for line in doc.content.splitlines():
            if line.lstrip().startswith("#"):
                flush()
                buf = []
                heading = line.lstrip("#").strip()
            elif line.strip() == "" and buf:
                flush()
                buf = []
            else:
                buf.append(line)
        flush()
    return chunks

