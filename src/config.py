import os
import re
from functools import lru_cache
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ưu tiên giá trị trong .env hơn biến môi trường sẵn có của OS (vd OPENAI_API_KEY
# cũ/không hợp lệ trong shell). Bỏ qua khi chạy test để fixture tự kiểm soát env.
if os.getenv("APP_ENV") != "test":
    load_dotenv(override=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "EduDraft AI"
    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_host: str = "0.0.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Vite dev server mặc định chạy ở cổng 5173
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Self-ping giữ ấm instance (chống cold-start Render free spin-down sau ~15 phút không
    # có request). Mặc định TẮT; bật ở deploy bằng SELF_PING_ENABLED=true. URL để trống ->
    # ping /health nội bộ theo app_port. Nội bộ chỉ giữ ấm khi tiến trình còn sống; để chắc
    # chắn nên kết hợp cron ngoài (GitHub Actions) — xem .github/workflows/keepalive.yml.
    self_ping_enabled: bool = False
    self_ping_interval_seconds: int = Field(default=600, ge=30)
    self_ping_url: str = ""

    # LLM (OpenAI-compatible). Key trống / placeholder -> chạy mock fallback.
    openai_api_key: str = ""
    openai_base_url: str = ""  # để trống = endpoint OpenAI mặc định
    model_name: str = "gpt-4o-mini"
    default_model: str = ""  # đọc DEFAULT_MODEL từ .env nếu có
    # Model vision để OCR PDF scan ảnh (FR-02). Mặc định qwen-vl-max (DashScope) — bám
    # được system prompt hoá học (chỉ số dưới Unicode); bản nhẹ không đủ cho SGK scan.
    vision_model: str = "qwen-vl-max"
    # Số trang OCR gọi vision song song cùng lúc. >1 để giảm độ trễ với PDF nhiều
    # trang; giữ thấp để tránh rate-limit của nhà cung cấp.
    ocr_max_concurrency: int = Field(default=5, ge=1, le=20)

    # Engine OCR cho PDF scan (FR-02). MẶC ĐỊNH "qwen" = nhánh vision-LLM (call_vision ->
    # VISION_MODEL=qwen-vl-max qua DashScope, dùng quota free, bám prompt hoá học); "azure" =
    # Azure Document Intelligence làm fallback. Ghi đè bằng biến OCR_ENGINE khi deploy nếu muốn đổi.
    ocr_engine: Literal["azure", "qwen"] = "qwen"
    azure_document_intelligence_endpoint: str = ""
    azure_document_intelligence_key: str = ""
    # Gói Free F0 của Azure chỉ xử lý 2 trang/tài liệu -> tách PDF gửi từng cụm
    # tối đa N trang. Gói trả phí (S0) có thể tăng lên hoặc đặt cao để gửi nguyên file.
    azure_max_pages_per_call: int = Field(default=2, ge=1, le=2000)
    # Model theo tác vụ (để trống -> dùng resolved_model). Cho phép định tuyến
    # tác vụ nhẹ (classify) và nặng (generator) sang model khác nhau, vd:
    # CLASSIFY_MODEL=gemini-2.5-flash, GENERATOR_MODEL=gemini-2.5-pro.
    classify_model: str = ""
    generator_model: str = ""
    # Model cho call CORE đầy đủ (legacy/internal graph). Flow chính dùng skeleton/materials
    # để giảm tải Pro. Trống -> dùng generator_model.
    core_model: str = ""
    # Model cho học liệu (Call 2) và quiz (Call 3) — nhẹ hơn core nên có thể dùng model
    # nhanh/rẻ (vd gemini-2.5-flash) để giảm độ trễ. Trống -> dùng generator_model.
    materials_model: str = ""
    quiz_model: str = ""
    # Model cho CỔNG GÁC review_skeleton (ca ngữ nghĩa: lạc đề / vô nghĩa / thô tục). Tách
    # riêng để có thể chạy model "thinking" (suy luận) CHỈ ở cổng gác mà KHÔNG làm chậm các
    # bước sinh nội dung. Trống -> dùng generator_model. Model tên chứa "thinking"/"qwq" sẽ
    # tự chạy streaming trong call_json (DashScope bắt buộc stream cho model thinking).
    review_model: str = ""
    # Model cho ĐÁNH GIÁ (evaluator.judge — chấm điểm mềm/review_flags). Tách riêng để chấm
    # bằng model rẻ/nhanh mà không kéo model sinh nội dung xuống. Trống -> dùng generator_model.
    evaluator_model: str = ""
    # Kiểm nội dung PDF sau OCR bằng LLM (đúng môn Hóa? là bài nào?) — dùng model classify
    # (trống -> resolved_model). Tắt (=false) nếu muốn tiết kiệm RPM: khi tắt, extract-pdf
    # KHÔNG gắn content_check, FE về hành vi cũ. LLM lỗi -> tự degrade về keyword, không chặn.
    content_check_enabled: bool = True

    llm_temperature: float = Field(default=0.4, ge=0.0, le=2.0)
    # Core (Call 1) sinh giáo án dài (~8k ký tự) có thể mất 40-60s với model pro -> để
    # 60s dễ timeout giữa chừng rồi retry (tốn gấp đôi). Nới 120s cho an toàn.
    llm_timeout_seconds: int = 120
    # Số lần tối đa graph regenerate khi checklist còn fail sửa được
    max_regenerate: int = 2
    # Trần RIÊNG cho regenerate nhóm CORE (Call 1 trên "pro" — nặng nhất). Giữ thấp để vòng
    # lặp checklist KHÔNG bắn nhiều call Pro liên tiếp. Materials/quiz (flash, rẻ) vẫn
    # regen tới max_regenerate.
    max_core_regenerate: int = 1

    # Rate limit GLOBAL (per-process) cho lời gọi LLM — chống 429 khi NHIỀU user dùng CHUNG
    # quota (free tier). 0 = TẮT (mặc định, không đổi hành vi 1 người). Khi deploy multi-user
    # đặt trong .env, vd LLM_MAX_RPM=8, LLM_MAX_CONCURRENCY=2.
    #  - llm_max_rpm: trần request/phút -> giãn cách tối thiểu 60/rpm giây giữa các call.
    #  - llm_max_concurrency: số call LLM in-flight tối đa cùng lúc.
    llm_max_rpm: int = 0
    llm_max_concurrency: int = 0
    #  - llm_slot_acquire_timeout: trần GIÂY chờ một suất đồng thời. 0 = chờ vô hạn (mặc
    #    định). >0 = sau ngần ấy giây thì BỎ QUA giới hạn (fail-open) để 1 call kẹt không
    #    khoá cứng cả tiến trình. invoke đã có timeout riêng nên đây chỉ là lưới an toàn.
    llm_slot_acquire_timeout: int = 0
    # Giới hạn RATE THEO TỪNG MODEL (DashScope tính RPM/TPM per-model). Ghi đè bảng mặc định
    # trong rate_limit._DEFAULT_MODEL_LIMITS. JSON: {"qwq-plus":{"rpm":40,"conc":2}}. Model
    # KHÔNG có ở đây lẫn bảng mặc định -> rơi về llm_max_rpm/llm_max_concurrency (global).
    llm_model_limits: dict[str, dict[str, int]] = Field(default_factory=dict)

    # --- Thử nghiệm provider/model khác (vd NVIDIA NIM / Qwen3.5) ---
    # Mặc định TẮT để không đổi hành vi Gemini đang chạy; bật qua .env (vd .env.nvidia).
    # Ép response_format=json_object cho call_json (đỡ lệ thuộc prompt khi model lạ).
    llm_json_mode: bool = False
    # Tắt "thinking/reasoning" của model bật-mặc-định (vd Qwen3.5 nhả <think> phá JSON).
    llm_disable_thinking: bool = False
    # Trần token output. 0 = không set (Gemini default lớn). MỘT SỐ endpoint (NVIDIA NIM)
    # mặc định max_tokens rất thấp (~128) -> JSON bị cắt -> đặt rõ (vd 8192) cho Qwen.
    llm_max_tokens: int = 0

    # Quota & kiểm soát chi phí (GĐ5). Hạn mức tháng theo giờ VN; 0 = KHÔNG giới hạn.
    #  - quota_enforce: TẮT mặc định (không đổi hành vi) -> bật khi muốn CHẶN lúc vượt.
    #  - default_*: hạn mức mặc định áp cho mọi user chưa có override riêng (bảng user_quotas).
    # Per-user override chỉnh ở /admin/users/{id}/quota (ghi audit).
    quota_enforce: bool = False
    quota_default_cost_usd: float = Field(default=0.0, ge=0.0)
    quota_default_tokens: int = Field(default=0, ge=0)
    quota_default_lessons: int = Field(default=0, ge=0)

    # Database
    database_url: str = "sqlite:///./data/edudraft.db"

    # Vector Store (RAG semantic — ChromaDB + Voyage AI; xem docs/reference/RAG.md)
    # Backend: "chroma" (đĩa local — dev/test, reset khi Render ngủ) hoặc "pgvector"
    # (Postgres/Supabase — cache SỐNG qua restart). Cùng interface trong rag/vector_store.
    vector_backend: Literal["chroma", "pgvector"] = "chroma"
    chroma_persist_dir: str = "./data/chroma"
    rag_collection_name: str = "edudraft_sources"
    # Nhà cung cấp embedding: "dashscope" (Alibaba text-embedding-v4 — dùng CHUNG
    # OPENAI_API_KEY/OPENAI_BASE_URL với LLM Qwen, free 1M token 90 ngày) hoặc "voyage"
    # (Voyage AI, cần key riêng). Đổi provider -> chunk cũ tự re-embed (id mang theo model,
    # xem rag/ids.py) nên không lẫn vector 2 model trong kho.
    embedding_provider: Literal["dashscope", "voyage"] = "dashscope"
    # Model embedding của DashScope khi provider="dashscope". v4: 100+ ngôn ngữ (có tiếng
    # Việt), dim linh hoạt (mặc định 1024), OpenAI-compatible -> gọi qua chính client OpenAI.
    embedding_model: str = "text-embedding-v4"
    # Embedding Voyage AI API (chỉ dùng khi provider="voyage"; cần VOYAGE_API_KEY).
    voyage_api_key: str = ""
    voyage_model: str = "voyage-4"
    embedding_dimension: int = 1024
    # Retry+backoff cho lỗi Voyage THOÁNG QUA (429/timeout/5xx): thử lại vài lần với chờ
    # tăng dần thay vì degrade ngay -> giữ được citation cho phần lớn ca lỗi tạm thời. Lỗi
    # vĩnh viễn (key sai) không retry. Cap max_delay để request không đợi quá lâu rồi mới
    # degrade. Chạy trong threadpool (retrieve/ingest) nên sleep không chặn event loop.
    voyage_max_retries: int = 2
    voyage_retry_base_delay: float = 0.75
    voyage_retry_max_delay: float = 4.0
    rag_top_k: int = 4
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    # Citation khung (Method B — truy hồi ngược): mỗi hoạt động lấy tối đa N đoạn nguồn
    # bám nhất (điểm ≥ ngưỡng) để hiển thị "đoạn nào góp phần sinh nội dung". Ngưỡng theo
    # score = 1/(1+cosine_distance) ∈ (0,1]; cao hơn = chặt hơn (ít nguồn, chắc hơn).
    rag_citation_top_k: int = Field(default=2, ge=0, le=6)
    rag_citation_min_score: float = Field(default=0.5, ge=0.0, le=1.0)
    # Chấm CĂN CỨ từng nguồn bằng LLM-judge (model EVALUATOR_MODEL): đoạn trích có hỗ trợ nội
    # dung ô không -> badge Có căn cứ / Một phần / Lệch nguồn. Tốn thêm ít call LLM (đã gộp lô)
    # -> tắt (false) nếu muốn tiết kiệm quota / giảm độ trễ sinh khung.
    rag_citation_judge: bool = True

    # Đăng nhập Google (OAuth) — đặt Client ID web ở .env để bật. Trống = tắt nút Google.
    google_client_id: str = ""

    # Admin CHÍNH (toàn quyền) — CHỈ chủ hệ thống dùng. Seed lúc boot khi cả 2 biến được
    # đặt; production BẮT BUỘC (init_db fail-fast) vì các acc demo bên dưới phát công khai
    # cho beta user (demo/giaovien = role user, adminphu = admin_viewer chỉ xem).
    admin_email: str = ""
    admin_password: str = ""

    # Nút "dùng thử nhanh" ở màn đăng nhập: POST /auth/demo TỰ TẠO acc mới + đăng nhập luôn
    # (thay cho việc in email/mật khẩu demo lên UI). Tắt bằng DEMO_LOGIN_ENABLED=false khi
    # hết giai đoạn showcase. Acc demo đánh dấu bằng cột users.demo_token -> dọn định kỳ.
    demo_login_enabled: bool = True
    # Hạn mức SỐ GIÁO ÁN/tháng cho acc demo tự tạo — chặn CỨNG (bất kể QUOTA_ENFORCE)
    # để khách vãng lai không đốt ngân sách LLM. 0 = không giới hạn.
    demo_lesson_limit: int = Field(default=3, ge=0)
    # Acc demo quá số ngày này sẽ bị xóa (kèm giáo án) lúc app khởi động. 0 = không dọn.
    demo_account_ttl_days: int = Field(default=7, ge=0)
    # Trần số acc demo mỗi IP được tạo mỗi giờ (chống spam bấm nút).
    demo_accounts_per_ip_hour: int = Field(default=5, ge=1)

    # Auth demo — acc PHÁT CHO BETA USER (mật khẩu công khai, KHÔNG acc nào giữ quyền admin).
    demo_email: str = "demo@edudraft.ai"
    demo_password: str = "demo123"
    # Tài khoản giáo viên demo (role thường) — để thử luồng người dùng, tách khỏi admin.
    demo_teacher_email: str = "giaovien@edudraft.ai"
    demo_teacher_password: str = "giaovien123"
    # Tài khoản admin phụ demo (role admin_viewer) — chỉ xem, không thao tác quản trị.
    demo_viewer_email: str = "adminphu@edudraft.ai"
    demo_viewer_password: str = "adminphu123"
    jwt_secret_key: str = "edudraft-dev-jwt-secret-change-me"
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_expires_minutes: int = Field(default=60 * 24, ge=1, le=60 * 24 * 30)
    auth_cookie_name: str = "edudraft_token"
    auth_cookie_secure: bool | None = None
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_cookie_domain: str = ""
    auth_cookie_path: str = "/"

    @property
    def resolved_auth_cookie_secure(self) -> bool:
        """Bật Secure mặc định ở production; local HTTP vẫn chạy được."""
        if self.auth_cookie_secure is not None:
            return self.auth_cookie_secure
        return self.app_env == "production"

    @property
    def resolved_model(self) -> str:
        """Ưu tiên DEFAULT_MODEL trong .env nếu set, không thì model_name."""
        return self.default_model.strip() or self.model_name

    @property
    def resolved_classify_model(self) -> str:
        """Model cho FR-18 phân loại; trống -> dùng resolved_model."""
        return self.classify_model.strip() or self.resolved_model

    @property
    def resolved_generator_model(self) -> str:
        """Model cho generator core (Call 1); trống -> dùng resolved_model."""
        return self.generator_model.strip() or self.resolved_model

    @property
    def resolved_core_model(self) -> str:
        """Model cho call core đầy đủ; trống -> dùng resolved_generator_model."""
        return self.core_model.strip() or self.resolved_generator_model

    @property
    def resolved_materials_model(self) -> str:
        """Model cho học liệu (Call 2); trống -> dùng resolved_generator_model."""
        return self.materials_model.strip() or self.resolved_generator_model

    @property
    def resolved_quiz_model(self) -> str:
        """Model cho quiz (Call 3); trống -> dùng resolved_generator_model."""
        return self.quiz_model.strip() or self.resolved_generator_model

    @property
    def resolved_review_model(self) -> str:
        """Model cho cổng gác review_skeleton; trống -> dùng resolved_generator_model."""
        return self.review_model.strip() or self.resolved_generator_model

    @property
    def resolved_evaluator_model(self) -> str:
        """Model cho evaluator.judge (đánh giá); trống -> dùng resolved_generator_model."""
        return self.evaluator_model.strip() or self.resolved_generator_model

    @property
    def resolved_embedding_model(self) -> str:
        """Tên model embedding đang dùng theo provider (đưa vào id chunk + tên collection để
        đổi provider/model KHÔNG lẫn vector cũ)."""
        if self.embedding_provider == "voyage":
            return self.voyage_model
        return self.embedding_model.strip() or "text-embedding-v4"

    @property
    def embedding_configured(self) -> bool:
        """True khi provider embedding đã có key. DashScope dùng chung OPENAI_API_KEY với LLM;
        Voyage cần VOYAGE_API_KEY riêng. Thiếu -> embedding lỗi (RAG degrade, sinh không nguồn)."""
        if self.embedding_provider == "voyage":
            return bool(self.voyage_api_key.strip())
        return bool(self.openai_api_key.strip())

    @property
    def voyage_configured(self) -> bool:
        """Giữ tương thích: True khi có VOYAGE_API_KEY thật (chỉ ý nghĩa khi provider=voyage)."""
        return bool(self.voyage_api_key.strip())

    @property
    def resolved_collection_name(self) -> str:
        """Tên collection Chroma mang theo provider+model+chiều embedding. Chroma cố định số
        chiều theo collection -> đổi model/chiều thì đổi tên, tránh lẫn vector 2 model. Quan
        trọng cho kho PERSISTENT."""
        model_tag = re.sub(r"[^a-zA-Z0-9]+", "-", self.resolved_embedding_model).strip("-")
        return f"{self.rag_collection_name}_{self.embedding_provider}_{model_tag}_{self.embedding_dimension}"

    @property
    def azure_ocr_available(self) -> bool:
        """True khi đã cấu hình endpoint + key Azure Document Intelligence."""
        return bool(self.azure_document_intelligence_endpoint.strip() and self.azure_document_intelligence_key.strip())

    @property
    def llm_available(self) -> bool:
        """True khi có API key thật (không phải placeholder của .env mẫu)."""
        key = self.openai_api_key.strip()
        if not key:
            return False
        placeholders = ("your-key", "sk-your", "changeme", "...")
        return not any(p in key.lower() for p in placeholders)


@lru_cache
def get_settings() -> Settings:
    """Settings toàn cục (đọc .env 1 lần, cache theo lru_cache)."""
    return Settings()
