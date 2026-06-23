"""Test generate_extras (gộp Call 2+3) + fallback phân biệt no-key vs lỗi-có-key."""
import pytest

from src.services import generator


def test_generate_extras_no_key_returns_mock(monkeypatch):
    # Chưa có key -> mock demo: đủ 4 khóa, có nội dung, used_fallback=True
    monkeypatch.setattr(generator, "llm_available", lambda: False)
    data, used = generator.generate_extras({"title": "Axit"}, {})
    assert used is True
    assert isinstance(data["slide_outline"], list) and data["slide_outline"]
    assert data["quiz"] and data["answer_key"]  # mock có nội dung mẫu


def test_generate_extras_error_with_key_returns_empty(monkeypatch):
    # Có key nhưng LLM lỗi -> RỖNG cả cụm (KHÔNG nội dung giả), used_fallback=True
    monkeypatch.setattr(generator, "llm_available", lambda: True)

    def boom(*a, **k):
        raise generator.LLMError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(generator, "call_json", boom)
    data, used = generator.generate_extras({"title": "Axit"}, {})
    assert used is True
    assert data["slide_outline"] == [] and data["homework"] == ""
    assert data["quiz"] == [] and data["answer_key"] == []


def test_generate_extras_ok_returns_llm_data(monkeypatch):
    monkeypatch.setattr(generator, "llm_available", lambda: True)
    monkeypatch.setattr(
        generator,
        "call_json",
        lambda *a, **k: {
            "slide_outline": ["S1"],
            "homework": "H",
            "quiz": [{"id": 1}],
            "answer_key": [{"id": 1}],
        },
    )
    data, used = generator.generate_extras({"title": "Axit"}, {})
    assert used is False
    assert data["quiz"] == [{"id": 1}]


def test_generate_quiz_empty_on_error_with_key(monkeypatch):
    # Hàm quiz riêng (dùng cho regen) cũng RỖNG khi lỗi-có-key (không quiz giả)
    monkeypatch.setattr(generator, "llm_available", lambda: True)
    monkeypatch.setattr(generator, "call_json", lambda *a, **k: (_ for _ in ()).throw(generator.LLMError("429")))
    data, used = generator.generate_quiz({"title": "Axit"}, {})
    assert used is True and data == {"quiz": [], "answer_key": []}


def test_generate_quiz_mock_when_no_key(monkeypatch):
    monkeypatch.setattr(generator, "llm_available", lambda: False)
    data, used = generator.generate_quiz({"title": "Axit"}, {})
    assert used is True and data["quiz"]  # mock demo có nội dung


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__, "-q"])
