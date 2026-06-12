# EduDraft AI — Hướng dẫn chạy (MVP)

Trợ lý sinh nháp giáo án Hóa học THCS. Backend FastAPI + LangGraph, frontend React/Vite,
DB SQLite, export DOCX. Chi tiết kiến trúc: `MVP_EduDraft_AI_2_Tuan_V2.md` và
`EduDraft_Architecture_theo_Chapter03.md`.

## 1. Backend (FastAPI)

```bash
# Cài deps (lần đầu)
pip install -r requirements.txt

# Bật Postgres (docker-compose) — app cần DB chạy trước
docker compose up -d db

# Chạy server (cổng 8000)
uvicorn src.main:app --reload
```

> Database: MVP dùng **Postgres** qua service `db` trong `docker-compose.yml`
> (user/pass/db = `edudraft`). Local uvicorn nối `localhost:5432`; khi chạy cả
> stack bằng `docker compose up`, backend tự nối host `db`. Muốn quay lại SQLite
> thì đổi `DATABASE_URL=sqlite:///./data/edudraft.db` trong `.env`.

- Server tự tạo bảng SQLite (`data/edudraft.db`) và seed tài khoản demo khi khởi động.
- Tài khoản demo: **demo@edudraft.ai / demo123**.
- Kiểm tra: `GET http://localhost:8000/health`, `GET http://localhost:8000/api/v1/status`.
- Swagger docs: `http://localhost:8000/docs`.

### Cấu hình LLM (`.env`)

- App chạy được **không cần API key**: khi không có key thật hoặc gọi LLM lỗi,
  generator tự rơi về **mock fallback** cho từng nhóm module và đánh dấu `warn`.
- Để có output thật, đặt `OPENAI_API_KEY` (key hợp lệ) và `DEFAULT_MODEL` là model
  OpenAI (mặc định `gpt-4o-mini`). Dùng provider OpenAI-compatible khác thì set thêm
  `OPENAI_BASE_URL`.
- `status` endpoint cho biết `llm_available` và `model` đang dùng.

## 2. Frontend (React + Vite)

```bash
cd frontend
npm install     # lần đầu
npm run dev     # mở http://localhost:5173
```

- Dev server proxy `/api` và `/health` sang backend `:8000` (xem `vite.config.js`),
  nên không cần cấu hình CORS khi dev.
- Build production: `npm run build` (ra thư mục `frontend/dist`).
- Khi deploy tách domain, đặt `VITE_API_URL` trỏ tới backend.

## 3. Luồng demo end-to-end

1. Đăng nhập bằng tài khoản demo.
2. Dashboard → **Tạo bài mới** → nhập thông tin + (tùy chọn) dán tài liệu nguồn.
3. **Tạo & sinh nháp** → vào Editor, generator chạy LangGraph (core → học liệu → quiz)
   + checklist rule-based.
4. Sửa từng module trong Editor → **Lưu draft** (checklist tự tính lại).
5. **Export DOCX** (công thức hóa học hiển thị chỉ số dưới đúng chuẩn, vd H₂SO₄).

## 4. Test

```bash
pytest            # 15 test: API, graph, services
ruff check src tests
```
