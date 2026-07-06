"""Pydantic schemas — hợp đồng API cố định giữa frontend và backend (mục 9).

Schema lesson draft khớp mục 10 và field names trong tests/fixtures/sample_data/.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=255)
    display_name: str = Field("", max_length=255)

    @field_validator("display_name")
    @classmethod
    def _name_length(cls, v: str) -> str:
        # Có nhập tên thì phải > 3 ký tự; để trống -> backend tự lấy phần trước @ của email.
        v = v.strip()
        if v and len(v) <= 3:
            raise ValueError("Họ và tên phải nhiều hơn 3 ký tự.")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=255)
    new_password: str = Field(..., min_length=6, max_length=255)


class ForgotPasswordRequest(BaseModel):
    """Quên mật khẩu: tự đặt lại mật khẩu NGAY, KHÔNG xác minh danh tính.

    CẢNH BÁO BẢO MẬT: không có bước xác minh (email/OTP) -> bất kỳ ai biết email đều
    đổi được mật khẩu của tài khoản đó (account takeover). Chấp nhận theo yêu cầu cho
    bản demo/nội bộ; production thật nên chuyển sang xác minh qua email/OTP.
    """

    email: str = Field(..., min_length=3, max_length=255)
    new_password: str = Field(..., min_length=8, max_length=255)


class UpdateProfileRequest(BaseModel):
    """Cập nhật hồ sơ — hiện chỉ đổi họ và tên hiển thị."""

    display_name: str = Field(..., min_length=1, max_length=255)

    @field_validator("display_name")
    @classmethod
    def _name_min_length(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Họ và tên quá ngắn — vui lòng nhập ít nhất 2 ký tự.")
        return v


class GoogleLoginRequest(BaseModel):
    """ID token (JWT) trả về từ Google Identity Services ở phía client."""

    credential: str = Field(..., min_length=10)


class DemoLoginRequest(BaseModel):
    """Nút 'dùng thử nhanh' ở màn đăng nhập: tạo acc MỚI + đăng nhập luôn.

    kind='user' -> giáo viên thường (workspace riêng); kind='admin' -> admin phụ
    (admin_viewer, chỉ xem). Mỗi click 1 acc để khách demo không giẫm dữ liệu nhau.
    """

    kind: Literal["user", "admin"] = "user"


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str
    role: str = "user"


class AuthResponse(BaseModel):
    user: UserOut


class UserAdminOut(BaseModel):
    """Thông tin user cho trang quản trị (kèm số bài học sở hữu)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: str
    is_active: bool
    created_at: datetime
    project_count: int = 0
    projects_today: int = 0
    tokens_total: int = 0
    cost_month_usd: float = 0.0
    # Tình trạng hạn mức tháng (GĐ5): normal/warning/danger/exceeded + % chiều cao nhất.
    quota_state: str = "normal"
    quota_pct: float = 0.0


class UserAdminPage(BaseModel):
    """1 trang danh sách user cho admin (lọc + phân trang phía server)."""

    total: int
    page: int
    page_size: int
    items: list[UserAdminOut] = []


class UserAdminUpdate(BaseModel):
    """Admin đổi vai trò / khóa-mở tài khoản. Trường None = không đổi."""

    # admin_viewer = "admin phụ" chỉ xem (không thực hiện thao tác quản trị).
    role: Literal["user", "admin", "admin_viewer"] | None = None
    is_active: bool | None = None


class QuotaUpdate(BaseModel):
    """Admin đặt hạn mức RIÊNG cho user (override mặc định). 0/None = không giới hạn chiều đó."""

    monthly_cost_limit: float | None = Field(default=None, ge=0)
    monthly_token_limit: int | None = Field(default=None, ge=0)
    monthly_lesson_limit: int | None = Field(default=None, ge=0)
    enabled: bool | None = None


class QuotaStatusOut(BaseModel):
    """Tình trạng hạn mức tháng của 1 user (xem + nền cho cảnh báo)."""

    limits: dict
    usage: dict
    pct: dict
    worst_dim: str = "cost"
    worst_pct: float = 0.0
    state: str = "normal"
    has_override: bool = False
    enforced: bool = False


class SupportMessageCreate(BaseModel):
    """Người dùng gửi yêu cầu hỗ trợ (trang Hỗ trợ)."""

    email: str = Field("", max_length=255)
    message: str = Field(..., min_length=1, max_length=4000)


class FeedbackCreate(BaseModel):
    """Người dùng gửi góp ý (trang Gửi góp ý). anonymous -> không gắn email/danh tính."""

    email: str = Field("", max_length=255)
    anonymous: bool = False
    category: str = Field("other", max_length=40)
    content: str = Field(..., min_length=1, max_length=1000)


class MessageRow(BaseModel):
    """1 tin Hỗ trợ/Góp ý trong trang quản trị."""

    id: int
    kind: str
    category: str = ""
    email: str = ""
    content: str
    status: str
    user_id: int | None = None
    user_email: str = ""
    created_at: datetime
    reply: str = ""
    replied_at: datetime | None = None


class MessageCounts(BaseModel):
    """Số lượng tin theo loại + chưa đọc, cho tab quản trị."""

    all: int = 0
    support: int = 0
    feedback: int = 0
    unread: int = 0
    unread_support: int = 0
    unread_feedback: int = 0
    archived: int = 0


class MessagePage(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[MessageRow] = []
    counts: MessageCounts = MessageCounts()


class MessageStatusUpdate(BaseModel):
    # new = chưa đọc, read = đã đọc, archived = đã giải quyết (lưu Kho).
    status: Literal["new", "read", "archived"]


class MessageReplyRequest(BaseModel):
    """Admin gửi phản hồi cho 1 tin Hỗ trợ/Góp ý."""

    reply: str = Field(..., min_length=1, max_length=5000)

    @field_validator("reply")
    @classmethod
    def _reply_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nội dung phản hồi không được để trống.")
        return v


class NotificationRow(BaseModel):
    """1 phản hồi của admin hiển thị trong chuông thông báo của user."""

    id: int
    kind: str
    category: str = ""
    content: str  # nội dung user đã gửi
    reply: str  # phản hồi của admin
    replied_at: datetime | None = None
    reply_seen: bool = False


class NotificationList(BaseModel):
    items: list[NotificationRow] = []
    unread: int = 0


class MyMessageRow(BaseModel):
    """1 tin Hỗ trợ/Góp ý của chính user (kèm phản hồi admin nếu có) — hiển thị ở Trang chủ."""

    id: int
    kind: str
    category: str = ""
    content: str
    status: str
    created_at: datetime
    reply: str = ""
    replied_at: datetime | None = None


class AdminProjectOut(BaseModel):
    """1 giáo án trong trang tổng quan nội dung của admin."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    status: str
    grade_level: int
    unit_topic: str
    material_count: int = 0
    updated_at: datetime


class AdminUserContent(BaseModel):
    """1 user kèm danh sách giáo án + tổng học liệu (accordion ở Trang chủ admin)."""

    id: int
    email: str
    display_name: str
    role: str
    is_active: bool
    project_count: int = 0
    material_count: int = 0
    projects: list[AdminProjectOut] = []


class UsageEventRow(BaseModel):
    """1 lượt gọi LLM trong bảng chi tiết (trang Sử dụng AI / Lỗi & độ trễ)."""

    id: int
    created_at: datetime
    request_id: str = ""
    user_id: int | None = None
    user_email: str = ""
    project_id: int | None = None
    kind: str = ""
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    tokens_estimated: bool = False
    latency_ms: int = 0
    cost_usd: float = 0.0
    used_mock: bool = False
    ok: bool = True
    error_type: str = ""


class UsageEventsPage(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[UsageEventRow] = []


class AdminLessonRow(BaseModel):
    """1 dòng trong bảng Giáo án của admin (mọi user, phẳng)."""

    id: int
    title: str
    owner_id: int
    owner_name: str
    owner_email: str
    grade_level: int
    unit_topic: str
    status: str
    material_count: int = 0
    created_at: datetime
    updated_at: datetime


class AdminResourceRow(BaseModel):
    """1 học liệu (tài liệu nguồn đã upload) trong trang Học liệu của admin."""

    id: int
    filename: str
    owner_email: str = ""
    project_id: int | None = None
    project_title: str = ""
    size_bytes: int = 0
    status: str = ""
    created_at: datetime


class AuditLogRow(BaseModel):
    """1 dòng nhật ký quản trị."""

    id: int
    created_at: datetime
    actor_user_id: int | None = None
    actor_email: str = ""
    action: str
    target_type: str = ""
    target_id: int | None = None
    before_data: dict = {}
    after_data: dict = {}
    success: bool = True


class AuditLogPage(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AuditLogRow] = []


class UserDetailOut(BaseModel):
    """Chi tiết 1 user cho trang điều tra (mục 5)."""

    user: UserAdminOut
    last_active: datetime | None = None
    quota: QuotaStatusOut | None = None
    lessons: list[AdminLessonRow] = []
    events: list[UsageEventRow] = []
    audit: list[AuditLogRow] = []


# --------------------------------------------------------------------------- #
# Project
# --------------------------------------------------------------------------- #

LessonType = Literal["ly_thuyet", "luyen_tap", "thuc_hanh", "on_tap"]
StudentLevel = Literal["basic", "mixed", "advanced"]
ProjectStatus = Literal["draft", "reviewed", "exported"]
# Vị trí trong flow tạo giáo án theo giai đoạn (FLOW_TAO_GIAO_AN_PLAN.md §2).
Stage = Literal["info", "skeleton", "proposed", "configured", "generated", "synced", "checked", "exported"]
# Thứ tự các stage — dùng để validate chuyển stage (chỉ tiến 1 bước, cho phép lùi).
STAGE_ORDER: tuple[str, ...] = (
    "info",
    "skeleton",
    "proposed",
    "configured",
    "generated",
    "synced",
    "checked",
    "exported",
)
# FR-01: bộ sách giáo khoa — Kết nối tri thức / Chân trời sáng tạo / Cánh diều
TextbookSeries = Literal["KNTT", "CTST", "CanhDieu"]


class ClassroomContext(BaseModel):
    """Bối cảnh lớp học. Cho phép field mở rộng để linh hoạt."""

    model_config = ConfigDict(extra="allow")

    class_size: int | None = None
    equipment: list[str] = Field(default_factory=list)
    chemicals_available: list[str] = Field(default_factory=list)
    safety_constraints: str = ""
    notes: str = ""


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    subject: str = "chemistry"

    @field_validator("title")
    @classmethod
    def _title_min_length(cls, v: str) -> str:
        # Đếm sau khi strip để không lách bằng khoảng trắng; tên bài cần ≥10 ký tự.
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Tên bài học quá ngắn — vui lòng nhập ít nhất 10 ký tự.")
        return v

    grade_level: int = Field(default=10, ge=1, le=12)
    duration_minutes: int = Field(default=45, ge=5, le=180)
    unit_topic: str = ""
    textbook_series: TextbookSeries = "KNTT"
    lesson_name: str = ""
    num_periods: int = Field(default=1, ge=1, le=20)
    template_id: str = "cv5512"
    objectives: list[str] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list)
    lesson_type: LessonType = "ly_thuyet"
    student_level: StudentLevel = "mixed"
    classroom_context: ClassroomContext = Field(default_factory=ClassroomContext)
    available_materials: list[str] = Field(default_factory=list)
    safety_constraints: str = ""
    output_options: list[str] = Field(default_factory=lambda: ["lesson_plan", "worksheet", "quick_quiz", "answer_key"])


class ProjectUpdate(BaseModel):
    """Mọi field optional — PUT cập nhật từng phần."""

    title: str | None = None
    subject: str | None = None
    grade_level: int | None = Field(default=None, ge=1, le=12)
    duration_minutes: int | None = Field(default=None, ge=5, le=180)
    unit_topic: str | None = None
    textbook_series: TextbookSeries | None = None
    lesson_name: str | None = None
    num_periods: int | None = Field(default=None, ge=1, le=20)
    template_id: str | None = None
    objectives: list[str] | None = None
    key_concepts: list[str] | None = None
    lesson_type: LessonType | None = None
    student_level: StudentLevel | None = None
    classroom_context: ClassroomContext | None = None
    available_materials: list[str] | None = None
    safety_constraints: str | None = None
    output_options: list[str] | None = None
    status: ProjectStatus | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    title: str
    subject: str
    grade_level: int
    duration_minutes: int
    unit_topic: str
    textbook_series: str = "KNTT"
    lesson_name: str = ""
    num_periods: int = 1
    template_id: str = "cv5512"
    objectives: list[str]
    key_concepts: list[str]
    lesson_type: str
    student_level: str
    classroom_context: dict[str, Any]
    available_materials: list[str]
    safety_constraints: str
    output_options: list[str]
    status: str
    stage: str = "info"
    has_draft: bool = False
    # Quyền của người đang xem với giáo án này: owner (sở hữu) | viewer (được chia sẻ, chỉ xem).
    access: str = "owner"
    owner_name: str = ""
    created_at: datetime
    updated_at: datetime


class ShareCreate(BaseModel):
    """Owner chia sẻ giáo án cho 1 email."""

    email: str = Field(..., min_length=3, max_length=255)
    role: Literal["viewer", "editor"] = "viewer"


class ShareRow(BaseModel):
    """1 người được chia sẻ (hiển thị ở hộp thoại quản lý chia sẻ)."""

    id: int
    user_id: int
    email: str
    display_name: str = ""
    role: str
    created_at: datetime


# --------------------------------------------------------------------------- #
# Tổ chuyên môn (groups) — chia sẻ giáo án nội bộ tổ, vào bằng mã mời
# --------------------------------------------------------------------------- #

GroupRole = Literal["to_truong", "gv_lau_nam", "gv_moi"]


class GroupCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="", max_length=2000)
    subject: str = Field(default="chemistry", max_length=100)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Tên tổ quá ngắn.")
        return v


class GroupJoin(BaseModel):
    invite_code: str = Field(..., min_length=4, max_length=12)


class GroupOut(BaseModel):
    """1 tổ trong danh sách 'tổ của tôi' (kèm vai trò mình + số liệu)."""

    id: int
    name: str
    description: str = ""
    subject: str = "chemistry"
    my_role: str
    my_status: str = "active"  # active = đã vào tổ; pending = đang chờ tổ trưởng duyệt
    member_count: int = 0
    pending_count: int = 0  # số yêu cầu chờ duyệt (hiển thị cho tổ trưởng)
    lesson_count: int = 0
    created_at: datetime


class GroupMemberRow(BaseModel):
    user_id: int
    email: str
    display_name: str = ""
    role: str
    joined_at: datetime


class GroupLessonRow(BaseModel):
    """1 giáo án đã chia sẻ vào tổ (card ở tab Giáo án)."""

    project_id: int
    title: str
    grade_level: int = 10
    lesson_type: str = ""
    shared_by: int
    shared_by_name: str = ""
    shared_by_role: str = ""  # vai trò trong tổ của người chia sẻ (badge)
    note: str = ""
    status: str = "shared"  # shared | approved
    pinned: bool = False
    created_at: datetime


class GroupDetailOut(BaseModel):
    """Chi tiết tổ: thông tin + thành viên + giáo án (cần là thành viên)."""

    id: int
    name: str
    description: str = ""
    subject: str = "chemistry"
    invite_code: str
    my_role: str
    created_at: datetime
    members: list[GroupMemberRow] = Field(default_factory=list)
    # Yêu cầu tham gia chờ duyệt — chỉ điền cho tổ trưởng (rỗng với thành viên thường).
    pending_members: list[GroupMemberRow] = Field(default_factory=list)
    lessons: list[GroupLessonRow] = Field(default_factory=list)


class MemberRoleUpdate(BaseModel):
    role: GroupRole


class GroupLessonShare(BaseModel):
    project_id: int
    note: str = Field(default="", max_length=2000)


class GroupMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    project_id: int | None = None

    @field_validator("content")
    @classmethod
    def _strip_content(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nội dung tin nhắn trống.")
        return v


class GroupMessageRow(BaseModel):
    id: int
    user_id: int
    display_name: str = ""
    content: str
    project_id: int | None = None
    created_at: datetime


# --------------------------------------------------------------------------- #
# Lesson template (FR-16 — thư viện khung giáo án CV 5512)
# --------------------------------------------------------------------------- #


class LessonTemplate(BaseModel):
    """Khung giáo án (CV 5512 hoặc template trường).

    - ``sections``: danh sách khóa mục bắt buộc — FR-03 ép output bám theo.
    - ``section_schema``: cấu trúc đầy đủ (mục tiêu 3 phần, 4 hoạt động a/b/c/d).
    - ``exemplar``: 1 giáo án mẫu hoàn chỉnh dùng làm few-shot cho FR-03 (có thể None).
    """

    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    description: str = ""
    sections: list[str] = Field(default_factory=list)
    section_schema: dict[str, Any] | None = None
    exemplar: dict[str, Any] | list[Any] | None = None


# --------------------------------------------------------------------------- #
# Document / RAG-lite
# --------------------------------------------------------------------------- #


class DocumentCreate(BaseModel):
    filename: str = "pasted.txt"
    content: str = Field(..., min_length=1)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    filename: str
    content: str
    status: str = "uploaded"  # uploaded | embedded | failed (nạp kho RAG)
    created_at: datetime


class IngestOut(BaseModel):
    """Kết quả nạp tài liệu của project vào kho RAG (POST .../documents/ingest)."""

    project_id: int
    document_count: int
    chunk_count: int
    status: str  # embedded khi thành công, failed khi lỗi


class ContentCheck(BaseModel):
    """Kết quả LLM kiểm nội dung PDF sau OCR: có phải Hóa học + nhận diện là bài nào.

    Minh bạch để GV tự soi (không phải cổng chặn cứng). `degraded=True` khi LLM lỗi/tắt và
    verdict lấy từ keyword/regex — FE hiện dạng "chưa chắc".
    """

    is_chemistry: bool = True
    confidence: str = "medium"  # high | medium | low
    detected_lesson: str = ""  # "Bài N: <tên>" nếu nhận ra, "" nếu không rõ
    reason: str = ""
    degraded: bool = False


class PdfExtractOut(BaseModel):
    """FR-02 — kết quả trích text PDF (chưa lưu; giáo viên rà rồi mới lưu nguồn)."""

    filename: str
    text: str
    num_pages: int
    low_confidence: bool
    used_ocr: bool = False
    content_check: ContentCheck | None = None


class SourceChunk(BaseModel):
    doc_id: int | None = None
    filename: str = ""
    heading: str = ""
    text: str = ""
    score: float = 0.0


# --------------------------------------------------------------------------- #
# Lesson draft (schema merge — mục 10)
# --------------------------------------------------------------------------- #


class PracticeLevels(BaseModel):
    """Phân cấp bài tập 3 mức cho hoạt động Luyện tập (phân hóa theo trình độ HS)."""

    model_config = ConfigDict(extra="allow")

    ho_tro: str = ""  # Mức hỗ trợ: câu hỏi cơ bản, có gợi ý, bảng điền khuyết, ví dụ mẫu
    dat_yeu_cau: str = ""  # Mức đạt yêu cầu: bài tập chuẩn phần lớn HS cần hoàn thành
    mo_rong: str = ""  # Mức mở rộng/thử thách: giải thích sâu, liên hệ, xử lý tình huống mới


class ProcedureStep(BaseModel):
    """1 hoạt động theo CV 5512: giữ phase + thời lượng, kèm 4 mục a/b/c/d.

    ``extra="allow"`` để draft shape cũ (teacher_activity/student_activity) không
    vỡ khi đọc lại từ DB.
    """

    model_config = ConfigDict(extra="allow")

    phase: str = ""
    phase_id: str = ""  # id ổn định để proposals/selections/materials khớp HĐ
    duration_minutes: int = 0
    muc_tieu: str = ""  # a) Mục tiêu
    noi_dung: str = ""  # b) Nội dung
    san_pham: str = ""  # c) Sản phẩm
    to_chuc_thuc_hien: str = ""  # d) Tổ chức thực hiện
    phieu_hoc_tap: list[str] = Field(default_factory=list)  # Phiếu học tập của HĐ (nếu có)
    # Phân cấp 3 mức cho hoạt động Luyện tập (rỗng ở hoạt động khác).
    phan_cap: PracticeLevels = Field(default_factory=PracticeLevels)

    @field_validator("phan_cap", mode="before")
    @classmethod
    def _coerce_phan_cap(cls, v: Any) -> Any:
        """LLM hay trả phan_cap='' (chuỗi rỗng) cho HĐ không có phân cấp -> coi như rỗng."""
        return v if isinstance(v, dict) else {}


class LessonObjectives(BaseModel):
    """Mục tiêu CV 5512 — tách 3 phần (kiến thức / năng lực / phẩm chất)."""

    model_config = ConfigDict(extra="allow")

    kien_thuc: list[str] = Field(default_factory=list)
    nang_luc: list[str] = Field(default_factory=list)
    pham_chat: list[str] = Field(default_factory=list)


class WorksheetSection(BaseModel):
    model_config = ConfigDict(extra="allow")

    section: str = ""
    instructions: str = ""
    items: list[str] = Field(default_factory=list)


class QuizItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    question: str
    options: list[str] = Field(default_factory=list)
    type: str = "multiple_choice"


class AnswerKeyItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    answer: str = ""
    explanation: str = ""


class Differentiation(BaseModel):
    basic: str = ""
    standard: str = ""
    advanced: str = ""


# Field kiểu list trong draft. Frontend (ô trống) hoặc LLM đôi khi gửi "" thay vì [];
# pydantic v2 KHÔNG tự ép "" -> [] nên validate response ném 500 (vd draft.safety_notes="").
_DRAFT_LIST_FIELDS = (
    "key_concepts",
    "chemical_equations",
    "procedure",
    "materials",
    "safety_notes",
    "low_confidence_sections",
    "worksheet",
    "quiz",
    "answer_key",
    "slide_outline",
    "appendix",
)
# Field kiểu object; "" -> để về default (LessonObjectives / Differentiation rỗng).
_DRAFT_OBJECT_FIELDS = ("objectives", "differentiation")


class LessonDraft(BaseModel):
    """Output gộp sau khi merge 3 call. Cho phép extra để không vỡ khi LLM thêm field."""

    model_config = ConfigDict(extra="allow")

    @model_validator(mode="before")
    @classmethod
    def _coerce_empty_collections(cls, data: Any) -> Any:
        """Ép "" / None -> [] (list) hoặc {} (object) trước validate.

        Chữa cả draft CŨ đã lưu "" trong DB lẫn dữ liệu mới -> mọi response nhúng draft
        (skeleton/draft/sync...) không còn 500 vì lệch kiểu list/object.
        """
        if isinstance(data, dict):
            data = dict(data)  # không mutate dict gốc của caller
            for key in _DRAFT_LIST_FIELDS:
                if data.get(key) in ("", None):
                    data[key] = []
            for key in _DRAFT_OBJECT_FIELDS:
                if data.get(key) in ("", None):
                    data[key] = {}
        return data

    lesson_overview: str = ""
    objectives: LessonObjectives | list[str] = Field(default_factory=LessonObjectives)
    key_concepts: list[str] = Field(default_factory=list)
    chemical_equations: list[str] = Field(default_factory=list)
    procedure: list[ProcedureStep] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    safety_notes: list[str] = Field(default_factory=list)
    low_confidence_sections: list[str] = Field(default_factory=list)
    worksheet: list[WorksheetSection] = Field(default_factory=list)
    quiz: list[QuizItem] = Field(default_factory=list)
    answer_key: list[AnswerKeyItem] = Field(default_factory=list)
    slide_outline: list[str] = Field(default_factory=list)
    homework: str = ""
    differentiation: Differentiation = Field(default_factory=Differentiation)
    appendix: list[str] = Field(default_factory=list)  # Phụ lục (ghép ở Bước 8 đồng bộ)


# --------------------------------------------------------------------------- #
# Checklist
# --------------------------------------------------------------------------- #

CheckStatus = Literal["pass", "warn", "fail", "info"]


class ChecklistItem(BaseModel):
    key: str
    label: str
    status: CheckStatus
    explanation: str = ""
    evidence: str = ""
    suggestion: str = ""


# --------------------------------------------------------------------------- #
# Đánh giá chất lượng (bước Kiểm tra)
# --------------------------------------------------------------------------- #


class EvalCheck(BaseModel):
    """1 tiêu chí tất định: fail = chặn Hoàn tất; warn = chỉ nhắc."""

    id: str
    label: str
    status: CheckStatus
    message: str = ""
    evidence: str = ""
    suggestion: str = ""


class EvalAxis(BaseModel):
    """1 trục chấm mềm của LLM (1-5)."""

    id: str
    label: str
    score: float
    rationale: str = ""
    issues: list[str] = Field(default_factory=list)


class EvalSoft(BaseModel):
    overall: float | None = None
    axes: list[EvalAxis] = Field(default_factory=list)
    used_mock: bool = False


class EvalFlag(BaseModel):
    """1 chỗ 'cần rà soát' — rọi cho GV kiểm chứng, KHÔNG phán đúng/sai (advisory)."""

    id: str
    location: str = ""
    kind: str = ""  # pthh | so_lieu | an_toan | dieu_kien | kien_thuc | dap_an
    severity: str = "med"  # high | med | low
    reason: str = ""
    evidence: str = ""
    source: str = "auto"  # auto (tất định) | ai (LLM annotator)


class EvaluateResponse(BaseModel):
    project_id: int
    ready: bool
    checks: list[EvalCheck]
    soft: EvalSoft
    flags: list[EvalFlag] = Field(default_factory=list)
    # id flag -> "checked" | "dismissed" (GV đã rà). Giữ trạng thái khi tải lại + gom nhãn.
    feedback: dict[str, str] = Field(default_factory=dict)


class FlagFeedbackRequest(BaseModel):
    """GV đánh dấu 1 flag 'Cần rà soát'."""

    flag_id: str
    status: Literal["checked", "dismissed", "reset"]


class FlagFeedbackResponse(BaseModel):
    project_id: int
    flag_id: str
    status: str
    feedback: dict[str, str] = Field(default_factory=dict)


class FlagStatRow(BaseModel):
    """Tổng hợp nhãn 'Cần rà soát' theo 1 nhóm (kind hoặc source)."""

    key: str
    shown: int = 0  # số lần flag nhóm này xuất hiện
    reviewed: int = 0  # GV đã rà = checked + dismissed
    checked: int = 0
    dismissed: int = 0  # 'flag thừa'
    dismissed_rate: float | None = None  # dismissed / reviewed; None nếu chưa ai rà


class FlagStatsResponse(BaseModel):
    """'Đồng hồ' precision cho tầng rọi: nhóm nào hay bị bỏ qua = hay báo thừa."""

    total_flags: int = 0
    total_reviewed: int = 0
    by_kind: list[FlagStatRow] = Field(default_factory=list)
    by_source: list[FlagStatRow] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Draft IO
# --------------------------------------------------------------------------- #


class SlidePlanResponse(BaseModel):
    """Tool Tạo slide — slide plan + input dán-được cho AI tạo slide (Gamma/MagicSlides…)."""

    project_id: int
    slide_plan: dict[str, Any]
    markdown: str = ""  # outline dán vào chế độ Paste/Import
    prompt: str = ""  # mô tả cho chế độ Generate/Topic
    apps: list[dict[str, str]] = Field(default_factory=list)  # app gợi ý + link
    used_mock: bool = False


class SlideInputResponse(BaseModel):
    """Chỉ phần input dán-được (đọc lại từ slide plan đã lưu, không gọi LLM)."""

    project_id: int
    markdown: str = ""
    prompt: str = ""
    apps: list[dict[str, str]] = Field(default_factory=list)


class SkeletonResponse(BaseModel):
    """Bước 2 — chỉ khung giáo án (mục tiêu + thiết bị dự kiến + tiến trình), chưa học liệu."""

    project_id: int
    draft: LessonDraft
    stage: str = "skeleton"
    used_mock: bool = False
    elapsed_seconds: float = 0.0


class ProposalItem(BaseModel):
    """Bước 3 — 1 đề xuất loại học liệu cho 1 hoạt động (chưa nội dung)."""

    model_config = ConfigDict(extra="allow")

    id: str
    type: str
    label: str
    purpose: str = ""
    duration_minutes: int = 0


class ProposeMaterialsResponse(BaseModel):
    project_id: int
    # map phase_id -> danh sách đề xuất
    proposals: dict[str, list[ProposalItem]] = Field(default_factory=dict)
    stage: str = "proposed"
    used_mock: bool = False


class ReviewSkeletonResponse(BaseModel):
    """LLM gác cổng khung: ok=False kèm danh sách lý do (lạc đề / vô nghĩa / thô tục)."""

    project_id: int
    ok: bool = True
    issues: list[str] = Field(default_factory=list)


class SelectionsUpdate(BaseModel):
    """Bước 4 — GV chọn nhanh học liệu. selections: {phase_id: {proposal_id: {selected: bool,
    config?: {...}}}}. ``stage`` cho phép vừa lưu lựa chọn vừa tiến sang configured."""

    selections: dict[str, Any] = Field(default_factory=dict)
    stage: Stage | None = None


class SelectionsResponse(BaseModel):
    project_id: int
    selections: dict[str, Any] = Field(default_factory=dict)
    stage: str


class GeneratedMaterial(BaseModel):
    """Bước 6 — 1 học liệu đã sinh (bản học sinh + bản giáo viên)."""

    model_config = ConfigDict(extra="allow")

    id: str
    phase_id: str = ""
    type: str = ""
    title: str = ""
    student_view: dict[str, Any] = Field(default_factory=dict)
    teacher_view: dict[str, Any] = Field(default_factory=dict)
    approved: bool = False


class GenerateMaterialsResponse(BaseModel):
    project_id: int
    materials: list[GeneratedMaterial] = Field(default_factory=list)
    stage: str = "generated"
    used_mock: bool = False


class GenerateMaterialIn(BaseModel):
    """Streaming học liệu: sinh MỘT học liệu đã chọn (FE gọi tuần tự -> hiện dần từng card)."""

    phase_id: str
    proposal_id: str


class ApproveMaterialRequest(BaseModel):
    """Bước 7 — GV duyệt / bỏ duyệt 1 học liệu."""

    approved: bool = True


class UpdateMaterialRequest(BaseModel):
    """Bước 7 — GV sửa TAY nội dung 1 học liệu (bản HS + bản GV) ngay trên màn duyệt."""

    student_view: dict[str, Any] = Field(default_factory=dict)
    teacher_view: dict[str, Any] = Field(default_factory=dict)
    # Sửa từ PHỤ LỤC màn Đồng bộ: giữ approved để bài không biến mất khỏi phụ lục
    # (vẫn rev++ -> chip "đồng bộ lại" gợi ý). Mặc định False = hành vi cũ ở bước Học liệu.
    keep_approved: bool = False


class MaterialResponse(BaseModel):
    material: GeneratedMaterial
    used_mock: bool = False


class SyncResponse(BaseModel):
    """Bước 8 — giáo án sau khi đồng bộ học liệu (mục II + mục III + phụ lục)."""

    project_id: int
    draft: LessonDraft
    stage: str = "synced"
    appendix: list[str] = Field(default_factory=list)


class PrecheckWarning(BaseModel):
    message: str
    suggestion: str = ""


class PrecheckResponse(BaseModel):
    """Bước 9 — kết quả kiểm tra trước khi xuất (thời lượng + cảnh báo mạng)."""

    project_id: int
    total_minutes: int = 0
    target_minutes: int = 0
    warnings: list[PrecheckWarning] = Field(default_factory=list)
    stage: str = "checked"


class DraftOut(BaseModel):
    project_id: int
    draft: LessonDraft
    checklist: list[ChecklistItem]
    source_chunks: list[SourceChunk]
    status: str
    stage: str = "info"


class DraftUpdate(BaseModel):
    """Cập nhật từng phần draft từ editor. Gửi cả draft hoặc chỉ vài module."""

    draft: dict[str, Any] = Field(default_factory=dict)
    recompute_checklist: bool = True
    status: ProjectStatus | None = None
    # Cho phép vừa lưu chỉnh sửa khung vừa chuyển stage (vd "Duyệt khung": skeleton->proposed).
    stage: Stage | None = None


class RegenerateFieldRequest(BaseModel):
    """Sinh lại một cột (field) của draft, gửi kèm draft hiện tại để giữ nhất quán."""

    field: str = Field(..., min_length=1, max_length=64)
    draft: dict[str, Any] = Field(default_factory=dict)


class RegenerateFieldResponse(BaseModel):
    field: str
    value: Any = None
    citation: str = ""
    used_mock: bool = False


class GeneratePhieuRequest(BaseModel):
    """Sinh phiếu học tập cho 1 hoạt động (từ editor) — gửi thông tin hoạt động."""

    phase: str = ""
    muc_tieu: str = ""
    noi_dung: str = ""
    san_pham: str = ""


class GeneratePhieuResponse(BaseModel):
    items: list[str] = Field(default_factory=list)
    used_mock: bool = False


class GeneratePhanCapResponse(BaseModel):
    """Phân cấp 3 mức bài tập của hoạt động Luyện tập (sinh từ editor)."""

    phan_cap: PracticeLevels = Field(default_factory=PracticeLevels)
    used_mock: bool = False
