"""SQLite engine + session + khởi tạo schema và seed demo user."""
from __future__ import annotations

import os
from collections.abc import AsyncIterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_settings
from src.models.db_models import Base, User
from src.services.security import hash_password

_settings = get_settings()


def _ensure_sqlite_dir(url: str) -> None:
    """Tạo thư mục chứa file SQLite nếu chưa có (vd ./data)."""
    prefix = "sqlite:///"
    if url.startswith(prefix):
        path = url[len(prefix):]
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)


_ensure_sqlite_dir(_settings.database_url)

engine = create_engine(
    _settings.database_url,
    connect_args={"check_same_thread": False}
    if _settings.database_url.startswith("sqlite")
    else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _migrate_lesson_project_schema(bind=engine) -> None:
    """Patch existing MVP databases that predate lightweight schema additions."""
    inspector = inspect(bind)
    if not inspector.has_table("lesson_projects"):
        return

    existing = {column["name"] for column in inspector.get_columns("lesson_projects")}
    additions = {
        "textbook_series": "VARCHAR(20) DEFAULT 'KNTT'",
        "lesson_name": "VARCHAR(500) DEFAULT ''",
        "num_periods": "INTEGER DEFAULT 1",
        "template_id": "VARCHAR(50) DEFAULT 'cv5512'",
        "stage": "VARCHAR(20) DEFAULT 'info'",
    }

    missing = [(name, ddl) for name, ddl in additions.items() if name not in existing]
    stage_added = "stage" in {name for name, _ in missing}
    if not missing:
        return

    with bind.begin() as conn:
        for name, ddl in missing:
            conn.execute(text(f"ALTER TABLE lesson_projects ADD COLUMN {name} {ddl}"))
        # Project cũ đã có draft -> coi như đã đi hết flow one-shot: seed stage=synced để
        # mở được ngay ở flow mới (không kẹt ở 'info'). Project chưa có draft giữ 'info'.
        if stage_added and inspector.has_table("drafts"):
            conn.execute(
                text(
                    "UPDATE lesson_projects SET stage = 'synced' "
                    "WHERE id IN (SELECT project_id FROM drafts)"
                )
            )


def _migrate_document_schema(bind=engine) -> None:
    """Thêm cột theo dõi nạp kho RAG (status/content_hash) cho DB có sẵn trước thay đổi này."""
    inspector = inspect(bind)
    if not inspector.has_table("documents"):
        return

    existing = {column["name"] for column in inspector.get_columns("documents")}
    additions = {
        "status": "VARCHAR(20) DEFAULT 'uploaded'",
        "content_hash": "VARCHAR(64) DEFAULT ''",
    }
    missing = [(name, ddl) for name, ddl in additions.items() if name not in existing]
    if not missing:
        return

    with bind.begin() as conn:
        for name, ddl in missing:
            conn.execute(text(f"ALTER TABLE documents ADD COLUMN {name} {ddl}"))


def init_db() -> None:
    """Tạo bảng và seed demo account (idempotent)."""
    Base.metadata.create_all(bind=engine)
    _migrate_lesson_project_schema()
    _migrate_document_schema()
    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == _settings.demo_email).first()
        if existing is None:
            db.add(
                User(
                    email=_settings.demo_email,
                    display_name="Giáo viên Demo",
                    password_hash=hash_password(_settings.demo_password),
                )
            )
            db.commit()


async def get_db() -> AsyncIterator[Session]:
    """FastAPI dependency: mở 1 session cho mỗi request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
