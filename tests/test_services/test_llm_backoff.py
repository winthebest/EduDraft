"""Test backoff retry khi rate-limit (429) + nhận diện rate-limit trong call_json."""
import pytest

import src.services.llm as llm


def test_is_transient_detects_variants():
    assert llm._is_transient(Exception("Error code: 429 RESOURCE_EXHAUSTED"))
    assert llm._is_transient(Exception("quota exceeded"))
    # 503 quá tải (Gemini "high demand") cũng là transient -> backoff
    assert llm._is_transient(Exception("Error code: 503 UNAVAILABLE: high demand"))
    assert not llm._is_transient(Exception("invalid json output"))


class _FakeResp:
    def __init__(self, content):
        self.content = content


def test_call_json_backoff_then_succeeds(monkeypatch):
    # 429 lần đầu -> BACKOFF (sleep) rồi thử lại -> lần 2 OK -> trả data
    monkeypatch.setattr(llm, "llm_available", lambda: True)
    sleeps: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))

    calls = {"n": 0}

    class FakeLLM:
        def invoke(self, messages):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("Error code: 503 UNAVAILABLE high demand")
            return _FakeResp('{"ok": true}')

    monkeypatch.setattr(llm, "get_llm", lambda **k: FakeLLM())

    out = llm.call_json("sys", "user", max_retries=2)
    assert out == {"ok": True}
    assert calls["n"] == 2  # đã thử lại 1 lần
    assert sleeps and sleeps[0] >= 2.0  # có backoff (>= base) TRƯỚC khi retry


def test_retry_after_from_message_gemini_retry_delay():
    # Gemini 429 kèm '"retryDelay": "12s"' trong body -> lấy đúng 12s
    exc = Exception('429 RESOURCE_EXHAUSTED ... "retryDelay": "12s" ...')
    assert llm._retry_after_seconds(exc) == 12.0


def test_retry_after_from_message_variants():
    assert llm._retry_after_seconds(Exception("Please retry after 30 seconds")) == 30.0
    assert llm._retry_after_seconds(Exception("rate limited, try again in 8.5")) == 8.5
    assert llm._retry_after_seconds(Exception("invalid json output")) is None


def test_retry_after_from_response_header():
    class _Resp:
        headers = {"retry-after": "15"}

    class _FakeError(Exception):
        response = _Resp()

    assert llm._retry_after_seconds(_FakeError("429")) == 15.0


def test_call_json_honors_retry_after(monkeypatch):
    # 429 kèm retryDelay=7s -> backoff CHỜ ĐÚNG 7s (không dùng công thức 2s)
    monkeypatch.setattr(llm, "llm_available", lambda: True)
    sleeps: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))

    calls = {"n": 0}

    class FakeLLM:
        def invoke(self, messages):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError('429 RESOURCE_EXHAUSTED "retryDelay": "7s"')
            return _FakeResp('{"ok": true}')

    monkeypatch.setattr(llm, "get_llm", lambda **k: FakeLLM())

    out = llm.call_json("sys", "user", max_retries=2)
    assert out == {"ok": True}
    assert sleeps == [7.0]  # chờ đúng Retry-After, không phải 2s base


def test_call_json_no_backoff_for_non_rate_limit(monkeypatch):
    # Lỗi parse JSON (không phải rate-limit) -> retry NGAY, KHÔNG sleep, rồi raise
    monkeypatch.setattr(llm, "llm_available", lambda: True)
    sleeps: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))

    class FakeLLM:
        def invoke(self, messages):
            return _FakeResp("đây không phải JSON")

    monkeypatch.setattr(llm, "get_llm", lambda **k: FakeLLM())

    with pytest.raises(llm.LLMError):
        llm.call_json("s", "u", max_retries=1)
    assert sleeps == []  # parse error -> không backoff
