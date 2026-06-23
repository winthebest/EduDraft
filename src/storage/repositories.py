"""CRUD helpers mỏng trên ORM — tách query khỏi route."""
from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.db_models import Document, Draft, LessonProject, User


def content_hash(content: str) -> str:
    """sha256 nội dung tài liệu -> định danh ổn định để dedup/phát hiện nội dung đổi."""
    return hashlib.sha256((content or "").encode("utf-8")).hexdigest()


# ---- users ----
def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def create_user(
    db: Session,
    *,
    email: str,
    display_name: str,
    password_hash: str,
) -> User:
    user = User(email=email, display_name=display_name, password_hash=password_hash)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---- projects ----
def list_projects(db: Session, owner_id: int) -> list[LessonProject]:
    return list(
        db.scalars(
            select(LessonProject)
            .where(LessonProject.owner_id == owner_id)
            .order_by(LessonProject.updated_at.desc())
        )
    )


def get_project(db: Session, project_id: int, owner_id: int) -> LessonProject | None:
    return db.scalar(
        select(LessonProject).where(
            LessonProject.id == project_id,
            LessonProject.owner_id == owner_id,
        )
    )


def create_project(db: Session, owner_id: int, data: dict) -> LessonProject:
    project = LessonProject(owner_id=owner_id, **data)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project: LessonProject, data: dict) -> LessonProject:
    for key, value in data.items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: LessonProject) -> None:
    """Xóa project + cascade documents & drafts (quan hệ đã cấu hình cascade)."""
    db.delete(project)
    db.commit()


# ---- documents ----
def add_document(
    db: Session,
    project_id: int,
    owner_id: int,
    filename: str,
    content: str,
) -> Document:
    doc = Document(
        project_id=project_id,
        owner_id=owner_id,
        filename=filename,
        content=content,
        content_hash=content_hash(content),
        status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def list_documents(db: Session, project_id: int) -> list[Document]:
    return list(
        db.scalars(select(Document).where(Document.project_id == project_id))
    )


def set_documents_status(
    db: Session, documents: list[Document], status: str, *, set_hash: bool = False
) -> None:
    """Cập nhật status nạp kho cho nhiều tài liệu (embedded/failed). ``set_hash`` ghi lại
    content_hash hiện tại (đánh dấu nội dung này đã được embed) — dùng khi nạp thành công."""
    for doc in documents:
        doc.status = status
        if set_hash:
            doc.content_hash = content_hash(doc.content)
    db.commit()


# ---- drafts ----
def get_draft(db: Session, project_id: int) -> Draft | None:
    return db.scalar(select(Draft).where(Draft.project_id == project_id))


def _apply_draft_payload(
    draft: Draft,
    content_json: dict,
    checklist_json: list,
    source_chunks_json: list,
) -> Draft:
    draft.content_json = content_json
    draft.checklist_json = checklist_json
    draft.source_chunks_json = source_chunks_json
    return draft


def upsert_draft(
    db: Session,
    project_id: int,
    content_json: dict,
    checklist_json: list,
    source_chunks_json: list,
) -> Draft:
    draft = get_draft(db, project_id)

    if draft is None:
        draft = _apply_draft_payload(
            Draft(project_id=project_id),
            content_json,
            checklist_json,
            source_chunks_json,
        )

        try:
            with db.begin_nested():
                db.add(draft)
                db.flush()
        except IntegrityError:
            draft = get_draft(db, project_id)

            if draft is None:
                raise

            _apply_draft_payload(
                draft,
                content_json,
                checklist_json,
                source_chunks_json,
            )
    else:
        _apply_draft_payload(
            draft,
            content_json,
            checklist_json,
            source_chunks_json,
        )

    db.commit()
    db.refresh(draft)
    return draft
