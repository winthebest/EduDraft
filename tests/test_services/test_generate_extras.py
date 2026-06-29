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


def test_sanitize_config_drops_non_positive_counts():
    # so_cau âm/0 vô nghĩa -> loại bỏ (để LLM tự quyết), không nhồi số sai vào prompt
    assert generator._sanitize_config({"so_cau": -1}) == {}
    assert generator._sanitize_config({"so_cau": 0}) == {}


def test_sanitize_config_caps_and_rounds_counts():
    # vượt trần -> kẹp về max; thập phân -> làm tròn; giữ bool/text nguyên vẹn
    assert generator._sanitize_config({"so_cau": 999}) == {"so_cau": 10}
    assert generator._sanitize_config({"so_nhiem_vu": 3.6}) == {"so_nhiem_vu": 4}
    assert generator._sanitize_config(
        {"so_cau": 5, "co_giai_thich": True, "hinh_thuc": "Nhóm 4"}
    ) == {"so_cau": 5, "co_giai_thich": True, "hinh_thuc": "Nhóm 4"}


def test_sanitize_config_empty():
    assert generator._sanitize_config(None) == {}
    assert generator._sanitize_config({}) == {}


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__, "-q"])
