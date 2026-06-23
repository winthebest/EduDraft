"""Pydantic schemas — hợp đồng API cố định giữa frontend và backend (mục 9).

Schema lesson draft khớp mục 10 và field names trong sample_data/.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=255)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=255)
    display_name: str = Field("", max_length=255)


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str


class AuthResponse(BaseModel):
    user: UserOut


# --------------------------------------------------------------------------- #
# Project
# --------------------------------------------------------------------------- #

LessonType = Literal["ly_thuyet", "luyen_tap", "thuc_hanh", "on_tap"]
StudentLevel = Literal["basic", "mixed", "advanced"]
ProjectStatus = Literal["draft", "reviewed", "exported"]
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
    grade_level: int = Field(default=8, ge=1, le=12)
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
    output_options: list[str] = Field(
        default_factory=lambda: ["lesson_plan", "worksheet", "quick_quiz", "answer_key"]
    )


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
    has_draft: bool = False
    created_at: datetime
    updated_at: datetime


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


class PdfExtractOut(BaseModel):
    """FR-02 — kết quả trích text PDF (chưa lưu; giáo viên rà rồi mới lưu nguồn)."""

    filename: str
    text: str
    num_pages: int
    low_confidence: bool
    used_ocr: bool = False


class ClassifyOut(BaseModel):
    """FR-18 — đề xuất loại bài (giáo viên xác nhận trước khi generate)."""

    lesson_type: Literal["ly_thuyet", "thuc_hanh"]
    confidence: float
    reason: str
    used_mock: bool


class SourceChunk(BaseModel):
    doc_id: int | None = None
    filename: str = ""
    heading: str = ""
    text: str = ""
    score: float = 0.0


# --------------------------------------------------------------------------- #
# Lesson draft (schema merge — mục 10)
# --------------------------------------------------------------------------- #


class ProcedureStep(BaseModel):
    """1 hoạt động theo CV 5512: giữ phase + thời lượng, kèm 4 mục a/b/c/d.

    ``extra="allow"`` để draft shape cũ (teacher_activity/student_activity) không
    vỡ khi đọc lại từ DB.
    """

    model_config = ConfigDict(extra="allow")

    phase: str = ""
    duration_minutes: int = 0
    muc_tieu: str = ""            # a) Mục tiêu
    noi_dung: str = ""           # b) Nội dung
    san_pham: str = ""           # c) Sản phẩm
    to_chuc_thuc_hien: str = ""  # d) Tổ chức thực hiện
    phieu_hoc_tap: list[str] = Field(default_factory=list)  # Phiếu học tập của HĐ (nếu có)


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


class LessonDraft(BaseModel):
    """Output gộp sau khi merge 3 call. Cho phép extra để không vỡ khi LLM thêm field."""

    model_config = ConfigDict(extra="allow")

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


# --------------------------------------------------------------------------- #
# Checklist
# --------------------------------------------------------------------------- #

CheckStatus = Literal["pass", "warn", "fail"]


class ChecklistItem(BaseModel):
    key: str
    label: str
    status: CheckStatus
    explanation: str = ""
    evidence: str = ""
    suggestion: str = ""


# --------------------------------------------------------------------------- #
# Generate / Draft IO
# --------------------------------------------------------------------------- #


class GenerateResponse(BaseModel):
    project_id: int
    draft: LessonDraft
    checklist: list[ChecklistItem]
    source_chunks: list[SourceChunk]
    warnings: list[str] = Field(default_factory=list)
    used_mock: bool = False
    elapsed_seconds: float = 0.0


class DraftOut(BaseModel):
    project_id: int
    draft: LessonDraft
    checklist: list[ChecklistItem]
    source_chunks: list[SourceChunk]
    status: str


class DraftUpdate(BaseModel):
    """Cập nhật từng phần draft từ editor. Gửi cả draft hoặc chỉ vài module."""

    draft: dict[str, Any] = Field(default_factory=dict)
    recompute_checklist: bool = True
    status: ProjectStatus | None = None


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
