"""pgvector vector-store adapter (backend "pgvector" — Postgres/Supabase).

Khác Chroma đĩa: kho nằm trong Postgres nên **sống qua restart** (Render free FS ephemeral
làm Chroma đĩa reset mỗi lần ngủ -> phải re-embed). Cùng interface với vector_store_chroma
(upsert_chunks/existing_chunk_ids/delete_chunks/delete_project_chunks/query_chunks) để
dispatcher đổi backend qua VECTOR_BACKEND mà caller không đổi.

Không thêm dependency: dùng psycopg2 (đã có) + cast chuỗi ``[v1,v2,..]::vector`` thay vì
package pgvector. Embedding khóa Voyage 1024 chiều -> cột ``vector(<dim>)`` cố định.
"""
from __future__ import annotations

import json
import logging

from sqlalchemy import text

from src.config import get_settings
from src.rag.embeddings import embed_documents, embed_query
from src.rag.schemas import RagChunk, SearchResult
from src.storage.database import engine

logger = logging.getLogger(__name__)

_TABLE = "rag_chunks"
_schema_ready = False


def _vec_literal(vec: list[float]) -> str:
    """Định dạng vector thành literal pgvector ``[v1,v2,...]`` để cast ``::vector``."""
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def _ensure_schema() -> None:
    """Tạo extension + bảng + index (idempotent, chạy 1 lần/process).

    Số chiều vector khóa theo ``embedding_dimension`` (Voyage 1024). Đổi số chiều = phải
    tạo lại bảng (lock-in, đã chốt). Index HNSW cho cosine -> truy vấn nhanh khi corpus lớn.
    """
    global _schema_ready
    if _schema_ready:
        return
    dim = get_settings().embedding_dimension
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS {_TABLE} (
                    id           text PRIMARY KEY,
                    project_id   integer,
                    doc_id       integer,
                    content_type text,
                    filename     text,
                    heading      text,
                    chunk_index  integer,
                    text         text,
                    embedding    vector({dim}),
                    metadata     jsonb
                )
                """
            )
        )
        conn.execute(
            text(f"CREATE INDEX IF NOT EXISTS {_TABLE}_project_idx ON {_TABLE} (project_id)")
        )
        conn.execute(
            text(
                f"CREATE INDEX IF NOT EXISTS {_TABLE}_embedding_idx ON {_TABLE} "
                f"USING hnsw (embedding vector_cosine_ops)"
            )
        )
    _schema_ready = True


def upsert_chunks(chunks: list[RagChunk]) -> None:
    """Embed + upsert chunk vào bảng pgvector (ON CONFLICT id -> cập nhật, không nhân đôi)."""
    if not chunks:
        return
    _ensure_schema()
    embeddings = embed_documents([c.text for c in chunks])
    sql = text(
        f"""
        INSERT INTO {_TABLE}
            (id, project_id, doc_id, content_type, filename, heading, chunk_index, text,
             embedding, metadata)
        VALUES
            (:id, :project_id, :doc_id, :content_type, :filename, :heading, :chunk_index,
             :text, CAST(:embedding AS vector), CAST(:metadata AS jsonb))
        ON CONFLICT (id) DO UPDATE SET
            project_id=EXCLUDED.project_id, doc_id=EXCLUDED.doc_id,
            content_type=EXCLUDED.content_type, filename=EXCLUDED.filename,
            heading=EXCLUDED.heading, chunk_index=EXCLUDED.chunk_index,
            text=EXCLUDED.text, embedding=EXCLUDED.embedding, metadata=EXCLUDED.metadata
        """
    )
    with engine.begin() as conn:
        for c, emb in zip(chunks, embeddings):
            conn.execute(
                sql,
                {
                    "id": c.id,
                    "project_id": c.project_id,
                    "doc_id": c.doc_id,
                    "content_type": (c.metadata or {}).get("content_type"),
                    "filename": c.filename,
                    "heading": c.heading,
                    "chunk_index": c.chunk_index,
                    "text": c.text,
                    "embedding": _vec_literal(emb),
                    "metadata": json.dumps(c.metadata or {}, ensure_ascii=False),
                },
            )


def existing_chunk_ids(project_id: int) -> set[str]:
    """Tập chunk_id của project đang có trong kho (guard ensure-ingested). Lỗi -> rỗng + log."""
    _ensure_schema()
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT id FROM {_TABLE} WHERE project_id = :pid"), {"pid": project_id}
            )
            return {r[0] for r in rows}
    except Exception:
        logger.warning("existing_chunk_ids(project_id=%s) lỗi, coi như rỗng", project_id, exc_info=True)
        return set()


def delete_chunks(ids: set[str] | list[str]) -> None:
    """Xóa chunk theo id (dọn chunk thừa khi tài liệu sửa/xóa)."""
    ids = list(ids)
    if not ids:
        return
    _ensure_schema()
    with engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {_TABLE} WHERE id = ANY(:ids)"), {"ids": ids})


def delete_project_chunks(project_id: int) -> None:
    """Xóa toàn bộ chunk của 1 project (dọn khi xóa project)."""
    _ensure_schema()
    with engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {_TABLE} WHERE project_id = :pid"), {"pid": project_id})


def query_chunks(
    query: str,
    *,
    top_k: int,
    project_id: int | None = None,
    content_types: list[str] | None = None,
    query_embedding: list[float] | None = None,
) -> list[SearchResult]:
    """Semantic search: cosine distance (``<=>``) ORDER BY + LIMIT, lọc project + content_type.

    content_type lọc kiểu MỀM giống Chroma: lọc xong rỗng -> query lại bỏ content_type (vẫn
    giữ project_id). ``query_embedding`` truyền sẵn -> không embed lại (gộp 4 bucket 1 call).
    """
    if query_embedding is None:
        if not query.strip():
            return []
        query_embedding = embed_query(query)
    _ensure_schema()

    where = ["TRUE"]
    params: dict = {"q": _vec_literal(query_embedding), "k": int(top_k)}
    if project_id is not None:
        where.append("project_id = :pid")
        params["pid"] = project_id
    if content_types:
        where.append("content_type = ANY(:cts)")
        params["cts"] = list(content_types)

    sql = text(
        f"""
        SELECT id, text, project_id, doc_id, filename, heading, metadata,
               embedding <=> CAST(:q AS vector) AS distance
        FROM {_TABLE}
        WHERE {" AND ".join(where)}
        ORDER BY distance ASC
        LIMIT :k
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()

    out = [
        SearchResult(
            chunk_id=r["id"],
            text=r["text"] or "",
            score=round(1 / (1 + float(r["distance"])), 4),
            project_id=r["project_id"],
            doc_id=r["doc_id"],
            filename=r["filename"] or "",
            heading=r["heading"] or "",
            metadata=r["metadata"] or {},
        )
        for r in rows
    ]
    # Fallback mềm: lọc content_type ra rỗng -> query lại bỏ lọc (vẫn giữ project_id).
    if not out and content_types:
        return query_chunks(
            query, top_k=top_k, project_id=project_id, query_embedding=query_embedding
        )
    return out
