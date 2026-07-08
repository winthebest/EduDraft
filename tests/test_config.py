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


def test_collection_name_carries_provider_model_and_dimension():
    # Mặc định provider = dashscope (text-embedding-v4).
    s = Settings(embedding_dimension=1024)
    assert s.resolved_collection_name == (
        f"{s.rag_collection_name}_dashscope_text-embedding-v4_1024"
    )
    # Provider voyage -> tên mang model voyage (đổi provider = kho tách, không lẫn vector).
    v = Settings(embedding_provider="voyage", embedding_dimension=1024)
    assert v.resolved_collection_name == f"{v.rag_collection_name}_voyage_voyage-4_1024"


def test_collection_isolates_per_dimension_and_provider():
    # Đổi số chiều -> tên collection KHÁC nhau (tránh lỗi dimension mismatch của Chroma).
    a = Settings(embedding_dimension=1024)
    b = Settings(embedding_dimension=512)
    assert a.resolved_collection_name != b.resolved_collection_name
    assert a.resolved_collection_name.endswith("1024")
    # Đổi provider -> cũng phải tách kho.
    assert Settings(embedding_provider="voyage").resolved_collection_name != (
        Settings(embedding_provider="dashscope").resolved_collection_name
    )


def test_embedding_configured_by_provider():
    # DashScope dùng chung OPENAI_API_KEY; Voyage cần VOYAGE_API_KEY riêng.
    assert Settings(embedding_provider="dashscope", openai_api_key="sk-x").embedding_configured
    assert not Settings(embedding_provider="dashscope", openai_api_key="").embedding_configured
    assert Settings(embedding_provider="voyage", voyage_api_key="vk").embedding_configured
    assert not Settings(embedding_provider="voyage", voyage_api_key="").embedding_configured
