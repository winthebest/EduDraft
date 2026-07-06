"""Retry+backoff cho Voyage embed: lỗi thoáng qua thì thử lại, lỗi vĩnh viễn thì raise ngay.

Bọc quanh ``client.embed`` trong ``_embed`` -> cả embed_documents (ingest) lẫn embed_queries
(retrieve) đều hưởng. Hết lượt thử vẫn lỗi -> raise cho ``retrieve_or_degrade`` nuốt (degrade).
"""
from types import SimpleNamespace

import pytest

try:
    from voyageai import error as ve
except (ImportError, NameError):
    # Một số env CI vỡ chuỗi import của voyageai (voyageai -> langchain_text_splitters ->
    # sentence_transformers -> transformers, transformers ném NameError khi torch < 2.4).
    # Không phải lỗi code — bỏ qua cả module này thay vì làm sập bước collect.
    pytest.skip(
        "voyageai import chain unavailable in this env (transformers/torch mismatch)",
        allow_module_level=True,
    )

from src.config import get_settings  # noqa: E402
from src.rag import embeddings  # noqa: E402


class _FakeClient:
    """Client giả: ném ``errors[i]`` ở lần gọi thứ i; None = trả kết quả embed hợp lệ."""

    def __init__(self, errors):
        self.errors = list(errors)
        self.calls = 0

    def embed(self, batch, *, model, input_type, output_dimension):
        exc = self.errors[self.calls] if self.calls < len(self.errors) else None
        self.calls += 1
        if exc is not None:
            raise exc
        return SimpleNamespace(embeddings=[[0.0] * output_dimension for _ in batch])


@pytest.fixture
def _fast_retry(monkeypatch):
    """Ép thông số retry cố định + bỏ sleep để test nhanh, không phụ thuộc .env."""
    s = get_settings()
    # Test này kiểm nhánh retry của VOYAGE -> ép provider=voyage (mặc định giờ là dashscope).
    monkeypatch.setattr(s, "embedding_provider", "voyage", raising=False)
    monkeypatch.setattr(s, "voyage_max_retries", 2, raising=False)
    monkeypatch.setattr(s, "voyage_retry_base_delay", 0.75, raising=False)
    monkeypatch.setattr(s, "voyage_retry_max_delay", 4.0, raising=False)
    monkeypatch.setattr(embeddings.time, "sleep", lambda _: None)


def _use_client(monkeypatch, client):
    monkeypatch.setattr(embeddings, "_get_voyage_client", lambda: client)


def test_transient_then_success_retries(monkeypatch, _fast_retry):
    # RateLimit 2 lần rồi được -> trả kết quả, đã gọi đúng 3 lần (2 retry + 1 thành công).
    client = _FakeClient([ve.RateLimitError("429"), ve.RateLimitError("429"), None])
    _use_client(monkeypatch, client)

    out = embeddings.embed_query("axit-bazơ")

    assert client.calls == 3
    assert len(out) == get_settings().embedding_dimension


def test_permanent_error_not_retried(monkeypatch, _fast_retry):
    # Key sai = lỗi vĩnh viễn -> raise NGAY, KHÔNG thử lại (chỉ gọi 1 lần).
    client = _FakeClient([ve.AuthenticationError("bad key")])
    _use_client(monkeypatch, client)

    with pytest.raises(ve.AuthenticationError):
        embeddings.embed_query("axit-bazơ")
    assert client.calls == 1


def test_transient_exhausted_raises(monkeypatch, _fast_retry):
    # Lỗi thoáng qua mãi -> hết max_retries thì raise (để tầng trên degrade).
    client = _FakeClient([ve.ServiceUnavailableError("503")] * 5)
    _use_client(monkeypatch, client)

    with pytest.raises(ve.ServiceUnavailableError):
        embeddings.embed_documents(["chunk 1", "chunk 2"])
    assert client.calls == get_settings().voyage_max_retries + 1  # 2 + 1 = 3
