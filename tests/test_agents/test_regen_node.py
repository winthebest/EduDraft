"""Test regen_node: giới hạn regen CORE (Pro) để tránh dồn call Pro -> 429/503.

Materials/quiz (flash) vẫn regen bình thường; chỉ core bị cap theo max_core_regenerate.
"""
from types import SimpleNamespace

from src.agents.nodes import lesson_nodes
from src.config import Settings


def _settings(monkeypatch, max_core_regenerate=1):
    monkeypatch.setattr(
        lesson_nodes, "get_settings", lambda: SimpleNamespace(max_core_regenerate=max_core_regenerate)
    )


def test_regen_core_runs_when_under_cap(monkeypatch):
    calls = []
    monkeypatch.setattr(lesson_nodes, "fixable_groups", lambda cl: ["core"])
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_core", lambda *a: (calls.append("core") or {"x": 1}, False)
    )
    _settings(monkeypatch, max_core_regenerate=1)

    out = lesson_nodes.regen_node({"context": {}, "checklist": [], "core_regen_count": 0})

    assert calls == ["core"]            # core ĐƯỢC sinh lại
    assert out["core"] == {"x": 1}
    assert out["core_regen_count"] == 1  # đếm tăng
    assert out["regen_count"] == 1


def test_regen_core_skipped_at_cap(monkeypatch):
    calls = []
    monkeypatch.setattr(lesson_nodes, "fixable_groups", lambda cl: ["core"])
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_core", lambda *a: (calls.append("core") or {}, False)
    )
    _settings(monkeypatch, max_core_regenerate=1)

    out = lesson_nodes.regen_node(
        {"context": {}, "checklist": [], "core_regen_count": 1, "regen_count": 1}
    )

    assert calls == []                       # core KHÔNG gọi Pro nữa
    assert "core" not in out                  # không ghi đè core
    assert "core_regen_count" not in out      # đếm giữ nguyên
    assert out["regen_count"] == 2            # vòng regen vẫn tính (loop vẫn kết thúc ở max_regenerate)
    assert any("Bỏ qua regenerate core" in w for w in out["warnings"])


def test_regen_materials_still_runs_when_core_capped(monkeypatch):
    calls = []
    monkeypatch.setattr(lesson_nodes, "fixable_groups", lambda cl: ["core", "materials"])
    monkeypatch.setattr(
        lesson_nodes.generator, "generate_core", lambda *a: (calls.append("core") or {}, False)
    )
    monkeypatch.setattr(
        lesson_nodes.generator,
        "generate_materials",
        lambda *a: (calls.append("materials") or {"m": 1}, False),
    )
    _settings(monkeypatch, max_core_regenerate=1)

    out = lesson_nodes.regen_node({"context": {}, "checklist": [], "core_regen_count": 1})

    assert calls == ["materials"]   # core bị bỏ qua, materials (flash) vẫn chạy
    assert out["materials"] == {"m": 1}


def test_core_model_falls_back_to_generator_model():
    # core_model trống -> dùng generator_model (giữ hành vi cũ, không tự ý rời Pro).
    s = Settings(generator_model="gemini-2.5-pro", core_model="")
    assert s.resolved_core_model == "gemini-2.5-pro"
    # Set riêng -> đẩy core sang model nhẹ.
    s2 = Settings(generator_model="gemini-2.5-pro", core_model="gemini-2.5-flash")
    assert s2.resolved_core_model == "gemini-2.5-flash"
