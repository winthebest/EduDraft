# EduDraft AI — Cần bổ sung gì cho phiên bản hiện tại

> Đánh giá khoảng cách (gap) giữa **bản đang có** và **MVP hoàn chỉnh + 10 deliverables BTC**.
> Sắp theo ưu tiên: **P0** = bắt buộc để nộp/demo · **P1** = nên có để hoàn thiện · **P2** = tương lai.
> Cập nhật: 2026-06-12.

## Đang có (để khỏi làm lại)
Backend FastAPI + LangGraph (3 call + safety gate + checklist loop), SQLAlchemy + PostgreSQL,
12 REST endpoint, auth demo, RAG-lite keyword, checklist rule-based 13 tiêu chí, export DOCX
(subscript công thức), frontend React+Vite 5 màn + UI/UX teal/cam, mock fallback + wire OpenAI,
15 test (pytest) + ruff sạch, báo cáo + architecture diagram.

---

## P0 — Bắt buộc để hoàn thiện MVP / nộp bài

| # | Việc cần bổ sung | Vì sao | Vị trí / cách làm |
|---|---|---|---|
| 1 | **Điền `OPENAI_API_KEY` hợp lệ** rồi chạy generate thật, kiểm chứng output | Hiện key OS không hợp lệ → mới chỉ chạy mock; chưa xác minh output AI thật | `.env` → `uvicorn` → tạo bài → Sinh nháp; xem `used_mock=false` |
| 2 | **Viết lại `README.md`** cho EduDraft (Problem → Solution → Stack → Setup → Team) | README còn là template "AI20K Agent" — Deliverable #2 | `/README.md` (tham khảo `EduDraft_RUN.md`) |
| 3 | **Cập nhật `docs/architecture_diagram.md`** (gộp 3 sơ đồ đã vẽ) | Deliverable #3 trỏ đúng file này; bản mới đang ở `architecture-diagram-edudraft.md` | copy nội dung Mermaid vào `docs/architecture_diagram.md` |
| 4 | **Eval report** chạy metrics mục 14 trên 3–5 bài `sample_data/` | Deliverable #10; chứng minh chất lượng (time-to-draft, completeness, answer-key/safety coverage, export success) | viết script eval gọi `/generate` + `/export`, ghi `eval/results/report.md` |
| 5 | **Cập nhật `JOURNAL.md` + `WORKLOG.md`** | Deliverable #8, #9 (theo tuần/ngày) | điền theo template có sẵn |
| 6 | **AI logs** — xác minh hook logging / LangSmith ghi được interaction LLM | Deliverable #4 | đặt `LANGCHAIN_API_KEY` thật hoặc dùng `AI_LOG_*` đã cấu hình; kiểm tra `.ai-log/` |
| 7 | **Deploy live URL** (backend Render/Railway + frontend Vercel) | Deliverable #5 | đặt `VITE_API_URL`, `CORS_ORIGINS`; DB Postgres managed |
| 8 | **Video demo + Pitch deck** | Deliverable #6, #7 | quay luồng end-to-end; slide theo `presentation/README.md` |

---

## P1 — Nên có để sản phẩm hoàn thiện & chắc chắn

### Backend
- **Upload file `.txt`/`.md` thật (multipart)** — hiện endpoint documents chỉ nhận `content` dạng
  JSON (paste); MVP nêu cho upload file. Thêm route nhận `UploadFile`.
- **Endpoint `DELETE /projects/{id}`** — hiện chưa xóa được project (chỉ GET/POST/PUT).
- **Error handling phân biệt dev/prod** — không lộ stack trace ở production (chapter-03 lưu ý);
  trả lỗi gọn, log nội bộ.
- **Giới hạn kích thước input** (document/objectives) + **pagination** danh sách projects.
- **Async cho 3 call LLM** — hiện tuần tự blocking; có thể `asyncio` để giảm latency (target ≤90s).
- **Alembic migrations** thay cho `create_all` — để đổi schema an toàn về sau.

### Frontend
- **Xử lý 401 (token hết hạn)** trong `api.js` → tự đăng xuất + chuyển về `/login` (hiện chỉ ném lỗi).
- **Xem danh sách documents đã thêm** trước khi generate (hiện chỉ thấy source chunks sau generate).
- **Nút quay lại Dashboard** trong Editor; **xóa project** trên Dashboard (gắn với DELETE ở trên).
- **Per-module regenerate** (sinh lại từng module) — P1 theo plan mục 6.7.
- Hoàn thiện thêm trạng thái loading/empty/error cho mọi thao tác.

### Test & CI
- **Tăng coverage ≥ 60%** (mục tiêu guidebook) — thêm test: nhánh **safety gate** (mock core thiếu
  safety → loop), **checklist regenerate loop**, **401 unauthorized**, nội dung DOCX.
- **CI thêm bước build frontend** (`npm ci && npm run build`) để bắt lỗi sớm.

### Dọn dẹp nhỏ
- **`.dockerignore` loại `**/node_modules` và `**/dist`** — Dockerfile `COPY . .` đang nuốt cả
  `frontend/node_modules` làm image phình to.
- **`pyproject.toml` mô tả** còn ghi "Toán THPT" → sửa thành "Hóa học THCS".
- **Tắt `LANGCHAIN_TRACING_V2`** nếu chưa có key (log sạch, hết dòng `LangSmith 403`).

---

## P2 — Tương lai (ngoài phạm vi MVP)

- **RAG nâng cấp**: thay node `retrieve` bằng embedding + vector DB (Chroma/pgvector) — đường nâng
  cấp đã chừa sẵn, không đổi phần còn lại của graph.
- **Checklist LLM-assisted** bổ sung cho rule-based (đánh giá sâu hơn).
- **Kiểm chứng phương trình hóa học** tự động (cân bằng, hợp lệ).
- **Auth thật**: JWT có hạn + refresh, OAuth Google/Microsoft, quên mật khẩu, multi-role
  (tổ trưởng/admin), thư viện tổ chuyên môn.
- **Export PDF / PPTX** đầy đủ; feedback diff giữ/sửa/bỏ; dashboard analytics.
- **i18n / accessibility audit** sâu hơn.

---

## Gợi ý thứ tự làm tiếp (1 ngày tới)
1. Điền key OpenAI + chạy thật (P0-1) → 2. README (P0-2) → 3. Eval report từ sample_data (P0-4)
→ 4. Cập nhật architecture_diagram.md (P0-3) → 5. Journal/Worklog (P0-5).

Mấy việc dọn dẹp nhỏ (P1: dockerignore, pyproject, 401 handling) làm xen kẽ vì rất nhanh.
