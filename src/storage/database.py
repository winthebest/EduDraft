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


# Supabase đôi khi đưa connection string scheme cũ `postgres://`; SQLAlchemy 2.0 chỉ nhận
# `postgresql://` -> tự chuẩn hóa để dán chuỗi kiểu nào cũng chạy, khỏi sửa tay.
_db_url = _settings.database_url
if _db_url.startswith("postgres://"):
    _db_url = "postgresql://" + _db_url[len("postgres://"):]

_ensure_sqlite_dir(_db_url)

engine = create_engine(
    _db_url,
    connect_args={"check_same_thread": False}
    if _db_url.startswith("sqlite")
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


def _migrate_user_schema(bind=engine) -> None:
    """Thêm cột role/is_active cho bảng users có sẵn trước khi có phân quyền admin."""
    inspector = inspect(bind)
    if not inspector.has_table("users"):
        return

    existing = {column["name"] for column in inspector.get_columns("users")}
    additions = {
        "role": "VARCHAR(20) DEFAULT 'user'",
        "is_active": "BOOLEAN DEFAULT TRUE",
    }
    missing = [(name, ddl) for name, ddl in additions.items() if name not in existing]
    if not missing:
        return

    with bind.begin() as conn:
        for name, ddl in missing:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl}"))


def _migrate_usage_events_schema(bind=engine) -> None:
    """Thêm cột làm giàu telemetry (request_id/provider/...) cho usage_events có sẵn."""
    inspector = inspect(bind)
    if not inspector.has_table("usage_events"):
        return

    existing = {column["name"] for column in inspector.get_columns("usage_events")}
    additions = {
        "request_id": "VARCHAR(32) DEFAULT ''",
        "provider": "VARCHAR(40) DEFAULT ''",
        "total_tokens": "INTEGER DEFAULT 0",
        "tokens_estimated": "BOOLEAN DEFAULT FALSE",
        "error_type": "VARCHAR(40) DEFAULT ''",
    }
    missing = [(name, ddl) for name, ddl in additions.items() if name not in existing]
    if not missing:
        return

    with bind.begin() as conn:
        for name, ddl in missing:
            conn.execute(text(f"ALTER TABLE usage_events ADD COLUMN {name} {ddl}"))


def _migrate_support_messages_schema(bind=engine) -> None:
    """Thêm cột reply/replied_at/reply_seen cho support_messages có sẵn (tính năng admin trả lời)."""
    inspector = inspect(bind)
    if not inspector.has_table("support_messages"):
        return

    existing = {column["name"] for column in inspector.get_columns("support_messages")}
    additions = {
        "reply": "TEXT DEFAULT ''",
        "replied_at": "TIMESTAMP",
        "reply_seen": "BOOLEAN DEFAULT FALSE",
    }
    missing = [(name, ddl) for name, ddl in additions.items() if name not in existing]
    if not missing:
        return

    with bind.begin() as conn:
        for name, ddl in missing:
            conn.execute(text(f"ALTER TABLE support_messages ADD COLUMN {name} {ddl}"))


def init_db() -> None:
    """Tạo bảng và seed demo account (idempotent)."""
    # Fail-fast: chặn cấu hình production làm mất dữ liệu/mất phiên (SQLite ephemeral hoặc
    # JWT secret mặc định công khai) -> dừng ngay lúc khởi động thay vì chạy sai âm thầm.
    if _settings.app_env == "production":
        if _db_url.startswith("sqlite"):
            raise RuntimeError(
                "Production đang dùng SQLite (ephemeral) — set DATABASE_URL trỏ Postgres/Supabase."
            )
        if _settings.jwt_secret_key == "edudraft-dev-jwt-secret-change-me":
            raise RuntimeError(
                "JWT_SECRET_KEY vẫn là giá trị mặc định — set khóa bí mật riêng cho production."
            )
    Base.metadata.create_all(bind=engine)
    _migrate_lesson_project_schema()
    _migrate_document_schema()
    _migrate_user_schema()
    _migrate_usage_events_schema()
    _migrate_support_messages_schema()
    with SessionLocal() as db:
        demo = db.query(User).filter(User.email == _settings.demo_email).first()
        if demo is None:
            db.add(
                User(
                    email=_settings.demo_email,
                    display_name="Giáo viên Demo",
                    password_hash=hash_password(_settings.demo_password),
                    role="admin",
                )
            )
            db.commit()
        elif demo.role != "admin":
            # Đảm bảo luôn có 1 admin để đăng nhập quản trị (tài khoản demo).
            demo.role = "admin"
            db.commit()

        # Tài khoản giáo viên demo (role thường) để thử luồng người dùng.
        teacher = (
            db.query(User)
            .filter(User.email == _settings.demo_teacher_email)
            .first()
        )
        if teacher is None:
            db.add(
                User(
                    email=_settings.demo_teacher_email,
                    display_name="Giáo viên Demo",
                    password_hash=hash_password(_settings.demo_teacher_password),
                    role="user",
                )
            )
            db.commit()

        # Tài khoản admin phụ demo (chỉ xem) để thử phân quyền admin_viewer.
        viewer = (
            db.query(User)
            .filter(User.email == _settings.demo_viewer_email)
            .first()
        )
        if viewer is None:
            db.add(
                User(
                    email=_settings.demo_viewer_email,
                    display_name="Quản trị viên (chỉ xem)",
                    password_hash=hash_password(_settings.demo_viewer_password),
                    role="admin_viewer",
                )
            )
            db.commit()
        elif viewer.role != "admin_viewer":
            viewer.role = "admin_viewer"
            db.commit()


async def get_db() -> AsyncIterator[Session]:
    """FastAPI dependency: mở 1 session cho mỗi request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
