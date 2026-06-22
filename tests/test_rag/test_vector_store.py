"""Test bộ lọc metadata của vector store (hàm thuần, không cần ChromaDB)."""
from src.rag.vector_store import _build_where


def test_build_where_none_when_no_filters():
    assert _build_where() is None


def test_build_where_single_filter_not_wrapped():
    assert _build_where(scope_id="abc") == {"scope_id": "abc"}


def test_build_where_content_type_filter():
    where = _build_where(content_types=["exercise", "quiz_seed"])
    assert where == {"content_type": {"$in": ["exercise", "quiz_seed"]}}


def test_build_where_combines_with_and():
    where = _build_where(scope_id="s1", content_types=["definition"])
    assert "$and" in where
    assert {"scope_id": "s1"} in where["$and"]
    assert {"content_type": {"$in": ["definition"]}} in where["$and"]
