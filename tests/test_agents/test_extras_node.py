"""Test gen_extras_node: chạy materials + quiz song song, gộp kết quả + warnings."""
from src.agents.nodes import lesson_nodes
from src.config import Settings


def test_extras_node_runs_both_and_merges(monkeypatch):
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_materials", lambda c, core, s: ({"slide_outline": ["A"]}, False)
    )
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_quiz", lambda c, core, s: ({"quiz": [{"id": 1}]}, False)
    )
    out = lesson_nodes.gen_extras_node({"context": {}, "core": {}, "sources": []})
    assert out["materials"] == {"slide_outline": ["A"]}
    assert out["quiz"] == {"quiz": [{"id": 1}]}
    assert "used_mock" not in out  # không mock -> không gắn cờ


def test_extras_node_collects_mock_warnings(monkeypatch):
    # 1 nhóm mock -> used_mock + đúng warning của nhóm đó.
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_materials", lambda c, core, s: ({}, False)
    )
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_quiz", lambda c, core, s: ({}, True)
    )
    out = lesson_nodes.gen_extras_node({"context": {}, "core": {}, "sources": []})
    assert out["used_mock"] is True
    assert any("quiz" in w for w in out["warnings"])
    assert not any("học liệu" in w for w in out["warnings"])


def test_extras_models_fall_back_to_generator_model():
    # materials/quiz_model trống -> dùng generator_model (giữ hành vi cũ).
    s = Settings(generator_model="gemini-2.5-pro", materials_model="", quiz_model="")
    assert s.resolved_materials_model == "gemini-2.5-pro"
    assert s.resolved_quiz_model == "gemini-2.5-pro"
    # Set riêng -> ghi đè (truyền materials_model="" để khỏi đọc .env của máy).
    s2 = Settings(generator_model="gemini-2.5-pro", materials_model="", quiz_model="gemini-2.5-flash")
    assert s2.resolved_quiz_model == "gemini-2.5-flash"
    assert s2.resolved_materials_model == "gemini-2.5-pro"
