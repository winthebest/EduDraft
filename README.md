<p align="center">
  <img src="docs/assets/edudraft_thumbnail.png" alt="EduDraft AI — Từ ý tưởng đến bài giảng. AI soạn thảo, Giáo viên truyền cảm hứng." width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/coverage-85%25-brightgreen?style=for-the-badge" alt="coverage" />
  <img src="https://img.shields.io/badge/tests-288%20passed-brightgreen?style=for-the-badge" alt="tests" />
  <img src="https://img.shields.io/badge/availability%20(fallback)-100%25-brightgreen?style=for-the-badge" alt="resilience" />
  <img src="https://img.shields.io/badge/privacy%20guard-100%25-blue?style=for-the-badge" alt="privacy" />
</p>

# 🧪 EduDraft AI

**Team C2-App-019** · Trợ lý soạn giáo án Hóa học THPT bằng AI — sinh nháp giáo án, học liệu, quiz theo đúng khuôn mẫu Công văn mới nhất.

> Soạn một bộ giáo án Hóa học đúng khung **Công văn 5512** tốn nhiều giờ gõ tay và rà soát thủ công → **agent LangGraph sinh nháp giáo án + học liệu + quiz** kèm checklist chất lượng 13 tiêu chí và RAG bám sát SGK, để **giáo viên** ở vị trí quyết định cuối cùng trước khi xuất bản.

> 🎓 Dự án thuộc **VinUni AI20K Build Phase — Cohort 2** (`AI20K-Build-Cohort-2/C2-App-019`).

---

## 🧩 Vấn đề (Problem)

Soạn một bộ giáo án kèm học liệu theo đúng khung Công văn hiện nay vẫn là công việc tốn nhiều thời gian và dễ sai sót.

* **Nhiều yêu cầu chi tiết:** Giáo viên phải thiết kế kế hoạch bài dạy theo đúng định hướng Công văn 5512, gồm mục tiêu, thiết bị học liệu, tiến trình dạy học, hoạt động học, câu hỏi, bài tập, sản phẩm học tập và đánh giá. Vì vậy, ngoài giáo án, giáo viên còn phải chuẩn bị học liệu, phiếu học tập, đáp án, slides và nội dung hỗ trợ. **[Dẫn chứng: Công văn 5512 và mẫu kế hoạch bài dạy](https://thuvienphapluat.vn/hoi-dap-phap-luat/mau-ke-hoach-bai-day-theo-cong-van-5512-moi-nhat-2024-138023469.html)**

* **Áp lực công việc vẫn lớn:** Kết quả TALIS 2024 tại Việt Nam cho thấy **54% giáo viên chịu áp lực về thành tích học sinh và thay đổi chương trình**; Bộ GD&ĐT cũng khuyến nghị cần **giảm gánh nặng hành chính, tăng thời gian cho hoạt động chuyên môn**. **[Dẫn chứng: Bộ GD&ĐT công bố kết quả TALIS 2024](https://vqa.moet.gov.vn/vi/news/tin-tuc-su-kien/ket-qua-khao-sat-talis-2024-viet-nam-khang-dinh-vi-the-giao-vien-trong-ky-nguyen-so-231.html)**

* **Giáo viên đã dùng AI nhưng vẫn cần công cụ hỗ trợ dễ dùng:** Một nghiên cứu năm 2025 trên **34.571 giáo viên phổ thông Việt Nam** cho thấy **hơn 76% giáo viên đã sử dụng AI**. AI được dùng nhiều trong các việc như **thiết kế hoạt động cho tiết dạy**, **xây dựng kế hoạch bài dạy** và **soạn đề kiểm tra, đánh giá**. Tuy nhiên, phần lớn giáo viên tiếp cận AI qua **tự học**, cho thấy nhu cầu lớn về các công cụ hỗ trợ đơn giản, có hướng dẫn rõ ràng và phù hợp thực tế nhà trường. **[Dẫn chứng: Tạp chí Giáo dục – Thực trạng sử dụng AI của giáo viên phổ thông Việt Nam](https://tcgd.tapchigiaoduc.edu.vn/index.php/tapchi/article/view/4379)**

## 💡 Giải pháp (Solution)

EduDraft AI giải quyết các vấn đề trên bằng các tính năng chính — tất cả đều giữ **giáo viên ở vị trí quyết định cuối cùng**: giáo án, học liệu, quiz, checklist hay bất kỳ chỉnh sửa nào đều cần giáo viên rà soát trước khi xuất bản.

|  | Tính năng | Tóm tắt |
|---|---|---|
| 🧩 | **Sinh giáo án chuẩn CV** | Giải quyết việc giáo viên phải tự viết quá nhiều mục chi tiết: hệ thống tạo bản nháp đầy đủ mục tiêu, thiết bị học liệu, tiến trình dạy học, hoạt động học, câu hỏi, bài tập, sản phẩm học tập và đánh giá. |
| 🔎 | **RAG bám sát tài liệu nguồn** | Giảm rủi ro nội dung sai hoặc lệch SGK: giáo viên đưa SGK/tài liệu tham khảo vào hệ thống, agent trích xuất, tìm kiếm ngữ nghĩa và gắn citation cho từng phần quan trọng. |
| ✅ | **Checklist chất lượng** | Giảm thời gian rà soát thủ công: hệ thống tự chấm pass/warn/fail, chỉ ra phần thiếu hoặc cần sửa, kèm bằng chứng và gợi ý để giáo viên duyệt nhanh hơn. |
| 📄 | **Editor & Export DOCX** | Giúp AI dễ dùng trong thực tế nhà trường: giáo viên sửa trực tiếp từng module, checklist tự cập nhật lại, rồi xuất file Word đúng format để nộp hoặc chia sẻ trong tổ chuyên môn. |

> 📑 Chi tiết kỹ thuật đầy đủ: [`docs/plan/`](docs/plan/) · [`docs/architecture/`](docs/architecture/architecture_diagram.md) · [`docs/reference/PRD_EduDraft_v2.0.md`](docs/reference/PRD_EduDraft_v2.0.md)

## 🎯 Đối tượng sử dụng (Target User)

| Đối tượng | Nhu cầu chính | EduDraft AI hỗ trợ |
|---|---|---|
| **Giáo viên Hóa học THPT** *(chính)* | Soạn giáo án, học liệu và câu hỏi đánh giá theo đúng khung Công văn 5512 nhưng không muốn mất nhiều giờ làm thủ công cho từng bài. | Tạo bản nháp giáo án đầy đủ cấu trúc, bám sát SGK/tài liệu nguồn, cho chỉnh sửa từng phần và xuất DOCX để dùng ngay. |
| **Tổ chuyên môn / tổ trưởng bộ môn** *(phụ)* | Cần xem, góp ý, chuẩn hóa và chia sẻ giáo án trong nội bộ nhà trường hoặc nhóm chuyên môn. | Hỗ trợ chia sẻ, duyệt, nhân bản giáo án và dùng checklist để rà soát chất lượng trước khi thống nhất sử dụng. |
| **Sinh viên sư phạm Hóa** *(phụ)* | Cần học cách xây dựng kế hoạch bài dạy, thiết kế hoạt động học và tự kiểm tra chất lượng giáo án mẫu. | Cung cấp khung giáo án tham khảo, gợi ý học liệu/quiz và phản hồi checklist để luyện tập trước khi đi dạy thực tế. |

## 🛠️ Tech Stack

**Backend & AI**

| Badge | Mô tả |
|---|---|
| ![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white) | Ngôn ngữ chính cho backend |
| ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white) | Web framework cho REST API |
| ![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge) | Orchestration pipeline đa bước cho agent sinh giáo án |
| ![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white) | Kết nối LLM + tooling |
| ![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white) | Validate schema (giáo án, học liệu, quiz…) + Settings |

**LLM & AI Services**

| Badge | Mô tả |
|---|---|
| ![Qwen](https://img.shields.io/badge/Alibaba_Qwen-FF6A00?style=for-the-badge&logo=alibabacloud&logoColor=white) | LLM chính (`qwen3-max`) qua DashScope (OpenAI-compatible) |
| ![Voyage AI](https://img.shields.io/badge/Embedding-DashScope%20v4%20/%20Voyage-000000?style=for-the-badge) | Embedding RAG (`text-embedding-v4` mặc định · `voyage-4` tùy chọn) |
| ![Azure](https://img.shields.io/badge/Azure_Document_Intelligence-0078D4?style=for-the-badge&logo=microsoftazure&logoColor=white) | OCR PDF scan (fallback sau Qwen vision) |
| ![LangSmith](https://img.shields.io/badge/LangSmith-1C3C3C?style=for-the-badge) | Tracing (chạy song song Custom Log `usage_events`) |

**Database & Vector**

| Badge | Mô tả |
|---|---|
| ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white) | DB chính (dev & prod) |
| ![pgvector](https://img.shields.io/badge/pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white) | Vector store cho embedding RAG |
| ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy_2.0-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white) | ORM · SQLite (test/fallback) |

**Frontend**

| Badge | Mô tả |
|---|---|
| ![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB) | JavaScript library for building UI |
| ![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white) | Build tool & dev server tốc độ cao |

**DevOps & Deployment**

| Badge | Mô tả |
|---|---|
| ![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white) | Container hoá backend + Postgres |
| ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white) | CI/CD pipelines |
| ![Render](https://img.shields.io/badge/Render-46E3B7?style=for-the-badge&logo=render&logoColor=white) | Hosting backend |
| ![Vercel](https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white) | Hosting frontend |

## 🏗️ Kiến trúc (Architecture)

**Workflow + LLM (vision) + RAG + Human-in-the-loop.** Frontend gọi REST → FastAPI điều phối **LangGraph** (nhánh có điều kiện: retrieve, safety gate; vòng lặp regenerate theo checklist) → tầng Services/RAG → Qwen/DashScope + pgvector.

```mermaid
graph TB
    User([Giáo viên Hóa 10]) --> FE["Frontend — React + Vite<br/>Dashboard · LessonForm · Editor · Admin"]
    FE -->|REST · cookie/JWT| API["FastAPI Backend (src/main.py)<br/>auth · projects · documents · groups · admin"]

    API --> Agent["Agent — LangGraph StateGraph<br/>validate → retrieve → core → extras → merge → checklist → regen"]
    Agent --> Services["Services<br/>generator · retrieval/citations · ingest/OCR · checklist/evaluator · export_docx"]
    Services --> LLMc["llm.py — call_json<br/>retry/backoff 429/503 · mock fallback"]
    Services --> RAG["RAG — chunk → embed → bucket retrieval (project_id)"]

    LLMc --> Qwen[("Qwen / DashScope<br/>LLM + embedding v4")]
    RAG --> Qwen
    RAG --> VS[("pgvector (prod) · Chroma (dev)")]
    Services -. OCR .-> Azure[("Azure Doc Intelligence")]
    API --> DB[("Postgres + pgvector<br/>users · projects · usage_events · groups")]

    subgraph Prod["Deploy"]
        VER["Vercel (FE static)"] -->|proxy /api/*| REN["Render (BE · Docker)"] --> DB
    end
```

> 📐 Sơ đồ đầy đủ (data-flow sequence · generator sub-graph · deployment) + bảng Design Decisions chi tiết: **[`docs/architecture/architecture_diagram.md`](docs/architecture/architecture_diagram.md)**.

### Vì sao chọn stack này (design decisions)

| Quyết định | Lý do |
|---|---|
| **FastAPI** | Async, auto-docs (Swagger), type-safe qua Pydantic |
| **LangGraph** | Cần nhánh có điều kiện (retrieve, safety) + vòng lặp regenerate — vượt một chain tuyến tính |
| **Chia 3 nhóm LLM call** (core/học liệu/quiz) | Prompt gọn, regenerate đúng phần thiếu, giảm lỗi JSON dài |
| **Checklist rule-based** | Tất định, giải thích được, làm tín hiệu cho vòng lặp regenerate |
| **Qwen / DashScope** | Free tier đủ demo multi-user; embedding `text-embedding-v4` **dùng chung key** → image prod nhẹ (không torch) |
| **pgvector** (Chroma cho dev) | Vector sống cùng Postgres, bền qua restart; tách adapter `src.rag` → dễ đổi backend |

### Khả năng mở rộng (scaling)

- **Hiện tại (free tier):** Render 1 worker — tác vụ nặng chạy `run_in_threadpool` tránh block event loop; **rate limiter per-model** (RPM + đồng thời) + quota tháng + khóa "1-lần-sinh" chống 429/OOM/502; keep-alive self-ping chống cold-start. Đo thật: p50 44.7s, availability 100% khi fallback (`eval/results/`).
- **Lộ trình (lý thuyết):** backend **stateless** (mọi state ở Postgres/pgvector) → scale ngang bằng **tăng worker/replica** sau load balancer; nút thắt chính là **trần token/RPM của LLM free tier** → nâng gói trả phí hoặc kho RAG persistent tái dùng để bỏ trần. FE tĩnh (Vercel CDN) không phải điểm nghẽn.

### Error handling theo layer

**LLM** `call_json` retry/backoff 429/503 → mock fallback từng nhóm · **RAG** `content_check` không raise → degrade heuristic · **API** IDOR trả 404, `guardrails.py` (prompt-injection), login throttle, Pydantic validate · **Agent** safety gate chặn bài thí nghiệm thiếu an toàn · **FE** `api.js` chuyển lỗi thành thông báo thân thiện.

## 👥 Thành viên (Team)

| Họ tên | Vai trò | MSSV |
|---|---|---|
| Phan Võ Trọng Tiển | AI Engineer – Full-stack | 2A202600781 |
| Lê Duy Hùng | AI Engineer | 2A202600718 |

## 🎬 Demo & Tài liệu

- 🎥 [Video Demo](docs/video-demo.md)
- 📊 [Pitch Deck](docs/pitch-deck.pdf)
- 📓 [Journal](docs/journal.md) · [Worklog](docs/worklog.md)

---

## 🚀 Quick Start

### 1. Clone & môi trường

```bash
git clone https://github.com/winthebest/EduDraft.git
cd EduDraft

cp .env.example .env             # macOS/Linux/Git Bash
copy .env.example .env           # Windows cmd/PowerShell
```

Điền `OPENAI_API_KEY` + `OPENAI_BASE_URL` (Qwen/DashScope) để có output thật — bỏ trống thì app chạy **mock fallback** (không cần key). `.env.example` mặc định dùng **SQLite + Chroma** nên chạy được ngay, không cần Docker. Giá trị trong `.env` **ghi đè** biến môi trường của shell (`load_dotenv(override=True)` trong `src/config.py`), nên muốn đổi cấu hình thì sửa `.env`. Xem mục **Environment Variables** bên dưới.

### 2. Backend — Python (port 8000)

Cần Python ≥ 3.11.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn src.main:app --reload
```

- Swagger UI → [localhost:8000/docs](http://localhost:8000/docs)
- Health check → [localhost:8000/health](http://localhost:8000/health)
- App **tự tạo bảng + seed tài khoản demo** khi khởi động. **Tài khoản demo:** `demo@edudraft.ai` / `demo123`.

<details>
<summary><strong>(Tuỳ chọn) Chạy Postgres + pgvector qua Docker</strong> — mặc định SQLite, không bắt buộc</summary>

<br>

Dev/prod dùng Postgres + pgvector; SQLite chỉ là fallback zero-config + DB cho test.

```bash
docker compose up -d db          # Postgres + pgvector tại :5432
```

Rồi trong `.env` đổi sang `DATABASE_URL=postgresql://edudraft:edudraft@localhost:5432/edudraft` và `VECTOR_BACKEND=pgvector` (dòng mẫu có sẵn trong `.env.example`). `docker compose up` (cả backend) tự dùng Postgres + pgvector, không cần sửa `.env`.

</details>

### 3. Frontend — React/Vite (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Truy cập → [localhost:5173](http://localhost:5173)

---

## ⚙️ Environment Variables

Biến **bắt buộc** để chạy flow end-to-end với LLM thật: `OPENAI_API_KEY`, `OPENAI_BASE_URL`. Bỏ trống → app dùng **mock fallback**. Còn lại có default hợp lý cho local dev — xem đầy đủ (OCR, RAG, Auth, LangSmith, production…) trong [`.env.example`](.env.example).

| Variable | Default | Mô tả |
|---|---|---|
| `APP_ENV` | `development` | `development` \| `production` \| `test` |
| `OPENAI_API_KEY` | — | **Bắt buộc (thật).** Key DashScope/Qwen; trống → mock fallback |
| `OPENAI_BASE_URL` | DashScope intl | Endpoint OpenAI-compatible (Qwen · Gemini · OpenAI…) |
| `DEFAULT_MODEL` | `qwen3-max` | Model cho mọi bước sinh nội dung |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` | `dashscope` / `text-embedding-v4` | Embedding RAG (dùng chung `OPENAI_API_KEY`) |
| `VOYAGE_API_KEY` | — | Chỉ khi `EMBEDDING_PROVIDER=voyage` |
| `OCR_ENGINE` / `VISION_MODEL` | `qwen` / `qwen-vl-plus` | OCR PDF scan (FR-02) — Qwen vision chính |
| `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT` / `_KEY` | — | OCR fallback (Azure Document Intelligence) |
| `VECTOR_BACKEND` | `chroma` | `chroma` (đĩa local) \| `pgvector` (Postgres — dùng ở compose/deploy) |
| `DATABASE_URL` | `sqlite:///./data/edudraft.db` | SQLite zero-config; Postgres: `postgresql://edudraft:edudraft@localhost:5432/edudraft` |
| `JWT_SECRET_KEY` | dev secret | **Đổi khi deploy.** `openssl rand -base64 32` |
| `GOOGLE_CLIENT_ID` | — | Bật nút "Đăng nhập với Google" (trống = ẩn) |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | dev local | Admin chính — **production bắt buộc** (init_db fail-fast) |
| `LLM_MAX_RPM` / `LLM_MAX_CONCURRENCY` | `45` / `10` | Rate limit per-model (multi-user; 0 = tắt) |
| `LANGCHAIN_API_KEY` / `LANGCHAIN_PROJECT` / `LANGCHAIN_TRACING_V2` | — / `edudraft` / `false` | LangSmith tracing (AI Logs) |
| `AI_LOG_SERVER` / `AI_LOG_API_KEY` / `AI_LOG_DIR` | — | AI usage logging cho khoá học (giảng viên cấp) |
| `CORS_ORIGINS` | `http://localhost:5173` | Origin được phép gọi API, ngăn cách bằng dấu phẩy |

---

## 📂 Project Structure

```
.
├── src/
│   ├── agents/          # LangGraph: graph.py (run_generator) · state.py · nodes/ (validate/retrieve/core/materials/quiz/merge/checklist/regen)
│   ├── api/             # FastAPI routes (auth, lesson/, document, template, deps)
│   ├── rag/             # RAG semantic: chunking → embeddings → vector_store → retriever
│   ├── models/          # schemas.py (Pydantic) + db_models.py (SQLAlchemy)
│   ├── services/        # generator, classify, ingest, checklist, export_docx, llm, guardrails…
│   ├── storage/         # database.py + repositories.py
│   ├── config.py        # Pydantic Settings
│   └── main.py          # App entry point
├── frontend/            # React + Vite (Dashboard / LessonForm / Editor)
├── tests/               # pytest + fixtures/ (pdf SGK Hóa 10, sample_data mock chạy không cần key)
├── docs/                # architecture, journal, worklog, video-demo, evaluation, reference/, plan/
├── eval/                # Evaluation deliverable: results/ · chaos_eval/ · ragas/ · screenshots/ · eval scripts
├── resources/           # Runtime data: exemplars/ + templates/
├── Dockerfile · docker-compose.yml   # Backend + Postgres
└── .github/workflows/   # CI/CD pipelines
```

<details>
<summary><strong>🔌 API Endpoints</strong> — click để xem bảng đầy đủ</summary>

<br>

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| GET | /api/v1/status | Model đang dùng + `llm_available` |
| POST | /api/v1/auth/register · login · logout | Auth (JWT trong HttpOnly cookie) |
| GET | /api/v1/projects · /{id} | Danh sách / chi tiết project bài học |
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
| POST | /api/v1/projects/{id}/duplicate | Nhân bản giáo án (bài mình / được chia sẻ / trong tổ) |
| GET · POST | /api/v1/groups · /join · /{id}/… | Tổ chuyên môn: chia sẻ, duyệt/ghim, thảo luận |
| GET | /api/v1/templates | Khung CV 5512 |

> Tài liệu API đầy đủ: [`docs/reference/API.md`](docs/reference/API.md).

</details>

## ✅ Deliverables Checklist

- [x] Source Code (GitHub) — `src/`
- [x] README.md
- [x] Architecture Diagram (`docs/architecture/` — diagram · E2E pipeline · RAG blueprint)
- [x] AI Logs (auto-collected — `usage_events` + LangSmith)
- [x] Live URL / Deploy
- [x] Video Demo (`docs/video-demo.md`)
- [x] Pitch Deck (`docs/pitch-deck.pdf`)
- [x] Weekly Journal (`docs/journal.md`)
- [x] Worklog (`docs/worklog.md`)
- [x] Evaluation (`docs/evaluation.md` · evidence: `eval/results/` — report · metrics · cost · guardrails · retrieval · chaos · RAGAS)

## 📚 Document

- 📄 [PRD — EduDraft v2.0 (Bản cuối)](docs/reference/PRD_EduDraft_v2.0.md)
- 🏗️ [Architecture Diagram](docs/architecture/architecture_diagram.md) · [Generation Pipeline](docs/architecture/generation-pipeline-architecture.md) · [RAG Blueprint](docs/architecture/document-rag-blueprint.md)
- 🔌 [API Reference](docs/reference/API.md) · 🔎 [RAG](docs/reference/RAG.md) · ⚖️ [LLM Judge](docs/reference/LLM_JUDGE.md) · 💰 [LLM Cost Flow](docs/reference/FLOW_LLM_COST.md)
- 🧪 [Evaluation](docs/evaluation.md) · 📓 [Journal](docs/journal.md) · [Worklog](docs/worklog.md)

## 📜 License

MIT — sử dụng tự do cho mục đích giáo dục.
