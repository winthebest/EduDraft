"""Test gen_extras_node: 1 call gộp (generate_extras) -> tách materials+quiz, warning phân biệt."""
from src.agents.nodes import lesson_nodes
from src.config import Settings


def test_extras_node_splits_combined_into_materials_and_quiz(monkeypatch):
    # generate_extras trả 1 dict gộp 4 khóa -> node tách lại thành materials + quiz
    monkeypatch.setattr(
        lesson_nodes.generator,
        "generate_extras",
        lambda c, core, s: (
            {
                "slide_outline": ["A"],
                "homework": "BTVN",
                "quiz": [{"id": 1}],
                "answer_key": [{"id": 1}],
            },
            False,
        ),
    )
    out = lesson_nodes.gen_extras_node({"context": {}, "core": {}, "sources": []})
    assert out["materials"] == {"slide_outline": ["A"], "homework": "BTVN"}
    assert out["quiz"] == {"quiz": [{"id": 1}], "answer_key": [{"id": 1}]}
    assert "used_mock" not in out  # không fallback -> không gắn cờ


def test_extras_node_fallback_no_key_warns_mock(monkeypatch):
    # used_fallback + CHƯA có key -> cảnh báo "nội dung mẫu" (demo)
    monkeypatch.setattr(lesson_nodes.generator, "generate_extras", lambda c, core, s: ({}, True))
    monkeypatch.setattr(lesson_nodes, "llm_available", lambda: False)
    out = lesson_nodes.gen_extras_node({"context": {}, "core": {}, "sources": []})
    assert out["used_mock"] is True
    assert any("nội dung mẫu" in w for w in out["warnings"])


def test_extras_node_fallback_with_key_warns_retry_and_empty(monkeypatch):
    # used_fallback + CÓ key -> lỗi tạm thời: cảnh báo "Sinh lại" + output RỖNG (không giả)
    monkeypatch.setattr(lesson_nodes.generator, "generate_extras", lambda c, core, s: ({}, True))
    monkeypatch.setattr(lesson_nodes, "llm_available", lambda: True)
    out = lesson_nodes.gen_extras_node({"context": {}, "core": {}, "sources": []})
    assert out["used_mock"] is True
    assert any("Sinh lại" in w for w in out["warnings"])
    assert out["materials"]["slide_outline"] == [] and out["quiz"]["quiz"] == []


def test_extras_models_fall_back_to_generator_model():
    # materials/quiz_model trống -> dùng generator_model (giữ hành vi cũ).
    s = Settings(generator_model="gemini-2.5-pro", materials_model="", quiz_model="")
    assert s.resolved_materials_model == "gemini-2.5-pro"
    assert s.resolved_quiz_model == "gemini-2.5-pro"
    # Set riêng -> ghi đè (truyền materials_model="" để khỏi đọc .env của máy).
    s2 = Settings(generator_model="gemini-2.5-pro", materials_model="", quiz_model="gemini-2.5-flash")
    assert s2.resolved_quiz_model == "gemini-2.5-flash"
    assert s2.resolved_materials_model == "gemini-2.5-pro"
