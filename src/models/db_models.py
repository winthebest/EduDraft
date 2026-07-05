"""SQLAlchemy ORM models — 4 bảng tối thiểu cho MVP (mục 8.3)."""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    # Naive UTC (bỏ tzinfo): cột DateTime không lưu timezone, và metrics/quota so sánh ở
    # naive UTC (xem metrics._utc_now_naive). Trả tz-aware sẽ lệch khi lọc cửa sổ thời gian
    # trên SQLite (so chuỗi "...+00:00"). Thống nhất naive UTC ở MỌI nơi ghi created_at/updated_at.
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    demo_token: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # Phân quyền: "user" (mặc định) hoặc "admin". is_active=False -> tài khoản bị khóa.
    role: Mapped[str] = mapped_column(String(20), default="user", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    projects: Mapped[list[LessonProject]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class LessonProject(Base):
    __tablename__ = "lesson_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(500))
    subject: Mapped[str] = mapped_column(String(100), default="chemistry")
    grade_level: Mapped[int] = mapped_column(Integer, default=10)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=45)
    unit_topic: Mapped[str] = mapped_column(String(500), default="")
    textbook_series: Mapped[str] = mapped_column(String(20), default="KNTT")
    lesson_name: Mapped[str] = mapped_column(String(500), default="")
    num_periods: Mapped[int] = mapped_column(Integer, default=1)
    template_id: Mapped[str] = mapped_column(String(50), default="cv5512")
    objectives: Mapped[list] = mapped_column(JSON, default=list)
    key_concepts: Mapped[list] = mapped_column(JSON, default=list)
    lesson_type: Mapped[str] = mapped_column(String(50), default="ly_thuyet")
    student_level: Mapped[str] = mapped_column(String(50), default="mixed")
    classroom_context: Mapped[dict] = mapped_column(JSON, default=dict)
    available_materials: Mapped[list] = mapped_column(JSON, default=list)
    safety_constraints: Mapped[str] = mapped_column(Text, default="")
    output_options: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft|reviewed|exported
    # Vị trí trong flow tạo giáo án theo giai đoạn (FLOW_TAO_GIAO_AN_PLAN.md). Tách khỏi
    # status (vòng đời xuất bản). info -> skeleton -> proposed -> configured -> generated
    # -> synced -> checked -> exported.
    stage: Mapped[str] = mapped_column(String(20), default="info")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    owner: Mapped[User] = relationship(back_populates="projects")
    documents: Mapped[list[Document]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    drafts: Mapped[list[Draft]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("lesson_projects.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(500), default="pasted.txt")
    content: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    # Trạng thái nạp kho RAG: uploaded (mới lưu, chưa embed) / embedded (đã vào vector store)
    # / failed (nạp lỗi). content_hash = sha256 nội dung lúc embed -> phát hiện nội dung đổi.
    status: Mapped[str] = mapped_column(String(20), default="uploaded")
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    project: Mapped[LessonProject] = relationship(back_populates="documents")


class LessonShare(Base):
    """Chia sẻ 1 giáo án cho user khác xem (role hiện hỗ trợ 'viewer' = chỉ xem)."""

    __tablename__ = "lesson_shares"
    __table_args__ = (
        UniqueConstraint("project_id", "shared_with_user_id", name="uq_share_project_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("lesson_projects.id"), index=True
    )
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    shared_with_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(20), default="viewer")  # viewer | editor
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class UsageEvent(Base):
    """1 lượt gọi LLM: token/độ trễ/chi phí ước tính, quy về user -> đo usage & cost."""

    __tablename__ = "usage_events"
    # Aggregation usage/quota theo user thường lọc user_id + cửa sổ created_at (tháng).
    # Index gộp giúp gom số liệu cho user của TRANG hiện tại mà không quét toàn bảng.
    __table_args__ = (
        Index("ix_usage_events_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(40), default="llm")  # operation
    provider: Mapped[str] = mapped_column(String(40), default="", index=True)
    model: Mapped[str] = mapped_column(String(80), default="", index=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    tokens_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    used_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    ok: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    error_type: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, index=True)


class AdminAuditLog(Base):
    """Nhật ký thao tác quản trị (cấp/bỏ admin, khóa/mở, xóa…) — mục 11/14.3."""

    __tablename__ = "admin_audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(60), index=True)
    target_type: Mapped[str] = mapped_column(String(30), default="")
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    before_data: Mapped[dict] = mapped_column(JSON, default=dict)
    after_data: Mapped[dict] = mapped_column(JSON, default=dict)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, index=True)


class UserQuota(Base):
    """Hạn mức tháng RIÊNG của 1 user (override mặc định env). NULL = không giới hạn chiều đó.

    Chỉ giữ override khác mặc định; user không có dòng -> dùng quota_default_* trong config.
    """

    __tablename__ = "user_quotas"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), unique=True, index=True
    )
    monthly_cost_limit: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_token_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    monthly_lesson_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class SupportMessage(Base):
    """Tin nhắn Hỗ trợ + Góp ý người dùng gửi về cho admin xem (kind phân biệt 2 loại).

    Góp ý ẩn danh -> user_id=None & email='' (không gắn danh tính theo lựa chọn của user).
    Yêu cầu hỗ trợ luôn gắn user_id + email để admin phản hồi.
    """

    __tablename__ = "support_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), default="support", index=True)  # support|feedback
    category: Mapped[str] = mapped_column(String(40), default="")  # loại góp ý (idea/issue/...)
    email: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="new", index=True)  # new|read
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, index=True)
    # Admin trả lời: nội dung + thời điểm; reply_seen=False -> user chưa xem (bật chuông).
    reply: Mapped[str] = mapped_column(Text, default="")
    replied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reply_seen: Mapped[bool] = mapped_column(Boolean, default=False)


class Group(Base):
    """Tổ chuyên môn — nhóm GV cùng trường/bộ môn chia sẻ giáo án nội bộ, vào bằng mã mời."""

    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    subject: Mapped[str] = mapped_column(String(100), default="chemistry")
    invite_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class GroupMember(Base):
    """Thành viên tổ. role: to_truong | gv_lau_nam | gv_moi — quyền quản trị chỉ tổ trưởng.

    status: active = thành viên chính thức; pending = đã nhập mã mời, đang CHỜ tổ trưởng
    duyệt (chưa vào được nội dung tổ). Chỉ khi tổ trưởng duyệt mới chuyển sang active.
    """

    __tablename__ = "group_members"
    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_member"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="gv_moi")
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class GroupLesson(Base):
    """Giáo án chia sẻ vào tổ (live-view, không snapshot). status: shared | approved."""

    __tablename__ = "group_lessons"
    __table_args__ = (
        UniqueConstraint("group_id", "project_id", name="uq_group_lesson"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("lesson_projects.id"), index=True)
    shared_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="shared")
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class GroupMessage(Base):
    """Tin nhắn trong tổ. project_id NULL = kênh thảo luận chung; có giá trị = bình luận
    dưới giáo án đó. Đọc kiểu polling (after_id), không realtime."""

    __tablename__ = "group_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("lesson_projects.id"), nullable=True, index=True
    )
    content: Mapped[str] = mapped_column(Text, default="")  # max 2000 validate ở schema
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, index=True)


class Draft(Base):
    __tablename__ = "drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("lesson_projects.id"), unique=True, index=True
    )
    content_json: Mapped[dict] = mapped_column(JSON, default=dict)
    checklist_json: Mapped[list] = mapped_column(JSON, default=list)
    source_chunks_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    project: Mapped[LessonProject] = relationship(back_populates="drafts")
