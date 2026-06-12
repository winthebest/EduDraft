# EduDraft AI — Chi tiết công việc theo giai đoạn (Toán THPT, PA0)

**Ngày lập:** 10/06/2026 · **Căn cứ:** [edudraft-demo-plan.md](edudraft-demo-plan.md) (bản cập nhật 10/06/2026) · PRD v1.1

**Cách dùng file này:** mỗi giai đoạn có Mục tiêu → Đầu việc chi tiết (tick ✅ khi xong) → Definition of Done → Rủi ro riêng. Không chuyển giai đoạn khi DoD chưa đạt — trừ khi chủ động cắt theo thứ tự ở mục 11 của plan.

## Tổng quan tiến độ

| Giai đoạn | Thời lượng | Nội dung chính | Trạng thái |
|---|---|---|---|
| GĐ 0 — Chuẩn bị nền | Hôm nay (nửa buổi) | Repo/CI khớp stack, Supabase, synthetic data, chốt schema | ⬜ |
| GĐ 1 — Khung end-to-end | Ngày 1 | Auth, DB, form nhập, FastAPI skeleton | ⬜ |
| GĐ 2 — Pipeline generate | Ngày 2 | Generate từng module + editor + test công thức | ⬜ |
| GĐ 3 — Review & export & deploy | Ngày 3 | Checker, review panel, DOCX, Live URL | ⬜ |
| GĐ 4 — Hoàn thiện demo | Ngày 4 | Fallback, kịch bản, diễn tập, deliverables BTC | ⬜ |
| GĐ 5 — Sau demo (PA0→PA2) | Sau demo | Queue, pgvector, upload thật, RLS, eval | ⬜ |

**Phân vai gợi ý** (nếu team 3 người): **BE** = FastAPI/AI trong `src/`, **FE** = Next.js/Supabase client, **Data** = synthetic data, prompt, kịch bản demo. Nếu ít người hơn, gộp Data vào BE và cắt stretch goal từ đầu.

**Quyết định phân chia trách nhiệm hệ thống (áp dụng mọi giai đoạn):**
- **Frontend (Next.js + supabase-js):** auth, CRUD projects, đọc source_documents/outputs trực tiếp từ Supabase.
- **Backend (FastAPI trong `src/`):** chỉ 3 nhóm việc AI — generate, quality check, export DOCX. Ghi kết quả vào Supabase bằng service-role key.
- Nhờ vậy backend không phải làm session/middleware auth cho demo; chỉ cần nhận `project_id`/`output_id`.

---

## Giai đoạn 0 — Chuẩn bị nền (hôm nay, ~3–4 giờ)

**Mục tiêu:** repo khớp với kiến trúc đã chốt, hạ tầng và dữ liệu sẵn sàng để ngày 1 chỉ tập trung code tính năng.

### 0.1 Repo & CI (BE — ~45 phút)

- [ ] Sửa [requirements.txt](requirements.txt): bỏ `langchain-openai`; thêm `anthropic`, `python-docx`, `supabase` (Python client). Giữ `langchain`/`langgraph` chỉ nếu thực sự dùng — nếu không, bỏ luôn cho sạch dependency.
- [ ] Sửa [.github/workflows/ci.yml](.github/workflows/ci.yml): đổi env `OPENAI_API_KEY: test-key` → `ANTHROPIC_API_KEY: test-key`.
- [ ] Cập nhật [src/config.py](src/config.py) (pydantic-settings) với các biến: `ANTHROPIC_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `APP_ENV`, `DEMO_MODE` (bool, mặc định false).
- [ ] Tạo `.env.example` liệt kê đúng các biến trên (không chứa giá trị thật).
- [ ] Cập nhật [src/services/llm.py](src/services/llm.py): client Anthropic + 1 hàm `call_claude(system, user, json_schema) -> dict` dùng chung cho generate và checker.
- [ ] Push lên branch, xác nhận **CI xanh** trước khi làm tiếp.

### 0.2 Supabase (FE — ~45 phút)

- [ ] Tạo project Supabase, bật Auth email/password, tắt email confirmation (đỡ vướng khi tạo tài khoản demo).
- [ ] Chạy SQL tạo 4 bảng `profiles`, `projects`, `source_documents`, `outputs` (nguyên văn mục 6 của plan).
- [ ] Tạo 2 tài khoản demo: 1 giáo viên (`teacher`), 1 tổ trưởng (`lead`) + bản ghi `profiles` tương ứng.
- [ ] Lưu URL + anon key + service-role key vào `.env` của hai bên (FE dùng anon, BE dùng service-role). **Không commit `.env`.**

### 0.3 Synthetic data — Toán THPT lớp 10 (Data — ~1 giờ, sinh bằng Claude)

- [ ] 2–3 tài liệu bài học **tự viết** lớp 10: hàm số bậc hai (đồ thị, đỉnh, trục đối xứng, GTLN/GTNN) và/hoặc phương trình bậc hai (Δ, định lý Vi-ét). Không copy SGK. Mỗi tài liệu 600–1000 chữ, chia section có đánh số để `source_refs` trỏ được (vd. `doc1#muc2`).
- [ ] 1 mẫu giáo án chuẩn dạng JSON, section theo CV 5512: `muc_tieu`, `khoi_dong`, `hinh_thanh_kien_thuc`, `luyen_tap`, `van_dung`, `danh_gia`, `bai_tap_ve_nha`, `kho_khan_du_kien`.
- [ ] 1 rubric 6–8 tiêu chí map vào nhóm kiểm tra bảng 5.4.1 PRD — trong đó **cố ý có tiêu chí "Có bài tập về nhà"** (phục vụ kịch bản demo fail→pass).
- [ ] Viết `scripts/seed_synthetic.py` insert toàn bộ vào `source_documents` (doc_type: `lesson_material` | `template` | `rubric`), chạy được lặp lại (xoá-rồi-insert).
- [ ] **Quy ước công thức chốt ngay từ data:** chỉ Unicode thuần (`x²`, `√`, `Δ`, `≥`, `±`, `f(x)`), không LaTeX. Synthetic data viết đúng quy ước này thì model sẽ bắt chước.

### 0.4 Chốt schema & stub (BE — ~45 phút)

- [ ] Khai báo Pydantic models trong [src/models/schemas.py](src/models/schemas.py): `ModuleOutput` (theo JSON mục 7 plan), `ChecklistResult`, `CriterionResult`, `FormatSimilarity`.
- [ ] Chốt danh sách + thứ tự module generate: `muc_tieu` → `khoi_dong` → `hinh_thanh_kien_thuc` → `luyen_tap_van_dung` → `worksheet` → `quiz` → `dap_an`.
- [ ] Tạo 4 stub trong `src/services/`: `retrieve_context.py`, `generate_module.py`, `check_quality.py`, `build_docx.py` — mỗi file có signature + docstring + `raise NotImplementedError`, kèm test khung trong `tests/`.
- [ ] Tạo frontend: `npx create-next-app` vào thư mục `web/` (App Router, TS, Tailwind); cài `@supabase/supabase-js`, `@supabase/ssr`.

### Definition of Done — GĐ 0

- CI xanh trên branch làm việc.
- Đăng nhập Supabase được bằng tài khoản demo (test qua Supabase dashboard là đủ).
- Chạy `scripts/seed_synthetic.py` xong, query thấy đủ tài liệu + template + rubric.
- 4 stub + Pydantic schemas đã merge; team nhìn cùng một hợp đồng dữ liệu.

### Rủi ro GĐ 0

| Rủi ro | Cách đỡ |
|---|---|
| Mất thời gian tranh luận schema | Lấy nguyên JSON mục 7 của plan làm chuẩn, chỉ sửa khi vướng thực tế |
| Synthetic data viết quá dài | Mỗi tài liệu ≤ 1000 chữ; tổng context stuffing phải vừa 1 prompt |

---

## Giai đoạn 1 — Khung end-to-end (Ngày 1)

**Mục tiêu:** đi xuyên được luồng đăng nhập → tạo project → thấy tài liệu nguồn đúng, với backend FastAPI đã có khung endpoint (chưa cần AI thật).

### 1.1 Backend (BE)

- [ ] Khung endpoint trong [src/api/routes.py](src/api/routes.py):
  - `GET /health` — cho deploy check.
  - `POST /api/projects/{project_id}/generate` — stub: trả modules giả từ fixture để FE làm UI song song.
  - `POST /api/outputs/{output_id}/check` — stub tương tự.
  - `GET /api/outputs/{output_id}/export` — stub trả file DOCX rỗng có tiêu đề.
- [ ] Kết nối Supabase Python client bằng service-role key (đọc `source_documents`, ghi `outputs`).
- [ ] Bật CORS cho origin của `web/` (localhost:3000 + domain Vercel sau này).
- [ ] Test pytest: schemas validate đúng/sai, endpoint trả đúng shape. Ruff pass.

### 1.2 Frontend (FE)

- [ ] Trang đăng nhập email/password (supabase-js) + middleware bảo vệ route.
- [ ] Dashboard: danh sách projects của user, nút "Tạo giáo án mới".
- [ ] **Form nhập ngữ cảnh** theo Phụ lục B PRD: lớp (10/11/12), chủ đề/unit, mục tiêu, kỹ năng trọng tâm (multi-select), thời lượng (mặc định 45'), đặc điểm lớp học. Submit → insert `projects`.
- [ ] Sau khi tạo project: hiển thị danh sách tài liệu nguồn khớp `grade` + `unit` (query `source_documents`) — đây là bằng chứng "grounding" để nói trong demo.
- [ ] Khung trang workspace (3 vùng: form tóm tắt · các khối giáo án · nút generate) — dùng dữ liệu stub từ BE.

### 1.3 Data (Data)

- [ ] Rà lại synthetic data sau khi nhìn UI thật: tiêu đề tài liệu hiển thị có tự nhiên không, metadata lớp/unit khớp options trong form không.
- [ ] Viết draft prompt cho `generate_module` (system + per-module instruction) để ngày 2 chỉ việc tinh chỉnh.

### Definition of Done — GĐ 1

- Đăng nhập được; tạo project từ form; tài liệu nguồn hiện đúng theo lớp/unit.
- Bấm generate trên UI → modules giả hiện ra (chứng minh dây FE–BE–DB đã thông).
- CI xanh.

### Rủi ro GĐ 1

| Rủi ro | Cách đỡ |
|---|---|
| Sa đà làm đẹp dashboard | Dashboard chỉ cần list + nút tạo; cái đẹp dồn cho workspace và review panel |
| Vướng Supabase SSR/cookie trong Next.js | Dùng mẫu chính thức `@supabase/ssr`; nếu vướng quá 1 giờ → chuyển client-side auth đơn thuần, demo không cần SSR |

---

## Giai đoạn 2 — Pipeline generate (Ngày 2)

**Mục tiêu:** bấm generate → các module Toán lớp 10 hiện dần, nội dung bám tài liệu nguồn, sửa và lưu được từng khối. Đây là ngày nặng nhất.

### 2.1 Backend (BE)

- [ ] `retrieve_context(project) -> str`: query `source_documents` theo `grade` + `unit` (doc_type `lesson_material`), ghép nguyên văn kèm nhãn `[doc_id#section]` để model trích `source_refs`. **Giữ đúng signature này — PA2 chỉ thay ruột bằng pgvector.**
- [ ] `generate_module(project, module_name, context, prev_modules) -> ModuleOutput`: gọi Claude, ép trả JSON đúng schema (tool use / structured output); truyền các module đã sinh trước đó để nội dung nhất quán.
- [ ] System prompt chốt cứng: (1) nội dung Toán dùng ký hiệu Unicode thuần, **cấm LaTeX/MathML**; (2) ghi chú sư phạm bằng tiếng Việt; (3) chỉ dùng kiến thức trong context, mỗi hoạt động ghi `source_refs`; (4) đúng cấu trúc CV 5512.
- [ ] Endpoint `POST /api/projects/{id}/generate`: tạo bản ghi `outputs` trạng thái `draft`, chạy tuần tự từng module, **ghi dần vào `outputs.modules` (jsonb) sau mỗi module xong**.
- [ ] Endpoint `GET /api/outputs/{id}` (hoặc FE đọc thẳng Supabase): trả modules hiện có + module đang sinh — FE polling mỗi ~2 giây. Không làm SSE/WebSocket.
- [ ] Lưu `model`, `prompt_version`, `token_cost` vào `outputs` ngay từ call đầu tiên.
- [ ] Retry 1 lần khi JSON parse fail; nếu vẫn fail → đánh dấu module lỗi, các module sau vẫn chạy tiếp.

### 2.2 Frontend (FE)

- [ ] Workspace hiển thị 7 khối theo thứ tự; mỗi khối có 3 trạng thái: chờ · "đang sinh..." (skeleton) · hoàn thành.
- [ ] Polling output, render khối ngay khi xong — hiệu ứng "hiện dần" chính là cảm nhận tốc độ của demo.
- [ ] Mỗi khối: textarea sửa nội dung + nút lưu (update `outputs.modules`). Hiển thị `source_refs` dạng badge nhỏ dưới mỗi khối — điểm nhấn grounding khi demo.
- [ ] Hiển thị lỗi từng khối + nút "Sinh lại khối này".

### 2.3 Kiểm thử bắt buộc cuối ngày (cả team — không được bỏ)

- [ ] Generate trọn bộ ≥ 2 lần với chủ đề hàm số bậc hai: kiểm tra công thức (`x²`, `Δ`, `√`, dấu `≥`) hiển thị đúng trên UI.
- [ ] Kiểm tra ngôn ngữ: nội dung Toán không lẫn tiếng Anh, ghi chú sư phạm tiếng Việt tự nhiên.
- [ ] Đo thời gian mỗi module — nếu module nào > 30 giây, rút gọn prompt hoặc tách nhỏ.

### Definition of Done — GĐ 2

- Bấm generate → các module hiện dần; sửa và lưu được từng khối; công thức hiển thị đúng.
- Output có `source_refs` trỏ về tài liệu seed.
- CI xanh; prompt đã đóng băng version (`prompt_version` ghi vào DB).

### Rủi ro GĐ 2

| Rủi ro | Cách đỡ |
|---|---|
| Model trả JSON sai schema lác đác | Ép schema bằng tool use; retry 1 lần; khối lỗi có nút sinh lại |
| Tổng thời gian 7 module quá dài (> 3 phút) | Gộp `worksheet`+`quiz`+`dap_an` thành ít call hơn, hoặc giảm độ dài yêu cầu mỗi khối |
| Nội dung lệch khỏi tài liệu nguồn | Thêm câu lệnh "nếu context không đủ, ghi rõ phần thiếu" — đừng để model bịa |

---

## Giai đoạn 3 — Checker, review panel, export, deploy (Ngày 3)

**Mục tiêu:** hoàn thiện hai "wow" của demo (review panel có evidence, fail→pass) + file DOCX mở được + Live URL.

### 3.1 Checker (BE)

- [ ] `check_quality(modules, template, rubric) -> ChecklistResult`: 1 call Claude, input gồm draft + mẫu giáo án JSON + rubric; output đúng schema mục 7 plan (criteria với `status`/`evidence_in_draft`/`evidence_in_template`/`suggested_fix`, và `format_similarity` 6 chỉ số).
- [ ] Endpoint `POST /api/outputs/{id}/check`: chạy checker, lưu `outputs.checklist`, trả kết quả.
- [ ] Đảm bảo tính tái lập cho kịch bản demo: khi draft **thiếu** `bai_tap_ve_nha` → tiêu chí tương ứng phải ra `fail` ổn định (test ≥ 3 lần).

### 3.2 Review panel (FE)

- [ ] Bảng tiêu chí: icon pass ✅ / warn ⚠️ / fail ❌, hai cột evidence (trong draft · trong mẫu chuẩn), cột gợi ý sửa.
- [ ] Format similarity: progress bar theo từng nhóm (heading, thứ tự section, trường bắt buộc, bảng hoạt động, phần đánh giá) + điểm tổng.
- [ ] Nút **"Áp gợi ý sửa"** trên dòng fail: chèn `suggested_fix` vào khối tương ứng (hoặc gọi generate riêng khối đó) → nút **"Kiểm tra lại"** → trạng thái lật sang pass. Đây là khoảnh khắc bán hàng số 1, làm kỹ nhất.

### 3.3 Export DOCX (BE)

- [ ] `build_docx(output) -> bytes` bằng `python-docx`: template cố định — tiêu đề giáo án, bảng thông tin chung (lớp, thời lượng, chủ đề), từng section CV 5512, bảng hoạt động GV–HS, worksheet + quiz + đáp án ở cuối.
- [ ] Endpoint `GET /api/outputs/{id}/export` trả `Content-Disposition: attachment`.
- [ ] **Test với bài có công thức**: mở bằng cả Word lẫn Google Docs, soát `x²`, `√`, `Δ`, ký tự tiếng Việt có dấu.

### 3.4 Deploy lần đầu (FE + BE)

- [ ] Backend: dùng [Dockerfile](Dockerfile) sẵn có, deploy Render hoặc Railway; set env thật; check `GET /health`.
- [ ] Frontend: deploy Vercel; trỏ `NEXT_PUBLIC_API_URL` về backend; thêm domain Vercel vào CORS của FastAPI và redirect URL của Supabase Auth.
- [ ] Chạy thử 1 vòng generate trên bản deploy — chú ý timeout của Render free tier (cold start ~30–60s, cần "đánh thức" backend trước demo).

### Definition of Done — GĐ 3

- Bảng review giống mục 5.4.2 PRD; luồng fail → áp fix → re-check → pass chạy ổn định.
- File DOCX có công thức mở đúng trong Word và Google Docs.
- Live URL end-to-end hoạt động.

### Rủi ro GĐ 3

| Rủi ro | Cách đỡ |
|---|---|
| Checker chấm dao động giữa các lần chạy | Hạ temperature ≈ 0; rubric viết tiêu chí nhị phân rõ ràng; demo theo kịch bản đã test |
| `python-docx` vỡ bảng hoạt động GV–HS | Đơn giản hoá thành bảng 2 cột thuần text; không merge cell |
| Cháy giờ vì deploy | Deploy là việc của 1 người làm song song từ chiều, không để cả team chờ |

---

## Giai đoạn 4 — Hoàn thiện demo + deliverables (Ngày 4)

**Mục tiêu:** demo 5 phút trơn tru trên bản deploy, có phương án khi API lỗi, và chốt các deliverables BTC ăn theo.

### 4.1 Demo mode & fallback (BE + Data)

- [ ] Generate sẵn 1 output hoàn chỉnh chất lượng cao (chủ đề hàm số bậc hai), lưu vào DB làm fallback.
- [ ] Flag `DEMO_MODE` trong config: bật lên thì generate/check trả dữ liệu pre-generated với delay giả lập 2–3s/module — luồng demo y hệt, không phụ thuộc API.
- [ ] Test công tắc này: tắt mạng tới Claude API, demo vẫn chạy hết kịch bản.

### 4.2 Kịch bản & diễn tập (cả team)

- [ ] Viết kịch bản 5 phút theo mục 9 plan, phân lời thoại: ai nói gì ở bước nào, câu chốt "AI chỉ tạo nháp có căn cứ — giáo viên duyệt mới là bản cuối."
- [ ] Chuẩn bị sẵn project demo: lớp 10 — hàm số bậc hai, draft cố tình thiếu bài tập về nhà (để fail→pass diễn đúng ý).
- [ ] Chạy thử end-to-end **≥ 2 lần trên bản deploy**, bấm giờ từng bước; 1 lần chạy với `DEMO_MODE` bật.
- [ ] "Đánh thức" backend (cold start) trước giờ demo 10 phút — ghi hẳn vào checklist ngày demo.

### 4.3 Deliverables BTC ăn theo (Data + FE)

- [ ] Quay video demo ≤ 5 phút (deliverable #6) ngay sau buổi diễn tập tốt nhất.
- [ ] Cập nhật `README.md` (Problem → Solution → Tech Stack → Setup → Team), [docs/architecture_diagram.md](docs/architecture_diagram.md) (lấy mermaid từ plan), `JOURNAL.md`, `WORKLOG.md`.
- [ ] Ghi nhận AI logs (deliverable #4) — log call Claude đã có sẵn trong `outputs` (`model`, `prompt_version`, `token_cost`), xuất thêm vào `.ai-log/` theo hook của repo.

### 4.4 Stretch — chỉ khi team ≥ 2 dev và mọi DoD trên đã xong

- [ ] Nút biến thể 3 mức (FR-05): generate lại `worksheet`/`quiz` với tham số độ khó (cơ bản · chuẩn · nâng cao).

### Definition of Done — GĐ 4

- Demo chạy trơn từ đăng nhập đến mở file DOCX, trên Live URL, ≥ 2 lần liên tiếp không vấp.
- `DEMO_MODE` đã được kiểm chứng là cứu được buổi demo khi API lỗi.
- Video + README + diagram + journal/worklog đã cập nhật.

---

## Giai đoạn 5 — Sau demo: PA0 → PA2 (tham chiếu, chưa cam kết lịch)

Thứ tự gợi ý theo giá trị/m công sức — chi tiết tại mục 10 của plan:

1. **Upload + parse tài liệu thật** (FR-02): pipeline ingest DOCX/PDF → chunk theo section → ghi `source_documents`. Đây là gap lớn nhất giữa demo và sản phẩm dùng được.
2. **RAG thật** (FR-11): bật pgvector trên Supabase, embed chunks, thay ruột `retrieve_context()` (metadata filter + similarity + rerank). Code gọi không đổi.
3. **Job queue trước FastAPI worker hiện có**: khi nhiều giáo viên dùng đồng thời; prompt/schema/code worker giữ nguyên.
4. **RLS theo role** (NFR-01): policy trên 4 bảng hiện có (teacher thấy của mình, lead thấy của tổ).
5. **Checker lai** (mục 7.2 PRD): thêm rule-based (regex/cấu trúc) cho tiêu chí máy đếm được + ngưỡng HITL; mở rộng schema checklist hiện tại.
6. **Eval có hệ thống**: test set 20–30 giáo án + human eval, dùng `model`/`prompt_version` đã log từ GĐ 2 để so sánh phiên bản — ghi kết quả vào [eval/results/report.md](eval/results/report.md) (deliverable #10).

Giữ nguyên qua mọi giai đoạn: Supabase, schema DB, JSON schema, prompt, UI, code FastAPI trong `src/`.
