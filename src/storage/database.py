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

_is_sqlite = _db_url.startswith("sqlite")
engine = create_engine(
    _db_url,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    # Postgres/Supabase: pre_ping bỏ connection chết (idle bị Supabase đóng) tránh lỗi rải
    # rác; recycle 5' cho khớp; pool nhỏ + overflow vừa để không cạn kết nối free tier khi
    # đông người. SQLite (test/local) giữ mặc định.
    **(
        {}
        if _is_sqlite
        else {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_size": 5,
            "max_overflow": 5,
        }
    ),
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
        # Project cũ đã có draft -> coi như đã đi tới bước đồng bộ: seed stage=synced để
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


def _migrate_usage_events_indexes(bind=engine) -> None:
    """Tạo index gộp (user_id, created_at) cho usage_events có sẵn.

    create_all() chỉ tạo index cho bảng MỚI, không thêm index vào bảng đã tồn tại (prod).
    Index này tăng tốc gom usage/quota theo user của trang hiện tại (phân trang admin).
    `IF NOT EXISTS` idempotent trên cả SQLite lẫn Postgres.
    """
    inspector = inspect(bind)
    if not inspector.has_table("usage_events"):
        return
    existing = {ix["name"] for ix in inspector.get_indexes("usage_events")}
    if "ix_usage_events_user_created" in existing:
        return
    with bind.begin() as conn:
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_usage_events_user_created "
                "ON usage_events (user_id, created_at)"
            )
        )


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


def _migrate_group_members_schema(bind=engine) -> None:
    """Thêm cột status (active/pending) cho group_members có sẵn trước khi có duyệt tham gia.

    Dòng cũ mặc định 'active' — họ đã là thành viên chính thức trước khi có luồng chờ duyệt.
    """
    inspector = inspect(bind)
    if not inspector.has_table("group_members"):
        return

    existing = {column["name"] for column in inspector.get_columns("group_members")}
    if "status" in existing:
        return

    with bind.begin() as conn:
        conn.execute(
            text("ALTER TABLE group_members ADD COLUMN status VARCHAR(20) DEFAULT 'active'")
        )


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
        # Acc demo phát CÔNG KHAI cho beta (role user/admin_viewer) -> admin chính BẮT BUỘC
        # là acc riêng từ env, mật khẩu không được trùng bộ demo ai-cũng-biết.
        if not (_settings.admin_email.strip() and _settings.admin_password.strip()):
            raise RuntimeError(
                "Production thiếu ADMIN_EMAIL/ADMIN_PASSWORD (admin chính) — các acc demo "
                "chỉ còn quyền user/admin_viewer, không thay được admin."
            )
        _demo_passwords = {
            _settings.demo_password,
            _settings.demo_teacher_password,
            _settings.demo_viewer_password,
        }
        if _settings.admin_password in _demo_passwords or len(_settings.admin_password) < 8:
            raise RuntimeError(
                "ADMIN_PASSWORD production phải ≥8 ký tự và KHÁC mật khẩu demo công khai."
            )
    Base.metadata.create_all(bind=engine)
    _migrate_lesson_project_schema()
    _migrate_document_schema()
    _migrate_user_schema()
    _migrate_usage_events_schema()
    _migrate_usage_events_indexes()
    _migrate_support_messages_schema()
    _migrate_group_members_schema()
    with SessionLocal() as db:
        # Admin CHÍNH (toàn quyền) — seed từ ADMIN_EMAIL/ADMIN_PASSWORD, chỉ chủ hệ thống
        # biết mật khẩu. KHÔNG ghi đè mật khẩu nếu acc đã tồn tại (đổi qua UI Cài đặt).
        admin_email = _settings.admin_email.strip().lower()
        if admin_email and _settings.admin_password.strip():
            owner = db.query(User).filter(User.email == admin_email).first()
            if owner is None:
                db.add(
                    User(
                        email=admin_email,
                        display_name="Quản trị hệ thống",
                        password_hash=hash_password(_settings.admin_password),
                        role="admin",
                    )
                )
                db.commit()
            elif owner.role != "admin":
                owner.role = "admin"
                db.commit()

        # Acc demo PHÁT CHO BETA USER -> role user. Thiết kế cũ auto-thăng demo lên admin
        # mỗi lần boot (mật khẩu công khai trong repo = lỗ hổng) -> giờ HẠ về user nếu DB
        # cũ còn giữ admin, trừ khi demo chính là admin_email cấu hình ở trên.
        demo = db.query(User).filter(User.email == _settings.demo_email).first()
        if demo is None:
            db.add(
                User(
                    email=_settings.demo_email,
                    display_name="Giáo viên Demo",
                    password_hash=hash_password(_settings.demo_password),
                    role="user",
                )
            )
            db.commit()
        elif demo.role != "user" and demo.email != admin_email:
            demo.role = "user"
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

        # Dọn acc demo tự tạo (nút "dùng thử" ở màn đăng nhập) đã quá hạn TTL.
        from src.storage import repositories

        removed = repositories.delete_expired_demo_users(
            db, _settings.demo_account_ttl_days
        )
        if removed:
            print(f"Đã dọn {removed} tài khoản dùng thử quá {_settings.demo_account_ttl_days} ngày")


async def get_db() -> AsyncIterator[Session]:
    """FastAPI dependency: mở 1 session cho mỗi request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
