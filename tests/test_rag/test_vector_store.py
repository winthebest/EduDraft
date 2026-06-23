"""Test bộ lọc metadata của vector store Chroma (hàm thuần, không cần ChromaDB)."""
from src.rag.vector_store_chroma import _build_where


def test_build_where_none_when_no_filters():
    assert _build_where() is None


def test_build_where_single_filter_not_wrapped():
    assert _build_where(project_id=7) == {"project_id": 7}


def test_build_where_content_type_filter():
    where = _build_where(content_types=["exercise", "quiz_seed"])
    assert where == {"content_type": {"$in": ["exercise", "quiz_seed"]}}


def test_build_where_combines_with_and():
    where = _build_where(project_id=7, content_types=["definition"])
    assert "$and" in where
    assert {"project_id": 7} in where["$and"]
    assert {"content_type": {"$in": ["definition"]}} in where["$and"]


def test_build_where_project_id_zero_is_kept():
    # project_id=0 hợp lệ -> phải lọc (dùng "is not None", không phải truthiness).
    assert _build_where(project_id=0) == {"project_id": 0}
