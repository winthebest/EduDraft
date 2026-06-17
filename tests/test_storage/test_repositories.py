"""Tests for repository-level database edge cases."""
from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from src.storage import repositories
from src.storage.database import SessionLocal, _migrate_lesson_project_schema, init_db


def test_migration_adds_fr01_columns_to_legacy_lesson_projects(tmp_path):
    db_path = tmp_path / "legacy.db"
    legacy_engine = create_engine(f"sqlite:///{db_path}")

    with legacy_engine.begin() as db:
        db.execute(text("CREATE TABLE lesson_projects (id INTEGER PRIMARY KEY)"))
        db.execute(text("INSERT INTO lesson_projects (id) VALUES (1)"))

    _migrate_lesson_project_schema(legacy_engine)

    columns = {col["name"] for col in inspect(legacy_engine).get_columns("lesson_projects")}
    assert {"textbook_series", "lesson_name", "num_periods", "template_id"} <= columns
    with legacy_engine.begin() as db:
        row = db.execute(
            text(
                """
                SELECT textbook_series, lesson_name, num_periods, template_id
                FROM lesson_projects
                WHERE id = 1
                """
            )
        ).mappings().one()
    assert dict(row) == {
        "textbook_series": "KNTT",
        "lesson_name": "",
        "num_periods": 1,
        "template_id": "cv5512",
    }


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
