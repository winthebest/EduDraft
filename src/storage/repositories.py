"""CRUD helpers mỏng trên ORM — tách query khỏi route."""

from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.db_models import (
    Document,
    Draft,
    Group,
    GroupLesson,
    GroupMember,
    GroupMessage,
    LessonProject,
    LessonShare,
    SupportMessage,
    User,
    UserQuota,
)


def content_hash(content: str) -> str:
    """sha256 nội dung tài liệu -> định danh ổn định để dedup/phát hiện nội dung đổi."""
    return hashlib.sha256((content or "").encode("utf-8")).hexdigest()


# ---- users ----
def get_user_by_email(db: Session, email: str) -> User | None:
    """User theo email (khóa đăng nhập) — None nếu chưa đăng ký."""
    return db.scalar(select(User).where(User.email == email))


def get_user_by_id(db: Session, user_id: int) -> User | None:
    """User theo id — None nếu không tồn tại."""
    return db.get(User, user_id)


def create_user(
    db: Session,
    *,
    email: str,
    display_name: str,
    password_hash: str,
    role: str = "user",
    demo_token: str | None = None,
) -> User:
    """Tạo user mới; ``demo_token`` != None đánh dấu acc dùng-thử (dọn định kỳ)."""
    user = User(
        email=email,
        display_name=display_name,
        password_hash=password_hash,
        role=role,
        demo_token=demo_token,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_users(db: Session, q: str = "") -> list[User]:
    """Danh sách user cho trang quản trị; q lọc theo email/tên (không phân biệt hoa thường)."""
    stmt = select(User).order_by(User.created_at.asc())
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(User.email).like(like) | func.lower(User.display_name).like(like))
    return list(db.scalars(stmt))


def _user_filter_conds(q: str = "", role: str | None = None, is_active: bool | None = None) -> list:
    """Điều kiện lọc trên CỘT của bảng users (rẻ, dùng index) — dùng chung count + page."""
    conds = []
    if q:
        like = f"%{q.lower()}%"
        conds.append(func.lower(User.email).like(like) | func.lower(User.display_name).like(like))
    if role:
        conds.append(User.role == role)
    if is_active is not None:
        conds.append(User.is_active.is_(is_active))
    return conds


def list_users_page(
    db: Session,
    *,
    q: str = "",
    role: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[int, list[User]]:
    """Trang user cho admin: lọc theo cột (q/role/is_active) + phân trang ở SQL.

    Chỉ lọc các trường columnar (rẻ). Số liệu dẫn xuất (usage/quota) được gom riêng cho
    CHỈ user của trang này ở tầng route -> không quét toàn bảng usage_events mỗi lần.
    """
    conds = _user_filter_conds(q, role, is_active)
    count_stmt = select(func.count(User.id))
    if conds:
        count_stmt = count_stmt.where(*conds)
    total = db.scalar(count_stmt) or 0

    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    stmt = select(User).order_by(User.created_at.asc())
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    return total, list(db.scalars(stmt))


def count_projects_for_user(db: Session, user_id: int) -> int:
    """Số giáo án user đang sở hữu (đếm cho hạn mức)."""
    return db.scalar(select(func.count(LessonProject.id)).where(LessonProject.owner_id == user_id)) or 0


def count_projects_today_for_user(db: Session, user_id: int, since: datetime) -> int:
    """Số giáo án user tạo từ mốc ``since`` (chặn hạn mức theo ngày)."""
    return (
        db.scalar(
            select(func.count(LessonProject.id)).where(
                LessonProject.owner_id == user_id,
                LessonProject.created_at >= since,
            )
        )
        or 0
    )


def project_counts_by_user(db: Session, user_ids: list[int] | None = None) -> dict[int, int]:
    """{owner_id: số giáo án} — gom 1 query. user_ids: chỉ gom cho user của trang hiện tại."""
    stmt = select(LessonProject.owner_id, func.count(LessonProject.id)).group_by(LessonProject.owner_id)
    if user_ids is not None:
        if not user_ids:
            return {}
        stmt = stmt.where(LessonProject.owner_id.in_(user_ids))
    rows = db.execute(stmt).all()
    return {uid: n for uid, n in rows}


def project_counts_today_by_user(db: Session, since: datetime, user_ids: list[int] | None = None) -> dict[int, int]:
    """{owner_id: số giáo án tạo từ `since`} — gom 1 query, tùy chọn scope theo user_ids."""
    stmt = (
        select(LessonProject.owner_id, func.count(LessonProject.id))
        .where(LessonProject.created_at >= since)
        .group_by(LessonProject.owner_id)
    )
    if user_ids is not None:
        if not user_ids:
            return {}
        stmt = stmt.where(LessonProject.owner_id.in_(user_ids))
    rows = db.execute(stmt).all()
    return {uid: n for uid, n in rows}


def list_all_projects(db: Session) -> list[LessonProject]:
    """Mọi giáo án (mọi user) cho trang tổng quan nội dung của admin."""
    return list(db.scalars(select(LessonProject).order_by(LessonProject.updated_at.desc())))


def list_all_documents(db: Session) -> list[Document]:
    """Mọi tài liệu nguồn (mọi user) cho trang Học liệu của admin."""
    return list(db.scalars(select(Document).order_by(Document.created_at.desc())))


def material_counts_by_project(db: Session) -> dict[int, int]:
    """Map project_id -> số học liệu (generated_materials trong draft)."""
    out: dict[int, int] = {}
    for pid, content in db.execute(select(Draft.project_id, Draft.content_json)).all():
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
    """Ghi đè các trường trong ``data`` lên user rồi commit."""
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    """Xóa user + dọn các dòng phụ thuộc không có cascade ORM.

    Projects/documents/drafts đi theo cascade quan hệ. Còn lại phải dọn tay để Postgres
    không vướng FK: quota + chia sẻ (2 chiều) + dấu vết trong tổ chuyên môn xóa hẳn;
    usage_events/support_messages giữ lại cho thống kê nhưng gỡ user_id (cột nullable).
    """
    from sqlalchemy import update as sa_update

    from src.models.db_models import (
        Group,
        GroupLesson,
        GroupMember,
        GroupMessage,
        LessonShare,
        SupportMessage,
        UsageEvent,
    )

    uid = user.id
    db.query(UserQuota).filter(UserQuota.user_id == uid).delete()
    db.query(LessonShare).filter((LessonShare.owner_id == uid) | (LessonShare.shared_with_user_id == uid)).delete()
    # Tổ chuyên môn: gỡ bài user chia sẻ / bài thuộc project của user (project sắp cascade
    # nhưng group_lessons/messages tham chiếu FK không có cascade ORM), tin nhắn, tư cách
    # thành viên. Tổ user tạo: chuyển created_by cho thành viên khác (ưu tiên tổ trưởng);
    # tổ không còn ai -> xóa cả tổ.
    project_ids = [p.id for p in user.projects]
    db.query(GroupLesson).filter((GroupLesson.shared_by == uid) | (GroupLesson.project_id.in_(project_ids))).delete(
        synchronize_session=False
    )
    db.query(GroupMessage).filter((GroupMessage.user_id == uid) | (GroupMessage.project_id.in_(project_ids))).delete(
        synchronize_session=False
    )
    db.query(GroupMember).filter(GroupMember.user_id == uid).delete()
    for group in db.scalars(select(Group).where(Group.created_by == uid)):
        heir = db.scalar(
            select(GroupMember)
            .where(GroupMember.group_id == group.id)
            .order_by(GroupMember.role != "to_truong", GroupMember.joined_at)
        )
        if heir is not None:
            group.created_by = heir.user_id
        else:
            db.query(GroupLesson).filter(GroupLesson.group_id == group.id).delete()
            db.query(GroupMessage).filter(GroupMessage.group_id == group.id).delete()
            db.delete(group)
    db.execute(sa_update(UsageEvent).where(UsageEvent.user_id == uid).values(user_id=None))
    db.execute(sa_update(SupportMessage).where(SupportMessage.user_id == uid).values(user_id=None))
    db.delete(user)
    db.commit()


def delete_expired_demo_users(db: Session, ttl_days: int) -> int:
    """Dọn acc demo (users.demo_token != NULL) tạo quá ``ttl_days`` ngày. Trả số acc đã xóa.

    Chạy lúc app khởi động — acc demo sinh từ nút "dùng thử" ở màn đăng nhập.
    """
    from datetime import UTC, datetime, timedelta

    if ttl_days <= 0:
        return 0
    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=ttl_days)
    expired = list(db.scalars(select(User).where(User.demo_token.is_not(None), User.created_at < cutoff)))
    for user in expired:
        delete_user(db, user)
    return len(expired)


# ---- quota (GĐ5) ----
def get_quota(db: Session, user_id: int) -> UserQuota | None:
    """Override hạn mức riêng của user — None nếu dùng mặc định hệ thống."""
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


def list_audit_logs(db: Session, *, page: int = 1, page_size: int = 50) -> tuple[int, list]:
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
) -> SupportMessage:
    """Lưu 1 tin Hỗ trợ/Góp ý từ người dùng."""
    from src.models.db_models import SupportMessage

    msg = SupportMessage(user_id=user_id, kind=kind, category=category, email=email, content=content)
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
    box_cond = SupportMessage.status == "archived" if archived else SupportMessage.status != "archived"
    base = base.where(box_cond)
    count_stmt = count_stmt.where(box_cond)
    if kind:
        base = base.where(SupportMessage.kind == kind)
        count_stmt = count_stmt.where(SupportMessage.kind == kind)
    total = db.scalar(count_stmt) or 0
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    rows = list(
        db.scalars(base.order_by(SupportMessage.created_at.desc()).limit(page_size).offset((page - 1) * page_size))
    )
    return total, rows


def get_message(db: Session, message_id: int) -> SupportMessage | None:
    """Tin hỗ trợ/góp ý theo id — None nếu không có."""
    from src.models.db_models import SupportMessage

    return db.get(SupportMessage, message_id)


def update_message_status(db: Session, msg: SupportMessage, status: str) -> SupportMessage:
    """Đổi trạng thái xử lý 1 tin (new/read/archived)."""
    msg.status = status
    db.commit()
    db.refresh(msg)
    return msg


def delete_message(db: Session, msg: SupportMessage) -> None:
    """Xóa hẳn 1 tin hỗ trợ/góp ý."""
    db.delete(msg)
    db.commit()


def count_unread_messages(db: Session) -> int:
    """Số tin trạng thái 'new' (chưa đọc) cho badge chuông admin."""
    from src.models.db_models import SupportMessage

    return db.scalar(select(func.count(SupportMessage.id)).where(SupportMessage.status == "new")) or 0


def reply_to_message(db: Session, msg: SupportMessage, reply: str) -> SupportMessage:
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
            select(SupportMessage).where(SupportMessage.user_id == user_id).order_by(SupportMessage.created_at.desc())
        )
    )


def count_unseen_replies(db: Session, user_id: int) -> int:
    """Số phản hồi user chưa xem -> badge trên chuông."""
    from src.models.db_models import SupportMessage

    return (
        db.scalar(
            select(func.count(SupportMessage.id)).where(
                SupportMessage.user_id == user_id,
                SupportMessage.reply != "",
                SupportMessage.reply_seen.is_(False),
            )
        )
        or 0
    )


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
        """Đếm SupportMessage khớp toàn bộ ``conds``."""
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


def audit_logs_for_target(db: Session, target_type: str, target_id: int, limit: int = 20) -> list:
    """Nhật ký thao tác admin trên 1 đối tượng (mới nhất trước), tối đa ``limit`` dòng."""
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
    """Giáo án của 1 user, mới cập nhật trước."""
    return list(
        db.scalars(
            select(LessonProject).where(LessonProject.owner_id == owner_id).order_by(LessonProject.updated_at.desc())
        )
    )


def get_project(db: Session, project_id: int, owner_id: int) -> LessonProject | None:
    """Giáo án theo id CÓ kiểm chủ sở hữu — None nếu không phải của user."""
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
def create_share(db: Session, *, project_id: int, owner_id: int, shared_with_user_id: int, role: str) -> LessonShare:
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
    """Các lượt chia sẻ của 1 project (mới nhất trước)."""
    from src.models.db_models import LessonShare

    return list(
        db.scalars(
            select(LessonShare).where(LessonShare.project_id == project_id).order_by(LessonShare.created_at.desc())
        )
    )


def get_share_for_user(db: Session, project_id: int, user_id: int) -> LessonShare | None:
    """Lượt chia sẻ project tới đúng 1 user — None nếu chưa chia sẻ cho họ."""
    from src.models.db_models import LessonShare

    return db.scalar(
        select(LessonShare).where(
            LessonShare.project_id == project_id,
            LessonShare.shared_with_user_id == user_id,
        )
    )


def get_share(db: Session, share_id: int) -> LessonShare | None:
    """Lượt chia sẻ theo id — None nếu không có."""
    from src.models.db_models import LessonShare

    return db.get(LessonShare, share_id)


def delete_share(db: Session, share: LessonShare) -> None:
    """Thu hồi 1 lượt chia sẻ giáo án."""
    db.delete(share)
    db.commit()


def delete_shares_for_project(db: Session, project_id: int) -> None:
    """Thu hồi mọi lượt chia sẻ của 1 project (khi xóa/hủy chia sẻ)."""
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
    """Tạo giáo án mới cho user từ ``data`` (metadata bài học)."""
    project = LessonProject(owner_id=owner_id, **data)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project: LessonProject, data: dict) -> LessonProject:
    """Ghi đè các trường trong ``data`` lên project rồi commit."""
    for key, value in data.items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: LessonProject) -> None:
    """Xóa project + cascade documents & drafts (quan hệ đã cấu hình cascade).

    Dọn kèm dấu vết trong tổ chuyên môn (bài đã chia sẻ vào tổ + bình luận dưới bài) —
    2 bảng này tham chiếu FK tới lesson_projects nhưng không có cascade ORM.
    """
    from src.models.db_models import GroupLesson, GroupMessage

    db.query(GroupLesson).filter(GroupLesson.project_id == project.id).delete()
    db.query(GroupMessage).filter(GroupMessage.project_id == project.id).delete()
    db.delete(project)
    db.commit()


# ---- tổ chuyên môn (groups) ----
def _new_invite_code(db: Session) -> str:
    """Sinh mã mời 8 ký tự A-Z0-9 (secrets), thử lại nếu trùng (xác suất cực thấp)."""
    import secrets
    import string

    from src.models.db_models import Group

    alphabet = string.ascii_uppercase + string.digits
    for _ in range(20):
        code = "".join(secrets.choice(alphabet) for _ in range(8))
        if db.scalar(select(Group).where(Group.invite_code == code)) is None:
            return code
    raise RuntimeError("Không sinh được mã mời duy nhất")


def create_group(db: Session, *, name: str, description: str, subject: str, created_by: int) -> Group:
    """Tạo tổ + người tạo tự động là thành viên role to_truong."""
    from src.models.db_models import Group, GroupMember

    group = Group(
        name=name,
        description=description,
        subject=subject,
        invite_code=_new_invite_code(db),
        created_by=created_by,
    )
    db.add(group)
    db.flush()  # lấy group.id cho dòng thành viên trước khi commit chung
    db.add(GroupMember(group_id=group.id, user_id=created_by, role="to_truong"))
    db.commit()
    db.refresh(group)
    return group


def get_group(db: Session, group_id: int) -> Group | None:
    """Tổ chuyên môn theo id — None nếu không có."""
    from src.models.db_models import Group

    return db.get(Group, group_id)


def get_group_by_invite_code(db: Session, code: str) -> Group | None:
    """Tổ theo mã mời (chuẩn hóa hoa/khoảng trắng) — None nếu mã sai."""
    from src.models.db_models import Group

    return db.scalar(select(Group).where(Group.invite_code == code.strip().upper()))


def regenerate_invite_code(db: Session, group: Group) -> None:
    """Cấp mã mời mới cho tổ — mã cũ hết hiệu lực ngay."""
    group.invite_code = _new_invite_code(db)
    db.commit()
    db.refresh(group)


def list_groups_for_user(db: Session, user_id: int) -> list[tuple]:
    """[(group, role, status)] các tổ user tham gia/đang chờ duyệt, mới vào trước.

    status: active (thành viên chính thức) | pending (đã nhập mã, chờ tổ trưởng duyệt).
    """
    from src.models.db_models import Group, GroupMember

    rows = db.execute(
        select(Group, GroupMember.role, GroupMember.status)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == user_id)
        .order_by(GroupMember.joined_at.desc())
    ).all()
    return [(g, role, st) for g, role, st in rows]


def get_member(db: Session, group_id: int, user_id: int) -> GroupMember | None:
    """Dòng thành viên (kiểm quyền) — None nếu user không ở trong tổ."""
    from src.models.db_models import GroupMember

    return db.scalar(select(GroupMember).where(GroupMember.group_id == group_id, GroupMember.user_id == user_id))


def add_member(db: Session, group_id: int, user_id: int, role: str = "gv_moi", status: str = "active") -> GroupMember:
    """Thêm user vào tổ với vai trò/tình trạng cho trước (mặc định gv_moi/active)."""
    from src.models.db_models import GroupMember

    member = GroupMember(group_id=group_id, user_id=user_id, role=role, status=status)
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def list_members(db: Session, group_id: int) -> list[tuple]:
    """[(member, user)] thành viên CHÍNH THỨC (active) — tổ trưởng trước, rồi theo ngày vào.

    Người mới nhập mã đang chờ duyệt (pending) KHÔNG nằm ở đây — xem list_pending_members.
    """
    from src.models.db_models import GroupMember

    rows = db.execute(
        select(GroupMember, User)
        .join(User, User.id == GroupMember.user_id)
        .where(GroupMember.group_id == group_id, GroupMember.status == "active")
        .order_by(GroupMember.role != "to_truong", GroupMember.joined_at)
    ).all()
    return [(m, u) for m, u in rows]


def list_pending_members(db: Session, group_id: int) -> list[tuple]:
    """[(member, user)] người đã nhập mã mời đang CHỜ tổ trưởng duyệt — cũ nhất trước."""
    from src.models.db_models import GroupMember

    rows = db.execute(
        select(GroupMember, User)
        .join(User, User.id == GroupMember.user_id)
        .where(GroupMember.group_id == group_id, GroupMember.status == "pending")
        .order_by(GroupMember.joined_at)
    ).all()
    return [(m, u) for m, u in rows]


def approve_member(db: Session, member: GroupMember) -> GroupMember:
    """Tổ trưởng duyệt: pending -> active (thành viên chính thức, tính lại joined_at)."""
    from datetime import UTC, datetime

    member.status = "active"
    # Naive UTC khớp created_at/joined_at ở mọi nơi (xem db_models._now).
    member.joined_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()
    db.refresh(member)
    return member


def update_member_role(db: Session, member: GroupMember, role: str) -> GroupMember:
    """Đổi vai trò 1 thành viên (to_truong/gv...)."""
    member.role = role
    db.commit()
    db.refresh(member)
    return member


def remove_member(db: Session, member: GroupMember) -> None:
    """Loại 1 thành viên khỏi tổ."""
    db.delete(member)
    db.commit()


def count_to_truong(db: Session, group_id: int) -> int:
    """Số tổ trưởng của tổ (chặn hạ vai trò tổ trưởng cuối cùng)."""
    from src.models.db_models import GroupMember

    return (
        db.scalar(
            select(func.count(GroupMember.id)).where(GroupMember.group_id == group_id, GroupMember.role == "to_truong")
        )
        or 0
    )


def group_stats(db: Session, group_ids: list[int]) -> dict[int, dict]:
    """{group_id: {members, pending, lessons}} — gom query cho trang danh sách tổ.

    members = thành viên chính thức (active); pending = số yêu cầu chờ tổ trưởng duyệt.
    """
    from src.models.db_models import GroupLesson, GroupMember

    out = {gid: {"members": 0, "pending": 0, "lessons": 0} for gid in group_ids}
    if not group_ids:
        return out
    for gid, st, n in db.execute(
        select(GroupMember.group_id, GroupMember.status, func.count(GroupMember.id))
        .where(GroupMember.group_id.in_(group_ids))
        .group_by(GroupMember.group_id, GroupMember.status)
    ).all():
        out[gid]["pending" if st == "pending" else "members"] = n
    for gid, n in db.execute(
        select(GroupLesson.group_id, func.count(GroupLesson.id))
        .where(GroupLesson.group_id.in_(group_ids))
        .group_by(GroupLesson.group_id)
    ).all():
        out[gid]["lessons"] = n
    return out


def share_lesson_to_group(
    db: Session, *, group_id: int, project_id: int, shared_by: int, note: str = ""
) -> GroupLesson:
    """Chia sẻ 1 giáo án vào tổ (live-view, không snapshot)."""
    from src.models.db_models import GroupLesson

    row = GroupLesson(group_id=group_id, project_id=project_id, shared_by=shared_by, note=note)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_group_lesson(db: Session, group_id: int, project_id: int) -> GroupLesson | None:
    """Bản ghi 1 giáo án đã chia sẻ trong tổ — None nếu không có."""
    from src.models.db_models import GroupLesson

    return db.scalar(select(GroupLesson).where(GroupLesson.group_id == group_id, GroupLesson.project_id == project_id))


def list_group_lessons(db: Session, group_id: int) -> list[tuple]:
    """[(group_lesson, project, user_chia_sẻ)] — bài ghim trước, rồi mới nhất trước."""
    from src.models.db_models import GroupLesson

    rows = db.execute(
        select(GroupLesson, LessonProject, User)
        .join(LessonProject, LessonProject.id == GroupLesson.project_id)
        .join(User, User.id == GroupLesson.shared_by)
        .where(GroupLesson.group_id == group_id)
        .order_by(GroupLesson.pinned.desc(), GroupLesson.created_at.desc())
    ).all()
    return [(gl, p, u) for gl, p, u in rows]


def remove_group_lesson(db: Session, row: GroupLesson) -> None:
    """Gỡ giáo án khỏi tổ + dọn kèm bình luận dưới bài (không cascade ORM)."""
    from src.models.db_models import GroupMessage

    # Bình luận dưới bài chỉ có nghĩa trong ngữ cảnh bài còn trong tổ -> dọn kèm.
    db.query(GroupMessage).filter(
        GroupMessage.group_id == row.group_id, GroupMessage.project_id == row.project_id
    ).delete()
    db.delete(row)
    db.commit()


def lesson_in_user_groups(db: Session, project_id: int, user_id: int) -> bool:
    """Project có nằm trong tổ nào user là thành viên không (mở quyền đọc theo tổ)."""
    from src.models.db_models import GroupLesson, GroupMember

    return (
        db.scalar(
            select(GroupLesson.id)
            .join(GroupMember, GroupMember.group_id == GroupLesson.group_id)
            .where(
                GroupLesson.project_id == project_id,
                GroupMember.user_id == user_id,
            )
            .limit(1)
        )
        is not None
    )


def list_group_messages(
    db: Session,
    group_id: int,
    *,
    after_id: int = 0,
    project_id: int | None = None,
    limit: int = 50,
) -> list[tuple]:
    """[(message, user)] tin nhắn tổ (project_id=None) / bình luận 1 bài, cũ -> mới.

    after_id > 0: chỉ trả tin MỚI HƠN id đó (FE polling nối thêm, không tải lại cả list).
    Không after_id: trả ``limit`` tin gần nhất (vẫn xếp cũ -> mới để render).
    """
    from src.models.db_models import GroupMessage

    stmt = (
        select(GroupMessage, User).join(User, User.id == GroupMessage.user_id).where(GroupMessage.group_id == group_id)
    )
    stmt = (
        stmt.where(GroupMessage.project_id == project_id)
        if project_id is not None
        else stmt.where(GroupMessage.project_id.is_(None))
    )
    limit = max(1, min(limit, 200))
    if after_id > 0:
        rows = db.execute(stmt.where(GroupMessage.id > after_id).order_by(GroupMessage.id).limit(limit)).all()
    else:
        # Lấy `limit` tin MỚI NHẤT rồi đảo lại cho đúng chiều hiển thị.
        rows = db.execute(stmt.order_by(GroupMessage.id.desc()).limit(limit)).all()
        rows = list(reversed(rows))
    return [(m, u) for m, u in rows]


def post_group_message(
    db: Session, *, group_id: int, user_id: int, content: str, project_id: int | None
) -> GroupMessage:
    """Đăng tin nhắn tổ (project_id=None) hoặc bình luận dưới 1 bài."""
    from src.models.db_models import GroupMessage

    msg = GroupMessage(group_id=group_id, user_id=user_id, content=content, project_id=project_id)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


# ---- documents ----
def add_document(
    db: Session,
    project_id: int,
    owner_id: int,
    filename: str,
    content: str,
) -> Document:
    """Lưu 1 tài liệu nguồn (đã trích text) kèm content_hash để dedup."""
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
    """Tài liệu nguồn của 1 project."""
    return list(db.scalars(select(Document).where(Document.project_id == project_id)))


def set_documents_status(db: Session, documents: list[Document], status: str, *, set_hash: bool = False) -> None:
    """Cập nhật status nạp kho cho nhiều tài liệu (embedded/failed). ``set_hash`` ghi lại
    content_hash hiện tại (đánh dấu nội dung này đã được embed) — dùng khi nạp thành công."""
    for doc in documents:
        doc.status = status
        if set_hash:
            doc.content_hash = content_hash(doc.content)
    db.commit()


# ---- drafts ----
def get_draft(db: Session, project_id: int) -> Draft | None:
    """Bản nháp giáo án của project (1-1) — None nếu chưa sinh."""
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
    """Tạo hoặc cập nhật bản nháp của project (idempotent theo project_id)."""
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
