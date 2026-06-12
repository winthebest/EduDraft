"""Tests for repository-level database edge cases."""
from __future__ import annotations

from src.storage import repositories
from src.storage.database import SessionLocal, init_db


def test_upsert_draft_recovers_from_concurrent_insert(monkeypatch):
    init_db()
    with SessionLocal() as db:
        project = repositories.create_project(
            db,
            1,
            {
                "title": "Race draft",
                "subject": "chemistry",
                "grade_level": 8,
                "duration_minutes": 45,
                "unit_topic": "Phản ứng hóa học",
            },
        )
        existing = repositories.upsert_draft(db, project.id, {"old": True}, [], [])

        original_get_draft = repositories.get_draft
        calls = {"count": 0}

        def stale_first_read(session, project_id):
            calls["count"] += 1
            if calls["count"] == 1:
                return None
            return original_get_draft(session, project_id)

        monkeypatch.setattr(repositories, "get_draft", stale_first_read)

        draft = repositories.upsert_draft(
            db,
            project.id,
            {"new": True},
            [{"key": "ok"}],
            [{"text": "source"}],
        )

        assert draft.id == existing.id
        assert draft.content_json == {"new": True}
        assert draft.checklist_json == [{"key": "ok"}]
        assert draft.source_chunks_json == [{"text": "source"}]
