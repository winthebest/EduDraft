# Weekly Journal — Team EduDraft AI (C2-App-019)

> Ghi lại mỗi tuần: học được gì, khó khăn gì, quyết định gì, kế hoạch tiếp.
> Thành viên: Phan Võ Trọng Tiển (AI/Full-stack) · Lê Duy Hùng (AI Engineer)

---

## Week 1: 29/05/2026 - 07/06/2026

### Mục tiêu tuần này
- [x] Khởi tạo dự án từ starter template (Cohort 2)
- [x] Chốt ý tưởng & phạm vi sản phẩm
- [x] Hoàn thành tài liệu Gate G1: Brief, PRD, Wireframe

### Đã hoàn thành
- Khởi tạo repo từ template, dựng khung thư mục backend/frontend.
- Viết Brief + PRD đầu tiên + Wireframe UI flow cho Gate G1.
- Thống nhất bài toán: trợ lý sinh giáo án Hóa THPT bám Công văn 5512, export Word.

**Phân công:** Tiển  — khởi tạo repo + viết Brief/PRD/Wireframe; cả nhóm cùng thống nhất ý tưởng & phạm vi.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Phạm vi ban đầu quá rộng, chưa rõ MVP | Thu hẹp về môn Hóa THPT + khung CV 5512 | Phạm vi rõ, khả thi trong thời gian |
| Chưa quen cấu trúc template | Đọc tài liệu hướng dẫn + map vào ý tưởng | Nắm được layout repo |

### Bài học
- Chốt phạm vi hẹp ngay từ đầu giúp các tuần sau tập trung.
- PRD + wireframe sớm giúp cả nhóm hiểu chung một hướng.

### Kế hoạch tuần sau
- [ ] Dựng MVP backend + frontend + agent LangGraph
- [ ] FR-03: sinh giáo án bám khung CV 5512 + export DOCX
- [ ] Pipeline RAG cơ bản (chunking + embedding)

---

## Week 2: 08/06/2026 - 14/06/2026

### Mục tiêu tuần này
- [x] MVP chạy end-to-end (backend + frontend + agent)
- [x] FR-03: sinh giáo án + export DOCX theo CV 5512
- [x] FR-01 quản lý project · FR-16 thư viện template
- [x] RAG pipeline (chunking + ChromaDB)

### Đã hoàn thành
- Dựng MVP: backend FastAPI + frontend React + agent LangGraph cho luồng cơ bản.
- FR-01: bộ sách / tên bài / số tiết + chức năng xóa project.
- FR-03: sinh giáo án bám khung CV 5512 (mục tiêu 3 phần, tiến trình a/b/c/d) + export DOCX đúng layout (I. Mục tiêu / II. Thiết bị / III. Tiến trình + Phụ lục).
- FR-16: thư viện template giáo án CV 5512.
- RAG pipeline: document chunking + ChromaDB (embedding **local** sentence-transformers) — bản đầu chưa ổn nên **revert rồi làm lại sạch** ở nhánh `rag-chunking-clean-v2`.

**Phân công:** Tiển — agent LangGraph, FR-03 + export DOCX, FR-16; Hùng— RAG chunking/ChromaDB + fix chunk index/upsert.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| RAG pipeline bản đầu chưa ổn | Revert rồi làm lại sạch (`rag-chunking-clean-v2`) | Pipeline gọn, dễ bảo trì |
| Chunk index sai, draft upsert lỗi | Sửa chunk indexing + đơn giản hóa luồng upsert | RAG trả đúng chunk |
| ChromaDB lỗi nhiều lần | Sửa cấu hình + xử lý lỗi | Chroma chạy ổn định |

### Bài học
- Tách giáo án thành nhóm module (core / học liệu / quiz) giúp regenerate đúng phần thiếu.
- Export DOCX cần bám sát layout chuẩn ngay từ đầu để khỏi sửa lại nhiều.

### Kế hoạch tuần sau
- [ ] FR-02: upload PDF nguồn + OCR
- [ ] FR-18: nhận diện loại bài
- [ ] Redesign UI login/dashboard + đăng ký tài khoản
- [ ] Dọn tài liệu, gộp kiến trúc về ARCHITECTURE.md

---

## Week 3: 15/06/2026 - 21/06/2026

### Mục tiêu tuần này
- [x] FR-02: upload + OCR PDF nguồn
- [x] FR-18: phân loại loại bài
- [x] Redesign UI + đăng ký tài khoản
- [x] Fix Docker/CI, dọn tài liệu (PRD v1.3)

### Đã hoàn thành
- FR-02: upload PDF nguồn, trích text + OCR PDF scan (ban đầu **gpt-4o**, sau **chuyển sang Azure Document Intelligence** qua các PR `fix-OCR` để ổn định hơn) cho giáo viên rà trước khi lưu.
- FR-18: nhận diện loại bài + direct-injection nguồn.
- UI: redesign login + dashboard shell theo mẫu, đồng bộ theme; thêm đăng ký; đổi click avatar thành menu tài khoản; fix phân trang + lesson form.
- Hạ tầng: fix Docker (cài gói vào home appuser để chạy uvicorn); fix CI ruff I001 import-sort.
- Tài liệu: dọn trùng lặp, gộp kiến trúc về ARCHITECTURE.md; cập nhật PRD v1.3 + phân công task GĐ1.

**Phân công:** Tiển — FR-02/FR-18 backend + OCR, fix Docker, dọn tài liệu/PRD v1.3, redesign UI login/dashboard, đăng ký, menu tài khoản, fix phân trang/lesson form, CI ruff.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Docker không chạy được uvicorn | Cài gói vào home của appuser | Container chạy ổn |
| CI fail ruff I001 (import-sort) | Sửa thứ tự import trong rag/retriever.py | CI xanh |
| Tài liệu trùng lặp, tản mát | Gộp về ARCHITECTURE.md | Tài liệu gọn |

### Bài học
- OCR PDF scan cần model vision đủ mạnh mới đọc tốt.
- Giữ CI xanh (ruff) đỡ tốn thời gian sửa vặt về sau.

### Kế hoạch tuần sau
- [ ] Chuyển tạo giáo án sang flow 10 bước có duyệt giữa chừng
- [ ] Persistent RAG (pgvector) + endpoint nạp kho riêng
- [ ] Observability + tối ưu độ trễ /generate
- [ ] Trang admin + phân quyền

---

## Week 4: 22/06/2026 - 28/06/2026

### Mục tiêu tuần này
- [x] Flow 10 bước có duyệt + wizard + onboarding + preview DOCX
- [x] Persistent RAG (pgvector) · embedding all-in Voyage
- [x] Refactor toàn bộ UI bao gồm Landing/login/dashboard
- [x] Thiết kế phân quyền User/Admin, tạo thêm các features cho 2 roles.
- [x] Tối ưu chi phí/độ trễ generator (gộp call, backoff 429)
- [x] Observability + admin + chống cold-start
- [x] Chuẩn hóa tài liệu deliverable (README, eval/results, pitch)
- [x] Deploy production ổn định + lấy Live URL
- [x] Quay video demo (gồm case guardrail chặn input)
### Đã hoàn thành
- Flow: chuyển tạo giáo án sang flow 10 bước có duyệt; wizard hóa + onboarding coach-mark + preview DOCX trực tiếp; hoàn thiện sync/export/precheck.
- RAG: backend pgvector (cache sống qua restart) qua `VECTOR_BACKEND`; endpoint nạp kho riêng + `Document.status` (persistent RAG Phase 1/3); embedding all-in Voyage (bỏ torch/sentence-transformers); lọc rác OCR + nhận diện warm-up (Phase 4).
- Generator: gộp materials+quiz 1 call + backoff 429/503 + fallback trung thực; sinh ảnh học liệu (DashScope) + rate-limit global chống 429.
- Observability/perf: request-id trace, gộp embed 4 bucket, logging cross-cutting, giảm độ trễ /generate, chạy threadpool tránh block event loop (fix 502 Render).
- Admin/UI: thêm role admin chính(toàn quyền) có thể xem thông tin(giáo án/học liệu), các token, cost,... của user, nhận feedback và reply lại. Thêm role admin phụ (chỉ xem); trang admin + landing page; chuyển UI sang tiếng Việt.
- Deliverable (cuối tuần): refactor cấu trúc `docs/` (gộp `reference/`, `eval/results/`); self-ping + GitHub Actions keep-alive chống cold-start; viết lại README theo template BTC + pitch deck.
- Deploy: thành công , chạy ổn định và sẽ showcase lên nhận feedback.

**Phân công:** Tiển  — RAG persistent/pgvector/Voyage, generator, observability, flow backend, admin, eval + deliverable; Hùng — flow phía FE (khóa cấu trúc bước đồng bộ, ẩn ô phiếu rỗng, tab HS/GV, preview theo bước), Việt hóa UI, nút Log out sidebar, fix UI.

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| 429 rate-limit khi nhiều call LLM | Gộp materials+quiz 1 call + backoff + rate-limit global | Giảm 429, ổn định |
| 502 trên Render (block event loop / RAM) | Chạy /generate trong threadpool + log RAM/provider | Hết 502 |
| Image prod nặng vì torch | Embedding all-in Voyage (API), bỏ torch | Image nhẹ hơn nhiều |
| RAG reset khi Render ngủ | Chuyển sang pgvector (cache sống qua restart) | Kho RAG bền |
| Backend free tier cold-start | Self-ping nội bộ + cron GitHub Actions ping /health | Giữ ấm instance |

### Bài học
- Free tier (Qwen RPM, Render sleep) là ràng buộc lớn — phải thiết kế backoff / rate-limit / keep-alive ngay từ đầu.
- Số liệu chi phí phải **đo thật** (usage_events) rồi mới đưa vào pitch — tránh lệch với bằng chứng eval.
- Tách tài liệu deliverable đúng chuẩn (`eval/results`, `reference/`) giúp dễ chấm Gate.

### Kế hoạch tuần sau
- [ ] Bỏ mock fallback thầm lặng ở production (báo lỗi trung thực)
- [ ] Thu thập user rating thật cho phần Evaluation
- [ ] Thu nhập feedback từ các bạn, cải thiện product

---

## Week 5: 29/06/2026 - 05/07/2026

### Mục tiêu tuần này
- [x] Gia cố chống 429/503 (rate-limit per-model, one-shot resilience)
- [x] Tổ chuyên môn (chia sẻ/duyệt giáo án nội bộ, chat/mã mời)
- [x] PDF content validation (kiểm nội dung sau OCR, chặn tài liệu lạc môn)
- [x] Ổn định luồng soạn bài + gọn UX cho beta
- [x] QuizEditor thân thiện · SelectMenu · quên mật khẩu

### Đã hoàn thành
- Resilience LLM: cấu hình rate limit (`LLM_MAX_RPM`/`LLM_MAX_CONCURRENCY`), giảm tải Pro one-shot (tách `CORE_MODEL` + cap regen core), Retry-After + timeout slot + guard endpoint `/generate`; bật lại "sinh nhanh toàn bộ" sau khi gia cố; cuối tuần chuyển hẳn sang **rate limiter per-model** (thay cổng global) + throttle `call_vision`.
- Tổ chuyên môn: redesign chat/mã mời/danh sách + căn vai trò & icon; tổ trưởng duyệt yêu cầu vào tổ bằng mã mời.
- PDF validation: kiểm nội dung PDF sau OCR bằng LLM (verdict **mềm**, không chặn cứng) + chặn soạn bài khi tài liệu nguồn không phải môn Hóa (verdict **chắc chắn**); tách model riêng cho bước đánh giá (`EVALUATOR_MODEL`).
- Editor/UX: QuizEditor thay JSON thô, clamp số câu/nhiệm vụ học liệu 1..10, streaming khung 2 đợt + sinh học liệu per-item (hiện dần), combobox chọn/nhập tên bài + khóa bộ sách KNTT, guardrail cảnh báo dây chuyền + nút Cập nhật khung, slides + SSE streaming + model thinking cho cổng gác.
- App/infra: phân trang admin, OCR bền qua điều hướng, bắt buộc nguồn SGK, hiển thị giờ Việt Nam (Asia/Ho_Chi_Minh), auth băm PBKDF2 ra threadpool + tinh chỉnh pool DB, nhả DB session khi gọi LLM + khóa tạo bài khi đang generate, khai báo rate-limit (conc=2/rpm=8) + `ADMIN_EMAIL`/`ADMIN_PASSWORD` trên Render.

**Phân công:** Tiển — resilience LLM (per-model limiter), tổ chuyên môn, PDF validation, ổn định luồng soạn bài, streaming, infra/admin; Hùng — QuizEditor, SelectMenu (fix overlap), quên mật khẩu, settings khối lớp 10/11/12, landing CTA đăng ký, lesson-form OCR lock + fix đường dẫn hook, export PDF đánh dấu đã xuất, các fix editor (nút Sửa/Duyệt thẳng hàng, sticky cột hành động).

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| 429/503 khi Pro one-shot nặng | Tách `CORE_MODEL` + cap regen + Retry-After + rate limiter per-model | Ổn định, bật lại được one-shot |
| Tài liệu nguồn lạc môn (không phải Hóa) | LLM kiểm nội dung sau OCR + verdict chắc chắn chặn | Tránh sinh giáo án sai môn |
| Slot LLM chờ vô hạn gây treo request | Timeout slot + fail-open (`LLM_SLOT_ACQUIRE_TIMEOUT`) | Không kẹt request |

### Bài học
- Rate limit theo **từng model** (trần DashScope là per-model) hiệu quả hơn một cổng global.
- Verdict **mềm** (cảnh báo, để GV tự quyết) vừa an toàn vừa không cản trở người dùng.

### Kế hoạch tuần sau
- [ ] Tái cấu trúc repo theo layout deliverable
- [ ] Citation nguồn theo từng ô khung + embedding DashScope v4
- [ ] Slide Studio: sinh bộ slide HTML từ giáo án
- [ ] Chuẩn hóa type hints/docstring toàn `src`

---

## Week 6: 06/07/2026 - 07/07/2026

### Mục tiêu tuần này
- [x] Tái cấu trúc repo theo layout deliverable
- [x] Citation nguồn theo từng ô khung + embedding DashScope v4
- [x] Chuẩn hóa type hints 100% + docstring + ruff format
- [x] Thử Slide Studio rồi quyết định **gỡ khỏi phạm vi beta**

### Đã hoàn thành
- Repo: tái cấu trúc theo layout deliverable; xóa `presentation/` (pitch deck đã có ở `docs/pitch-deck.pdf`); fix ruff F841 (biến `documents` không dùng).
- RAG citation: trích dẫn nguồn theo **từng ô khung** (Method B — truy hồi ngược) + chuyển embedding sang **DashScope `text-embedding-v4`** (free 1M token, chung key Qwen).
- Chất lượng code: type hints 100% + docstring public API + ruff format toàn `src`.
- Editor: refactor bỏ panel "Nguồn của khung" ở màn Duyệt khung cho gọn.
- Slide Studio (thử nghiệm): dựng bộ sinh slide bài giảng HTML từ giáo án (registry template + các mức AI), **nhưng sau đó gỡ khỏi sản phẩm** — xóa toàn bộ `frontend/src/slides/*` + `SlideStudio.jsx`, tắt cờ `FEATURE_SLIDES=false` để tập trung cho beta.

**Phân công:** Tiển — toàn bộ (repo refactor, citation + đổi embedding, chuẩn hóa code, thử & gỡ Slide Studio).

### Khó khăn & Giải pháp
| Khó khăn | Giải pháp | Kết quả |
|----------|-----------|---------|
| Voyage tốn phí + cần key riêng | Chuyển embedding sang DashScope v4 (free, chung key Qwen) | Giảm phụ thuộc & chi phí |
| Slide Studio phình phạm vi, chưa cần cho beta | Gỡ khỏi sản phẩm (xóa `slides/*`, tắt `FEATURE_SLIDES`) | Sản phẩm gọn, tập trung soạn giáo án |

### Bài học
- Gom evidence + chuẩn layout deliverable sớm giúp đóng gói nộp nhanh.
- Chung một key cho cả LLM và embedding (DashScope) đơn giản hóa cấu hình.
- Dám **cắt tính năng thử nghiệm** (Slide Studio) để giữ phạm vi beta gọn, đúng trọng tâm.

### Kế hoạch tuần sau
- [ ] Thu thập feedback beta từ giáo viên
- [ ] Chốt evidence evaluation cuối (`eval/results/`)
- [ ] Bỏ mock fallback thầm lặng ở production (báo lỗi trung thực)

---
