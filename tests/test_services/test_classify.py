"""FR-18 — Test phân loại loại bài (heuristic fallback khi không có API key)."""
from src.services.classify import EXPERIMENT, THEORY, classify_lesson_type


def test_classify_detects_experiment_from_objectives():
    ctx = {
        "lesson_name": "Tính chất hóa học của axit",
        "objectives": ["Làm thí nghiệm axit tác dụng với kim loại"],
        "key_concepts": ["phản ứng", "dung dịch"],
    }
    result, used_mock = classify_lesson_type(ctx, None)
    assert result["lesson_type"] == EXPERIMENT
    assert used_mock is True  # test env không có key -> fallback heuristic
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["reason"]


def test_classify_detects_theory():
    ctx = {
        "lesson_name": "Sơ lược bảng tuần hoàn",
        "objectives": ["Nêu cấu tạo bảng tuần hoàn các nguyên tố"],
        "key_concepts": ["ô nguyên tố", "chu kì", "nhóm"],
    }
    result, _ = classify_lesson_type(ctx, None)
    assert result["lesson_type"] == THEORY


def test_classify_uses_source_text():
    ctx = {"lesson_name": "Bài học X", "objectives": [], "key_concepts": []}
    sources = [{"filename": "sgk.pdf", "content": "Tiến hành thí nghiệm điều chế khí oxi."}]
    result, _ = classify_lesson_type(ctx, sources)
    assert result["lesson_type"] == EXPERIMENT
