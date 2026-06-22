"""Test logic chọn provider embedding + tên collection (thuần config, không gọi API)."""
from src.config import Settings


def _local_name(s: Settings) -> str:
    slug = s.embedding_model_name.split("/")[-1].lower().replace("-", "_").replace(".", "_")
    return f"{s.rag_collection_name}_{slug}"


def test_provider_defaults_to_local():
    s = Settings(embedding_provider="local")
    assert s.resolved_embedding_provider == "local"
    # Collection local gắn slug model -> cô lập khi đổi model (vd bge-m3).
    assert s.resolved_collection_name == _local_name(s)


def test_provider_voyage_when_key_present():
    s = Settings(embedding_provider="voyage", voyage_api_key="vk-test", embedding_dimension=1024)
    assert s.resolved_embedding_provider == "voyage"
    assert s.resolved_collection_name == f"{s.rag_collection_name}_voyage_1024"


def test_provider_falls_back_to_local_without_key():
    s = Settings(embedding_provider="voyage", voyage_api_key="")
    assert s.resolved_embedding_provider == "local"
    assert s.resolved_collection_name == _local_name(s)


def test_local_collection_isolates_per_model():
    # Đổi model local -> tên collection KHÁC nhau (tránh lỗi dimension khi switch bge-m3).
    a = Settings(embedding_provider="local", embedding_model_name="BAAI/bge-m3")
    b = Settings(
        embedding_provider="local",
        embedding_model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )
    assert a.resolved_collection_name != b.resolved_collection_name
    assert a.resolved_collection_name.endswith("bge_m3")
