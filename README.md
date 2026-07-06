# 🧪 EduDraft AI

> Tóm tắt 1 câu: Soạn giáo án Hóa học THPT lớp 10 theo CV 5512 tốn nhiều giờ thủ công → **agent LangGraph sinh nháp giáo án + học liệu + quiz** có checklist chất lượng, cho **giáo viên Hóa lớp 10**.

> 🎓 Dự án thuộc **VinUni AI20K Build Phase — Cohort 2** (`AI20K-Build-Cohort-2/C2-App-019`).

## Vấn đề (Problem)

Soạn một bộ giáo án Hóa học THPT lớp 10 đúng khung **Công văn 5512** rất tốn công:
- **Ai gặp vấn đề:** các giáo viên, cụ thể hơn là giáo viên Hóa lớp 10 phải soạn giáo án cho từng bài theo cấu trúc - thứ mà luôn thay đổi, cập nhật liên tục - hiện nay là CV 5512 (mục tiêu tách 3 phần · 4 hoạt động · mỗi hoạt động a/b/c/d), kèm học liệu, quiz + đáp án, lưu ý an toàn thí nghiệm.
- **Tốn kém:** mỗi bài tốn nhiều giờ gõ tay và rà soát thủ công; làm lặp lại cho cả chương/học kỳ.
- **Giải pháp hiện tại chưa đủ:** chatbot tổng quát không bám khung 5512, không kiểm tra chất lượng (thiếu mục tiêu, các phương trình có thể sai sót,thí nghiệm thiếu lưu ý an toàn), và đặc biệt cấu trúc file sẽ không đạt chuẩn theo giáo viên mong muốn.

## Giải pháp (Solution)

EduDraft AI sinh tự động một bộ giáo án hoàn chỉnh và để **giáo viên trong vòng lặp** (human-in-the-loop) rà soát trước khi xuất bản:

- **Sinh nháp qua LangGraph:** agent sinh giáo án theo 3 nhóm (core → học liệu → quiz), có **safety gate** và **vòng lặp regenerate** theo checklist.
- **RAG semantic:** dán tài liệu nguồn (SGK, tham khảo); agent chunk + embed (Voyage) + semantic search top-k qua pgvector để bám sát nội dung.
- **Checklist chất lượng 13 tiêu chí** (pass/warn/fail) kèm bằng chứng + gợi ý sửa; **Editor** sửa từng module, checklist tự tính lại.
- **Export DOCX:** xuất ra Word, các công thức hóa học, format CV 5512 đúng chuẩn .

## Target User

- **Primary:** giáo viên Hóa học lớp 10 cần soạn nhanh giáo án đúng khung CV 5512.
- **Secondary:** tổ chuyên môn / sinh viên sư phạm Hóa tham khảo khung bài dạy mẫu.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| AI Agent | LangGraph + LangChain |
| LLM | Alibaba **Qwen** (`qwen-plus`) — OpenAI-compatible; OCR vision `qwen-vl-max` |
| Embedding | Voyage AI (`voyage-4`, 1024-dim) |
| Vector store | pgvector (Postgres) — dev/prod; Chroma (đĩa local) tùy chọn |
| OCR | Azure Document Intelligence (PDF scan, FR-02) |
| Backend | FastAPI + Uvicorn + Python 3.11+ |
| Frontend | React + Vite |
| Database | PostgreSQL + pgvector (dev & prod) · SQLite (test/fallback) · SQLAlchemy 2.0 |
| Observability | LangSmith (tracing) + Custom Log (`usage_events`) |
| DevOps | Docker + GitHub Actions |

## Quick Start

```bash
# 1. Clone repo
git clone https://github.com/AI20K-Build-Cohort-2/C2-App-019.git
cd C2-App-019

# 2. Setup environment
cp .env.example .env
# (tùy chọn) thêm OPENAI_API_KEY + OPENAI_BASE_URL (Qwen) để có output thật;
# bỏ trống → dùng mock fallback.

# 3. Backend (FastAPI) — port 8000
pip install -r requirements.txt
uvicorn src.main:app --reload

# 4. Frontend (React + Vite) — http://localhost:5173
cd frontend && npm install && npm run dev
```

- App **tự tạo bảng + seed tài khoản demo** khi khởi động. **Tài khoản demo:** `demo@edudraft.ai` / `demo123`.
- Health check: `GET http://localhost:8000/health` · Swagger UI: `http://localhost:8000/docs`.
- Dev/prod dùng Postgres + pgvector (`docker compose up -d db`); SQLite chỉ là fallback zero-config + DB cho test.
- Kiến trúc & cấu hình chi tiết: [`docs/architecture.md`](docs/architecture.md) · [`docs/reference/API.md`](docs/reference/API.md) · [`docs/reference/RAG.md`](docs/reference/RAG.md).

## Project Structure

```
├── src/
│   ├── agents/          # LangGraph agent definitions
│   │   ├── graph.py     # build graph + run_generator()
│   │   ├── state.py     # GenState (TypedDict)
│   │   └── nodes/       # validate/retrieve/core/materials/quiz/merge/checklist/regen
│   ├── api/             # FastAPI routes (auth, lesson/, document, template, deps, routes)
│   ├── rag/             # RAG semantic: chunking → embeddings (Voyage) → vector_store → retriever
│   ├── models/          # schemas.py (Pydantic) + db_models.py (SQLAlchemy)
│   ├── services/        # generator, classify, ingest, checklist, export_docx, llm, guardrails…
│   ├── storage/         # database.py + repositories.py
│   ├── config.py        # Pydantic Settings
│   └── main.py          # App entry point
├── frontend/            # React + Vite (Dashboard / LessonForm / Editor)
├── tests/               # pytest + fixtures/ (pdf SGK hoá 10, sample_data mock outputs chạy không cần key)
├── docs/                # architecture, journal, worklog, video-demo, evaluation, pitch-deck.pdf, assets/, Diagrams/, reference/
├── eval/results/        # Evaluation deliverable (report, metrics, cost, guardrails)
├── evidences/           # Eval scripts (python -m evidences.*) + manual evidences + screenshots
├── resources/           # Runtime data: exemplars/ + templates/ (load bởi src/services)
├── presentation/        # Demo materials
├── Dockerfile           # Multi-stage build
├── docker-compose.yml   # Backend + Postgres
└── .github/workflows/   # CI/CD pipelines
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| GET | /api/v1/status | Model đang dùng + `llm_available` |
| POST | /api/v1/auth/register · login · logout | Auth (JWT trong HttpOnly cookie) |
| GET | /api/v1/projects · /api/v1/projects/{id} | Danh sách / chi tiết project bài học |
| POST · PUT · DELETE | /api/v1/projects · /{id} | Tạo / sửa / xóa project |
| POST | /api/v1/projects/{id}/documents | Lưu tài liệu nguồn (RAG) |
| POST | /api/v1/documents/extract-pdf | Trích text PDF + vision OCR (FR-02) |
| POST | /api/v1/projects/{id}/classify | Đề xuất loại bài (FR-18) |
| POST | /api/v1/projects/{id}/generate-skeleton | Sinh khung giáo án theo flow từng bước |
| POST | /api/v1/projects/{id}/propose-materials | Đề xuất học liệu theo từng hoạt động |
| POST | /api/v1/projects/{id}/generate-materials | Sinh học liệu đã chọn |
| POST | /api/v1/projects/{id}/sync | Đồng bộ học liệu đã duyệt vào giáo án |
| GET · PUT | /api/v1/projects/{id}/draft | Đọc / sửa draft |
| POST | /api/v1/projects/{id}/checklist | Tính lại checklist 13 tiêu chí |
| GET | /api/v1/projects/{id}/export.docx | Xuất giáo án ra Word |
| POST | /api/v1/projects/{id}/duplicate | Nhân bản giáo án (bài mình / bài được chia sẻ / bài trong tổ) |
| GET · POST | /api/v1/groups · /join · /{id}/… | Tổ chuyên môn: chia sẻ giáo án nội bộ, duyệt/ghim, thảo luận |
| GET | /api/v1/templates | Khung CV 5512 |

> Tài liệu API đầy đủ: [`docs/reference/API.md`](docs/reference/API.md).

## Deliverables Checklist

- [x] Source Code (GitHub) — `src/`
- [x] README.md
- [x] Architecture Diagram (`docs/architecture.md` · sơ đồ: `docs/architecture_diagram.md`)
- [x] AI Logs (auto-collected — `usage_events` + LangSmith)
- [x] Live URL / Deploy
- [x] Video Demo (`docs/video-demo.md`)
- [x] Pitch Deck (`docs/pitch-deck.pdf`)
- [x] Weekly Journal (`docs/journal.md`)
- [x] Worklog (`docs/worklog.md`)
- [x] Evaluation (`docs/evaluation.md` · evidence: `eval/results/` — report · metrics · cost · guardrails)

## Team

| Member | Role | Student ID |
|--------|------|-----------|
| Phan Võ Trọng Tiển | AI Engineer - Full-stack | 2A202600781 |
| Lê Duy Hùng | AI Engineer | 2A202600718 |


## License

MIT — sử dụng tự do cho mục đích giáo dục.
