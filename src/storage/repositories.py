"""CRUD helpers mỏng trên ORM — tách query khỏi route."""
from __future__ import annotations

import hashlib

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.db_models import Document, Draft, LessonProject, User, UserQuota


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


def list_users(db: Session, q: str = "") -> list[User]:
    """Danh sách user cho trang quản trị; q lọc theo email/tên (không phân biệt hoa thường)."""
    stmt = select(User).order_by(User.created_at.asc())
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            func.lower(User.email).like(like) | func.lower(User.display_name).like(like)
        )
    return list(db.scalars(stmt))


def count_projects_for_user(db: Session, user_id: int) -> int:
    return (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.owner_id == user_id
            )
        )
        or 0
    )


def count_projects_today_for_user(db: Session, user_id: int, since) -> int:
    return (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.owner_id == user_id,
                LessonProject.created_at >= since,
            )
        )
        or 0
    )


def project_counts_by_user(db: Session) -> dict[int, int]:
    """{owner_id: số giáo án} — gom 1 query thay cho N lần đếm (trang Người dùng)."""
    rows = db.execute(
        select(LessonProject.owner_id, func.count(LessonProject.id)).group_by(
            LessonProject.owner_id
        )
    ).all()
    return {uid: n for uid, n in rows}


def project_counts_today_by_user(db: Session, since) -> dict[int, int]:
    """{owner_id: số giáo án tạo từ `since`} — gom 1 query (trang Người dùng)."""
    rows = db.execute(
        select(LessonProject.owner_id, func.count(LessonProject.id))
        .where(LessonProject.created_at >= since)
        .group_by(LessonProject.owner_id)
    ).all()
    return {uid: n for uid, n in rows}


def list_all_projects(db: Session) -> list[LessonProject]:
    """Mọi giáo án (mọi user) cho trang tổng quan nội dung của admin."""
    return list(
        db.scalars(select(LessonProject).order_by(LessonProject.updated_at.desc()))
    )


def list_all_documents(db: Session) -> list[Document]:
    """Mọi tài liệu nguồn (mọi user) cho trang Học liệu của admin."""
    return list(db.scalars(select(Document).order_by(Document.created_at.desc())))


def material_counts_by_project(db: Session) -> dict[int, int]:
    """Map project_id -> số học liệu (generated_materials trong draft)."""
    out: dict[int, int] = {}
    for pid, content in db.execute(
        select(Draft.project_id, Draft.content_json)
    ).all():
        mats = (content or {}).get("generated_materials") or []
        out[pid] = len(mats)
    return out


def flag_feedback_stats(db: Session) -> dict:
    """Gom nhãn 'Cần rà soát' của mọi draft -> đếm theo kind & source.

    Mỗi flag: shown (đã hiện), checked / dismissed (GV đã rà). dismissed = 'flag thừa' ->
    dismissed_rate (trên số đã rà) chính là tín hiệu precision để hiệu chỉnh ngưỡng/prompt.
    """
    def _bucket() -> dict[str, int]:
        return {"shown": 0, "checked": 0, "dismissed": 0}

    by_kind: dict[str, dict[str, int]] = {}
    by_source: dict[str, dict[str, int]] = {}
    total_flags = 0
    for (content,) in db.execute(select(Draft.content_json)).all():
        evaluation = (content or {}).get("evaluation") or {}
        feedback = evaluation.get("feedback") or {}
        for flag in evaluation.get("flags") or []:
            kind = flag.get("kind") or "?"
            source = flag.get("source") or "?"
            st = feedback.get(flag.get("id"))
            total_flags += 1
            for buckets, key in ((by_kind, kind), (by_source, source)):
                b = buckets.setdefault(key, _bucket())
                b["shown"] += 1
                if st in ("checked", "dismissed"):
                    b[st] += 1
    return {"by_kind": by_kind, "by_source": by_source, "total_flags": total_flags}


def update_user(db: Session, user: User, data: dict) -> User:
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    db.delete(user)
    db.commit()


# ---- quota (GĐ5) ----
def get_quota(db: Session, user_id: int) -> UserQuota | None:
    return db.scalar(select(UserQuota).where(UserQuota.user_id == user_id))


def upsert_quota(db: Session, user_id: int, data: dict) -> UserQuota:
    """Tạo/cập nhật override hạn mức cho user. ``data`` chỉ chứa khóa cần đổi."""
    row = get_quota(db, user_id)
    if row is None:
        row = UserQuota(user_id=user_id)
        db.add(row)
    for key, value in data.items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


def list_audit_logs(
    db: Session, *, page: int = 1, page_size: int = 50
) -> tuple[int, list]:
    """Nhật ký quản trị (mới nhất trước) + tổng số, có phân trang."""
    from src.models.db_models import AdminAuditLog

    total = db.scalar(select(func.count(AdminAuditLog.id))) or 0
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    rows = list(
        db.scalars(
            select(AdminAuditLog)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
    )
    return total, rows


def create_message(
    db: Session,
    *,
    user_id: int | None,
    kind: str,
    category: str = "",
    email: str = "",
    content: str,
):
    """Lưu 1 tin Hỗ trợ/Góp ý từ người dùng."""
    from src.models.db_models import SupportMessage

    msg = SupportMessage(
        user_id=user_id, kind=kind, category=category, email=email, content=content
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def list_messages(
    db: Session,
    *,
    kind: str | None = None,
    archived: bool = False,
    page: int = 1,
    page_size: int = 50,
) -> tuple[int, list]:
    """Danh sách tin Hỗ trợ/Góp ý (mới nhất trước) + tổng số, có phân trang.

    archived=False -> hộp thư (chưa giải quyết); archived=True -> Kho (đã giải quyết).
    """
    from src.models.db_models import SupportMessage

    base = select(SupportMessage)
    count_stmt = select(func.count(SupportMessage.id))
    # Tách hộp thư vs Kho theo trạng thái archived.
    box_cond = (
        SupportMessage.status == "archived"
        if archived
        else SupportMessage.status != "archived"
    )
    base = base.where(box_cond)
    count_stmt = count_stmt.where(box_cond)
    if kind:
        base = base.where(SupportMessage.kind == kind)
        count_stmt = count_stmt.where(SupportMessage.kind == kind)
    total = db.scalar(count_stmt) or 0
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    rows = list(
        db.scalars(
            base.order_by(SupportMessage.created_at.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
    )
    return total, rows


def get_message(db: Session, message_id: int):
    from src.models.db_models import SupportMessage

    return db.get(SupportMessage, message_id)


def update_message_status(db: Session, msg, status: str):
    msg.status = status
    db.commit()
    db.refresh(msg)
    return msg


def delete_message(db: Session, msg) -> None:
    db.delete(msg)
    db.commit()


def count_unread_messages(db: Session) -> int:
    from src.models.db_models import SupportMessage

    return db.scalar(
        select(func.count(SupportMessage.id)).where(SupportMessage.status == "new")
    ) or 0


def reply_to_message(db: Session, msg, reply: str):
    """Admin trả lời 1 tin: lưu nội dung + thời điểm; reset reply_seen để bật chuông cho user."""
    from datetime import UTC, datetime

    msg.reply = reply
    # Naive UTC để khớp created_at và so sánh thời gian (xem db_models._now).
    msg.replied_at = datetime.now(UTC).replace(tzinfo=None)
    msg.reply_seen = False
    if msg.status == "new":
        msg.status = "read"  # admin đã đọc + trả lời
    db.commit()
    db.refresh(msg)
    return msg


def list_my_replies(db: Session, user_id: int) -> list:
    """Các tin của user đã được admin trả lời (mới trả lời trước) — nguồn cho chuông thông báo."""
    from src.models.db_models import SupportMessage

    return list(
        db.scalars(
            select(SupportMessage)
            .where(
                SupportMessage.user_id == user_id,
                SupportMessage.reply != "",
            )
            .order_by(SupportMessage.replied_at.desc())
        )
    )


def list_messages_for_user(db: Session, user_id: int) -> list:
    """Mọi tin Hỗ trợ/Góp ý user đã gửi (mới nhất trước) — cho mục 'của tôi' ở Trang chủ."""
    from src.models.db_models import SupportMessage

    return list(
        db.scalars(
            select(SupportMessage)
            .where(SupportMessage.user_id == user_id)
            .order_by(SupportMessage.created_at.desc())
        )
    )


def count_unseen_replies(db: Session, user_id: int) -> int:
    """Số phản hồi user chưa xem -> badge trên chuông."""
    from src.models.db_models import SupportMessage

    return db.scalar(
        select(func.count(SupportMessage.id)).where(
            SupportMessage.user_id == user_id,
            SupportMessage.reply != "",
            SupportMessage.reply_seen.is_(False),
        )
    ) or 0


def mark_replies_seen(db: Session, user_id: int, message_id: int | None = None) -> None:
    """Đánh dấu đã xem phản hồi (tất cả, hoặc 1 tin) cho user -> tắt badge."""
    from src.models.db_models import SupportMessage

    rows = db.scalars(
        select(SupportMessage).where(
            SupportMessage.user_id == user_id,
            SupportMessage.reply != "",
            SupportMessage.reply_seen.is_(False),
        )
    )
    for m in rows:
        if message_id is None or m.id == message_id:
            m.reply_seen = True
    db.commit()


def message_counts(db: Session) -> dict:
    """Tổng & số chưa đọc theo từng loại (support/feedback) cho tab quản trị."""
    from src.models.db_models import SupportMessage

    def c(*conds) -> int:
        stmt = select(func.count(SupportMessage.id))
        for cond in conds:
            stmt = stmt.where(cond)
        return db.scalar(stmt) or 0

    msg = SupportMessage
    inbox = msg.status != "archived"  # các tab hộp thư không tính tin đã vào Kho
    return {
        "all": c(inbox),
        "support": c(inbox, msg.kind == "support"),
        "feedback": c(inbox, msg.kind == "feedback"),
        "unread": c(msg.status == "new"),
        "unread_support": c(msg.kind == "support", msg.status == "new"),
        "unread_feedback": c(msg.kind == "feedback", msg.status == "new"),
        "archived": c(msg.status == "archived"),
    }


def audit_logs_for_target(
    db: Session, target_type: str, target_id: int, limit: int = 20
) -> list:
    from src.models.db_models import AdminAuditLog

    return list(
        db.scalars(
            select(AdminAuditLog)
            .where(
                AdminAuditLog.target_type == target_type,
                AdminAuditLog.target_id == target_id,
            )
            .order_by(AdminAuditLog.created_at.desc())
            .limit(limit)
        )
    )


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


def get_project_any(db: Session, project_id: int) -> LessonProject | None:
    """Lấy project không lọc owner (dùng cho kiểm tra quyền chia sẻ)."""
    return db.get(LessonProject, project_id)


# ---- chia sẻ giáo án ----
def create_share(
    db: Session, *, project_id: int, owner_id: int, shared_with_user_id: int, role: str
):
    """Tạo hoặc cập nhật chia sẻ (1 người nhận / 1 project là duy nhất)."""
    from src.models.db_models import LessonShare

    existing = db.scalar(
        select(LessonShare).where(
            LessonShare.project_id == project_id,
            LessonShare.shared_with_user_id == shared_with_user_id,
        )
    )
    if existing is not None:
        existing.role = role
        db.commit()
        db.refresh(existing)
        return existing
    share = LessonShare(
        project_id=project_id,
        owner_id=owner_id,
        shared_with_user_id=shared_with_user_id,
        role=role,
    )
    db.add(share)
    db.commit()
    db.refresh(share)
    return share


def list_shares_for_project(db: Session, project_id: int) -> list:
    from src.models.db_models import LessonShare

    return list(
        db.scalars(
            select(LessonShare)
            .where(LessonShare.project_id == project_id)
            .order_by(LessonShare.created_at.desc())
        )
    )


def get_share_for_user(db: Session, project_id: int, user_id: int):
    from src.models.db_models import LessonShare

    return db.scalar(
        select(LessonShare).where(
            LessonShare.project_id == project_id,
            LessonShare.shared_with_user_id == user_id,
        )
    )


def get_share(db: Session, share_id: int):
    from src.models.db_models import LessonShare

    return db.get(LessonShare, share_id)


def delete_share(db: Session, share) -> None:
    db.delete(share)
    db.commit()


def delete_shares_for_project(db: Session, project_id: int) -> None:
    for s in list_shares_for_project(db, project_id):
        db.delete(s)
    db.commit()


def list_projects_shared_with(db: Session, user_id: int) -> list[tuple]:
    """Trả [(project, role)] các giáo án được chia sẻ cho user, mới nhất trước."""
    from src.models.db_models import LessonShare

    rows = db.execute(
        select(LessonProject, LessonShare.role)
        .join(LessonShare, LessonShare.project_id == LessonProject.id)
        .where(LessonShare.shared_with_user_id == user_id)
        .order_by(LessonProject.updated_at.desc())
    ).all()
    return [(p, role) for p, role in rows]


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
