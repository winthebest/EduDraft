"""Typed data contracts for the RAG pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RagDocument:
    """Raw document attached to a lesson project."""

    id: int | None
    filename: str
    content: str
    project_id: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RagChunk:
    """Small searchable text unit derived from a RagDocument."""

    id: str
    text: str
    doc_id: int | None = None
    project_id: int | None = None
    filename: str = ""
    heading: str = ""
    chunk_index: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SearchResult:
    """Semantic retrieval result returned to the generator as source context."""

    text: str
    score: float
    doc_id: int | None = None
    project_id: int | None = None
    filename: str = ""
    heading: str = ""
    chunk_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_source_chunk(self) -> dict[str, Any]:
        """Match the existing SourceChunk shape used by the API/frontend.

        Giữ thêm ``content_type`` (nhãn bucket 5512) để generator gắn nhãn nguồn; SourceChunk
        pydantic bỏ qua field thừa nên không ảnh hưởng API response.
        """
        return {
            "doc_id": self.doc_id,
            "filename": self.filename,
            "heading": self.heading,
            "text": self.text,
            "score": self.score,
            "content_type": (self.metadata or {}).get("content_type", ""),
        }
