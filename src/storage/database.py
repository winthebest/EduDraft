"""SQLite engine + session + khởi tạo schema và seed demo user."""
from __future__ import annotations

import os
from collections.abc import AsyncIterator

from sqlalchemy import create_engine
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


def init_db() -> None:
    """Tạo bảng và seed demo account (idempotent)."""
    Base.metadata.create_all(bind=engine)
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
