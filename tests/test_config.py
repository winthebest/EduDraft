"""Test logic embedding Voyage + tên collection (thuần config, không gọi API)."""
from src.config import Settings


def test_voyage_configured_true_when_key_present():
    s = Settings(voyage_api_key="vk-test")
    assert s.voyage_configured is True


def test_voyage_configured_false_without_key():
    s = Settings(voyage_api_key="")
    assert s.voyage_configured is False
    # Khoảng trắng cũng coi như chưa cấu hình.
    assert Settings(voyage_api_key="   ").voyage_configured is False


def test_collection_name_carries_voyage_and_dimension():
    s = Settings(embedding_dimension=1024)
    assert s.resolved_collection_name == f"{s.rag_collection_name}_voyage_1024"


def test_collection_isolates_per_dimension():
    # Đổi số chiều -> tên collection KHÁC nhau (tránh lỗi dimension mismatch của Chroma).
    a = Settings(embedding_dimension=1024)
    b = Settings(embedding_dimension=512)
    assert a.resolved_collection_name != b.resolved_collection_name
    assert a.resolved_collection_name.endswith("voyage_1024")
