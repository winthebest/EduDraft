"""Integration test backend pgvector — gated: cần Postgres CÓ pgvector.

Bật bằng env ``PGVECTOR_TEST_URL`` (vd container `pgvector/pgvector:pg16` ở cổng 5433):
    PGVECTOR_TEST_URL=postgresql://test:test@localhost:5433/test pytest tests/test_rag/test_vector_store_pg.py
Không có env -> skip (CI/SQLite offline không chạy). Embedding mock (1024 chiều) -> không
gọi Voyage; test cơ chế store: upsert/dedup/query(cosine)/lọc content_type/delete.
"""
import os

import pytest

from src.rag.schemas import RagChunk

PG_URL = os.getenv("PGVECTOR_TEST_URL")
pytestmark = pytest.mark.skipif(
    not PG_URL, reason="đặt PGVECTOR_TEST_URL trỏ Postgres có pgvector để chạy"
)

_DIM = 1024
_PID = 9091  # project_id riêng để không đụng dữ liệu khác


def _vec(key: str) -> list[float]:
    """Vector 1024 chiều one-hot theo key -> hai key khác nhau gần như trực giao (test rank)."""
    v = [0.0] * _DIM
    v[abs(hash(key)) % _DIM] = 1.0
    return v


def _chunk(cid: str, text: str, content_type: str, idx: int) -> RagChunk:
    return RagChunk(
        id=cid,
        project_id=_PID,
        doc_id=1,
        filename="a.md",
        heading=text,
        text=text,
        chunk_index=idx,
        metadata={"content_type": content_type},
    )


@pytest.fixture
def pg(monkeypatch):
    from sqlalchemy import create_engine

    from src.rag import vector_store_pg as module

    test_engine = create_engine(PG_URL)
    monkeypatch.setattr(module, "engine", test_engine)
    monkeypatch.setattr(module, "_schema_ready", False)
    # mock embed để khỏi gọi Voyage; embedding = one-hot theo text (khớp _vec)
    monkeypatch.setattr(module, "embed_documents", lambda texts: [_vec(t) for t in texts])
    monkeypatch.setattr(module, "embed_query", lambda q: _vec(q))
    module.delete_project_chunks(_PID)  # dọn trước
    yield module
    module.delete_project_chunks(_PID)  # dọn sau


def test_upsert_and_existing_ids(pg):
    pg.upsert_chunks([_chunk("c1", "axit", "core_knowledge", 0), _chunk("c2", "bai tap", "exercise", 1)])
    assert pg.existing_chunk_ids(_PID) == {"c1", "c2"}


def test_upsert_is_idempotent_dedup(pg):
    c1 = _chunk("c1", "axit", "core_knowledge", 0)
    pg.upsert_chunks([c1])
    pg.upsert_chunks([c1])  # cùng id -> ON CONFLICT update, không nhân đôi
    assert pg.existing_chunk_ids(_PID) == {"c1"}


def test_query_ranks_nearest_and_filters_content_type(pg):
    pg.upsert_chunks([_chunk("c1", "axit", "core_knowledge", 0), _chunk("c2", "bai tap", "exercise", 1)])
    # query gần "axit" -> c1 đứng đầu
    res = pg.query_chunks("axit", top_k=2, project_id=_PID)
    assert res[0].chunk_id == "c1"
    # lọc content_type=exercise -> chỉ c2
    only_ex = pg.query_chunks("bai tap", top_k=5, project_id=_PID, content_types=["exercise"])
    assert [r.chunk_id for r in only_ex] == ["c2"]
    assert only_ex[0].metadata.get("content_type") == "exercise"


def test_content_type_soft_fallback(pg):
    # nhãn không tồn tại -> lọc rỗng -> fallback bỏ lọc (vẫn giữ project) -> vẫn trả chunk
    pg.upsert_chunks([_chunk("c1", "axit", "core_knowledge", 0)])
    res = pg.query_chunks("axit", top_k=3, project_id=_PID, content_types=["khong_co_nhan_nay"])
    assert [r.chunk_id for r in res] == ["c1"]


def test_delete_chunks_and_project(pg):
    pg.upsert_chunks([_chunk("c1", "axit", "core_knowledge", 0), _chunk("c2", "bai tap", "exercise", 1)])
    pg.delete_chunks({"c1"})
    assert pg.existing_chunk_ids(_PID) == {"c2"}
    pg.delete_project_chunks(_PID)
    assert pg.existing_chunk_ids(_PID) == set()
