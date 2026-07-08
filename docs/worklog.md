# Worklog — Team EduDraft AI (C2-App-019)

> Ghi lại công việc theo ngày: ai làm gì, kết quả gì. Thành viên: **Tiển** (Phan Võ Trọng Tiển — AI/Full-stack) · **Hùng** (Lê Duy Hùng — AI Engineer).
> Trạng thái: ✅ Done · 🔄 WIP · ❌ Blocked. Thời gian là ước lượng.

---

## 2026-05-29 — Khởi tạo

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Khởi tạo repo từ starter template (Cohort 2) | ✅ Done | Repo skeleton | 1h |

**Tổng kết ngày:** Dựng nền repo từ template khóa học.

---

## 2026-06-07 — Gate G1: tài liệu

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Khởi tạo dự án từ template + resolve merge conflicts | ✅ Done | Khung backend/frontend | 2h |
| Tiển | Viết Brief + PRD + Wireframe cho Gate G1 | ✅ Done | `docs/` brief/PRD/wireframe | 3h |

**Tổng kết ngày:** Chốt ý tưởng trợ lý soạn giáo án Hóa CV 5512; hoàn thành tài liệu G1.

---

## 2026-06-10 → 06-11 — Plan & mock

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Upload plan + cập nhật hướng dẫn xây giai đoạn đầu | ✅ Done | Tài liệu kế hoạch | 2h |
| Tiển | Mock data cho user profile API (PR #1) | ✅ Done | API mock | 1.5h |

**Tổng kết ngày:** Lên kế hoạch giai đoạn đầu + dựng mock data để FE/BE làm song song.

---

## 2026-06-12 → 06-13 — MVP + RAG pipeline

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Backend + frontend + agent LangGraph cho MVP (PR #2) | ✅ Done | MVP end-to-end | 4h |
| Hùng | RAG document chunking + rag pipeline (PR #3–#8) | ✅ Done | Chunking + upsert | 4h |
| Hùng | Revert pipeline bản đầu, làm lại sạch (`rag-chunking-clean-v2`) | ✅ Done | Pipeline gọn | 2h |
| Hùng | Fix chunk index + đơn giản hóa upsert + fix ChromaDB (PR #9–#11) | ✅ Done | RAG trả đúng chunk | 3h |

**Tổng kết ngày:** MVP chạy được; RAG pipeline bản đầu chưa ổn nên revert làm lại, chốt ở ChromaDB + embedding local.

---

## 2026-06-15 — FR-16 / FR-03 / FR-01

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | FR-16: thư viện template giáo án CV 5512 (PR #12) | ✅ Done | Template library | 2h |
| Tiển | FR-03: sinh giáo án bám khung CV 5512 (mục tiêu 3 phần + a/b/c/d) (PR #13) | ✅ Done | Giáo án đúng khung | 3h |
| Tiển | FR-03: export DOCX theo layout CV 5512 (I/II/III + Phụ lục) | ✅ Done | File Word chuẩn | 2.5h |
| Tiển | FR-01: bộ sách/tên bài/số tiết + xóa project (PR #14) | ✅ Done | Quản lý project | 1.5h |

**Tổng kết ngày:** Chạy trọn luồng sinh giáo án CV 5512 và export DOCX; quản lý project cơ bản.

---

## 2026-06-16 — FR-02 / FR-18 / OCR

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | PRD v1.3 + phân công task GĐ1, gỡ tài liệu cũ | ✅ Done | `docs/reference/PRD` | 1h |
| Tiển | FR-02: upload PDF nguồn + trích text để GV rà trước khi lưu (PR #15) | ✅ Done | Upload + extract | 2.5h |
| Tiển | FR-02+FR-18: OCR PDF scan (gpt-4o) + nhận diện loại bài + redesign form + direct-injection nguồn (PR #16) | ✅ Done | OCR + classify | 3h |

**Tổng kết ngày:** Có luồng nạp tài liệu nguồn (upload/OCR) + đề xuất loại bài.

---

## 2026-06-17 → 06-18 — UI auth + Docker/eval

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Hùng | Fix lesson form + thêm đăng ký (register) (PR #17, #18) | ✅ Done | Form + register | 2.5h |
| Tiển | Redesign login + dashboard shell, đồng bộ theme xanh (PR #19) | ✅ Done | UI mới | 3h |
| Tiển | Architecture diagram + gộp tài liệu về ARCHITECTURE.md (PR #20) | ✅ Done | Kiến trúc gọn | 1.5h |
| Hùng | Fix login (PR #21) | ✅ Done | Login ổn | 1h |
| Tiển | Thêm eval evidences + bổ sung đường dẫn (PR #22, #23) | ✅ Done | Evidence bản đầu | 1.5h |

**Tổng kết ngày:** Hoàn thiện auth + UI login/dashboard; dọn tài liệu kiến trúc; đặt nền evidence.

---

## 2026-06-22 — Deploy prep + tối ưu generate

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Hùng | Topbar → menu tài khoản, fix phân trang, fix CI ruff I001 (PR #24, #27, #28) | ✅ Done | UI + CI xanh | 2h |
| Tiển | Chuẩn bị deploy Vercel (FE) + Render (BE) + Supabase; render.yaml | ✅ Done | Cấu hình deploy | 2.5h |
| Tiển | RAG buckets + few-shot exemplar + format mục II/III + phiếu học tập (PR #26) | ✅ Done | Chất lượng giáo án | 3h |
| Tiển | Fix Docker (cài gói vào home appuser) + /generate threadpool chống 502 (PR #31, #33) | ✅ Done | Container + hết block loop | 2.5h |
| Tiển | Embedding all-in Voyage, bỏ torch/sentence-transformers (PR #35) | ✅ Done | Image nhẹ hơn | 2h |

**Tổng kết ngày:** Sẵn sàng deploy; nâng chất lượng giáo án (buckets/few-shot); gỡ nút thắt 502 và image nặng.

---

## 2026-06-23 — Persistent RAG + observability

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | RAG ephemeral → persistent cache per-project (Mức 1) | ✅ Done | Cache bền | 2.5h |
| Tiển | Observability: request-id trace + logging cross-cutting + gộp embed 4 bucket | ✅ Done | Trace + giảm độ trễ | 2.5h |
| Tiển | Đo RAG retrieval thật (Voyage+Chroma) + report (PR #38) | ✅ Done | `eval` retrieval report | 2h |
| Tiển | Chunking: gộp bảng HTML OCR, lọc rác `<td>`/☒, nhận diện warm-up (PR #39) | ✅ Done | Chunk sạch | 2h |
| Tiển | Generator: gộp materials+quiz 1 call + backoff 429/503 + fallback trung thực (PR #40) | ✅ Done | Ít 429, rẻ hơn | 2h |
| Tiển | Backend pgvector qua `VECTOR_BACKEND` + endpoint nạp kho + `Document.status` (PR #41) | ✅ Done | RAG sống qua restart | 2.5h |

**Tổng kết ngày:** RAG chuyển sang persistent/pgvector; observability + tối ưu chi phí/độ trễ generator; chunk OCR sạch hơn.

---

## 2026-06-24 → 06-25 — Flow 10 bước + wizard

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Chuyển tạo giáo án sang flow 10 bước có duyệt giữa chừng | ✅ Done | Flow từng bước | 3h |
| Hùng | Sidebar Log out, Login tiếng Việt, bỏ "Ghi nhớ đăng nhập" + validate ô trống (PR #43–#46) | ✅ Done | UI login VN | 2.5h |
| Tiển | Sinh ảnh học liệu (DashScope) + rate-limit global chống 429 | ✅ Done | Học liệu có ảnh | 2h |
| Tiển | Wizard hóa flow + onboarding coach-mark + preview DOCX + sync/export/precheck (PR #47) | ✅ Done | Flow hoàn chỉnh | 3.5h |
| Tiển | Preview theo bước, tab HS/GV, khóa cấu trúc bước đồng bộ, fix build Vercel | ✅ Done | UX flow | 2h |

**Tổng kết ngày:** Flow 10 bước có duyệt + wizard/onboarding/preview; học liệu kèm ảnh; rate-limit chống 429.

---

## 2026-06-26 → 06-27 — Admin + landing

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Hùng | Fix tiếng Việt + fix button input | ✅ Done | UI VN | 1h |
| Tiển | Trang admin + landing page + component UI mới + điều chỉnh flow (PR #48) | ✅ Done | Admin + landing | 3.5h |
| Tiển | Role admin phụ (chỉ xem) + refactor lesson_routes + deploy + test (PR #49) | ✅ Done | Phân quyền | 2.5h |
| Tiển | Thông báo sinh bài toàn cục + chuông/âm báo + khóa thông tin khi có file + dialog xóa (PR #51) | ✅ Done | UX thông báo | 2h |
| Hùng | Nút Nâng cấp Pro → toast + fix khung chồng ở ô tìm kiếm/lọc (PR #50) | ✅ Done | Fix UI | 1h |

**Tổng kết ngày:** Có trang admin + phân quyền (admin chính/phụ); landing page; UX thông báo sinh bài toàn cục.

---

## 2026-06-28 — Deliverable chuẩn hóa

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Fix route DELETE 204 trả Response (FastAPI 0.115 CI) (PR #52) | ✅ Done | CI xanh | 0.5h |
| Tiển | Refactor docs → `docs/reference` + `eval/results`, dọn file thừa | ✅ Done | Tài liệu gọn | 2h |
| Tiển | Self-ping + GitHub Actions keep-alive chống cold-start Render | ✅ Done | Giữ ấm instance | 1.5h |
| Tiển | Viết lại README theo template BTC + JOURNAL 4 tuần + pitch deck PDF | ✅ Done | Deliverable | 2.5h |
| Tiển | Fix auth (/ luôn hiện Landing) + 3 tài liệu mẫu SGK Hóa 10 (Cánh Diều) (PR #56) | ✅ Done | Landing + mẫu SGK | 2h |

**Tổng kết ngày:** Chuẩn hóa bộ deliverable (README/JOURNAL/pitch/eval); chống cold-start; thêm tài liệu mẫu cho GV chưa có file.

---

## 2026-06-29 → 06-30 — Resilience 429/503 + QuizEditor + slides

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Hùng | Rate limit LLM (`LLM_MAX_RPM/CONCURRENCY`) + giảm tải Pro one-shot (`CORE_MODEL` + cap regen) (PR #58) | ✅ Done | Chống 429/503 | 3h |
| Hùng | HM3+HM4: Retry-After + timeout slot + guard `/generate`; bật lại one-shot | ✅ Done | Ổn định tải | 2.5h |
| Hùng | Clamp số câu học liệu 1..10 + QuizEditor thay JSON thô (PR #59, #61) | ✅ Done | Editor thân thiện | 2.5h |
| Tiển | Slides + SSE streaming + model thinking cho cổng gác review_skeleton | ✅ Done | Streaming + slides | 3h |
| Tiển | Guardrail cảnh báo dây chuyền + nút Cập nhật khung | ✅ Done | An toàn editor | 1.5h |

**Tổng kết ngày:** Gia cố chống 429/503 (per-model + one-shot resilience); QuizEditor; nền slides + SSE streaming + model thinking cho cổng gác.

---

## 2026-07-02 → 07-03 — Bỏ one-shot + landing/editor

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Hùng | Bỏ "sinh toàn bộ" (one-shot), chỉ giữ "sinh từng bước" + SelectMenu dropdown (PR #65, #66) | ✅ Done | Flow gọn | 2h |
| Tiển | Toolbar A4 + dropdown "Chỉnh sửa nâng cao"; đổi "sinh"→"tạo" cho thân thiện | ✅ Done | Editor thân thiện | 2h |
| Tiển | Landing: video demo + hero căn giữa + kicker Be Vietnam Pro; OCR mặc định `qwen-vl-max` (PR #67) | ✅ Done | Landing hoàn chỉnh | 2.5h |
| Tiển | Duyệt học liệu optimistic + chip cảnh báo dạng card; fix OCR `OCR_ENGINE=qwen` (PR #68) | ✅ Done | UX duyệt học liệu | 2h |
| Tiển | Fix ruff UP038 + skip test voyageai khi import vỡ trong CI (PR #70, #71) | ✅ Done | CI xanh | 1h |

**Tổng kết ngày:** Chốt luồng "sinh từng bước" (bỏ one-shot); hoàn thiện landing + editor; OCR mặc định Qwen vision.

---

## 2026-07-04 — Ổn định beta

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Nhả DB session khi gọi LLM + khóa tạo bài mới lúc đang generate | ✅ Done | Hết nghẽn DB | 2h |
| Tiển | Render rate-limit (conc=2/rpm=8) + `ADMIN_EMAIL/PASSWORD` vào Blueprint | ✅ Done | Cấu hình prod | 1h |
| Tiển | Auth: offload băm PBKDF2 ra threadpool + tinh chỉnh pool DB | ✅ Done | Login nhanh | 1.5h |
| Tiển | Fix schema `""`→`[]` cho LessonDraft (hết 500 generate-skeleton) + chặn tài liệu lạc môn (PR #81, #83) | ✅ Done | Hết 500 + guard môn | 2h |
| Hùng | Quên mật khẩu + export PDF đánh dấu "đã xuất" + fix SelectMenu overlap (PR #77, #85, #86) | ✅ Done | Auth + export | 2.5h |

**Tổng kết ngày:** Ổn định luồng soạn bài cho beta (DB session, auth, schema fix); quên mật khẩu + export PDF.

---

## 2026-07-05 — Tổ chuyên môn + PDF validation

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Redesign tổ chuyên môn (chat/mã mời/danh sách) + tổ trưởng duyệt vào tổ bằng mã mời (PR #89) | ✅ Done | Tổ chuyên môn | 3h |
| Tiển | Phân trang admin + OCR bền qua điều hướng + bắt buộc nguồn SGK + fix đổi mật khẩu (PR #97) | ✅ Done | App ổn định | 2.5h |
| Tiển | Kiểm nội dung PDF sau OCR bằng LLM (verdict mềm) + chặn soạn bài khi tài liệu không phải Hóa | ✅ Done | PDF content validation | 3h |
| Tiển | Tách `EVALUATOR_MODEL` + giờ Việt Nam + rate limiter per-model + throttle `call_vision` + streaming khung 2 đợt + combobox tên bài | ✅ Done | Config + streaming | 3h |
| Hùng | Lesson-form OCR lock + fix hook path/cwd + settings khối lớp 10/11/12 + landing CTA đăng ký + fix editor nút Sửa/Duyệt/sticky (PR #91–#96) | ✅ Done | Nhiều fix UI | 3h |

**Tổng kết ngày:** Tổ chuyên môn hoàn chỉnh; PDF content validation (verdict mềm + chặn lạc môn); rate limiter per-model; nhiều fix UI.

---

## 2026-07-06 → 07-07 — Deliverable + citation + Slide Studio

| Member | Task | Status | Output | Time |
|--------|------|--------|--------|------|
| Tiển | Tái cấu trúc repo theo layout deliverable + xóa `presentation/` + fix ruff F841 | ✅ Done | Repo gọn | 2h |
| Tiển | Trích dẫn nguồn theo từng ô khung (Method B) + embedding DashScope `text-embedding-v4` | ✅ Done | Citation + embedding v4 | 3h |
| Tiển | Type hints 100% + docstring public API + ruff format toàn `src` | ✅ Done | Chất lượng code | 2h |
| Tiển | Slide Studio (thử nghiệm): dựng bộ sinh slide HTML từ giáo án (registry template + mức AI) | ✅ Done | Prototype | 3h |
| Tiển | **Gỡ Slide Studio khỏi sản phẩm**: xóa `frontend/src/slides/*` + `SlideStudio.jsx`, tắt `FEATURE_SLIDES=false` | ✅ Done | Cắt phạm vi beta | 0.5h |
| Tiển | Refactor bỏ panel "Nguồn của khung" ở màn Duyệt khung | ✅ Done | UI gọn | 0.5h |

**Tổng kết ngày:** Chuẩn layout deliverable; citation nguồn từng ô + đổi embedding sang DashScope v4; chuẩn hóa type hints/docstring. **Slide Studio dựng thử rồi gỡ khỏi sản phẩm** để tập trung cho beta.

---

<!-- Format: copy block trên cho mỗi ngày làm việc -->
