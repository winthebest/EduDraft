"""Test generator graph (mock fallback path — không gọi network)."""
from src.agents.graph import run_generator


def _ctx(**over):
    base = {
        "title": "Phản ứng hóa học",
        "grade_level": 8,
        "duration_minutes": 45,
        "unit_topic": "Phản ứng hóa học",
        "lesson_type": "thuc_hanh",
        "student_level": "mixed",
        "objectives": ["Nêu khái niệm phản ứng hóa học"],
        "key_concepts": ["Chất tham gia", "Sản phẩm"],
    }
    base.update(over)
    return base


def test_run_generator_returns_full_draft():
    result = run_generator(_ctx(), documents=[])
    draft = result["draft"]
    for key in ("lesson_overview", "objectives", "procedure", "quiz", "answer_key"):
        assert key in draft
    assert len(result["checklist"]) == 13
    assert result["used_mock"] is True


def test_experiment_lesson_has_safety_notes():
    # Bài thực hành -> safety gate đảm bảo có safety_notes (mock luôn kèm)
    result = run_generator(_ctx(lesson_type="thuc_hanh"), documents=[])
    assert result["draft"]["safety_notes"]


def test_retrieval_branch_with_documents():
    docs = [
        {
            "id": 1,
            "filename": "sgk.md",
            "content": "# Phản ứng\nDấu hiệu nhận biết phản ứng hóa học gồm sủi bọt khí.",
        }
    ]
    result = run_generator(_ctx(), documents=docs)
    assert len(result["source_chunks"]) >= 1
