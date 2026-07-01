# EduDraft AI — Đánh giá sản phẩm dưới góc nhìn Head of AI

> **Người đánh giá:** Head of AI (review độc lập)
> **Sản phẩm:** EduDraft AI — Trợ lý AI soạn giáo án & học liệu cho giáo viên Hóa học THPT theo CV 5512
> **Ngày:** 2026-06-29
> **Phạm vi:** Kiến trúc agent, pipeline sinh nội dung, RAG, kiểm soát chất lượng, vận hành & chi phí, chiến lược sản phẩm.

---

## 0. Tóm tắt điều hành (TL;DR)

EduDraft AI là một sản phẩm **trên mức trung bình rất xa** so với một đồ án sinh viên thông thường. Nó không phải "wrapper ChatGPT": có **agent LangGraph thực sự có nhánh + vòng lặp**, **multi-call decomposition** (core → học liệu → quiz) với phân tách model để tối ưu chi phí, **2 tầng kiểm soát chất lượng** (checklist tất định + LLM judge tư vấn), **safety gate** chuyên biệt cho bài thí nghiệm, **RAG có cô lập theo project**, **guardrails chống prompt-injection**, và đặc biệt là **eval đo thật bằng số** thay vì nói suông.

**Nhận định một câu:** Phần *kỹ thuật agent & kỹ thuật phần mềm* đã ở mức tốt; nút thắt thật sự nằm ở **độ chính xác chuyên môn Hóa học (rủi ro lớn nhất)**, **độ trễ/chi phí khi lên quy mô**, và **chiến lược biến sản phẩm từ "demo tốt" thành "công cụ giáo viên tin dùng hằng ngày"**.

**Điểm tổng (định tính):**

| Hạng mục | Điểm | Ghi chú |
|---|---|---|
| Kiến trúc AI / Agent | 9/10 | LangGraph dùng đúng chỗ, decomposition hợp lý |
| Kỹ thuật phần mềm | 9/10 | Test 201 case, CI, guardrails, observability |
| Kiểm soát chất lượng | 7/10 | Checklist + judge tốt, nhưng thiếu validate Hóa học thật sự |
| Trải nghiệm & độ tin cậy | 6.5/10 | Human-in-the-loop tốt; latency p95 còn đau |
| Vận hành & chi phí | 6/10 | Free tier là điểm yếu cấu trúc khi scale |
| Chiến lược & moat | 7/10 | Định vị ngách tốt; cần data flywheel để giữ lợi thế |

---

## 1. Tôi hiểu sản phẩm này như thế nào

- **Bài toán:** Soạn giáo án Hóa THPT theo Công văn 5512 tốn nhiều giờ, đòi cấu trúc cứng (3 phần mục tiêu · 4 hoạt động · mỗi hoạt động a/b/c/d), kèm học liệu, quiz + đáp án, và **lưu ý an toàn thí nghiệm**.
- **Giải pháp:** Agent LangGraph sinh nháp cả bộ → giáo viên rà soát (human-in-the-loop) → xuất DOCX đúng chuẩn.
- **Luồng agent (graph thật):** `validate → (retrieve nếu có nguồn) → core → safety_gate (loop về core nếu bài thí nghiệm thiếu an toàn) → extras (học liệu + quiz song song) → merge → checklist → (regen nhóm còn fail, có cap) → END`.
- **Tech:** LangGraph/LangChain, Qwen (qwen-max core / qwen-plus học liệu-quiz), Voyage embedding, pgvector, FastAPI, React, Azure OCR, Render + Docker + CI.

Việc luồng được thiết kế để **nhánh và vòng lặp là cần thiết** (chứ không phải dùng LangGraph cho có) là một điểm cộng tư duy lớn.

---

## 2. Điểm mạnh (giữ và khuếch đại)

### 2.1. Định vị ngách sắc — đây là lợi thế lớn nhất
Tập trung **một môn (Hóa), một chuẩn (CV 5512), một nhóm người dùng (GV THPT)** cho phép sản phẩm "bám khung" theo cách chatbot tổng quát không làm được: safety gate cho thí nghiệm, công thức Unicode (H₂SO₄, →), checklist theo đúng mục 5512. Đây là cách đúng để thắng trên thị trường ngách trước khi mở rộng.

### 2.2. Kiến trúc agent đúng "chất" agentic
- **Decomposition core/materials/quiz** giúp: (a) mỗi nhóm fallback độc lập, (b) định tuyến model theo độ nặng (core = max, học liệu/quiz = plus) để giảm chi phí & latency, (c) regen *từng nhóm* thay vì sinh lại cả bộ.
- **Vòng lặp checklist có cap** (`max_regenerate`, và mới đây tách `max_core_regenerate` riêng cho call Pro) — kiểm soát chi phí/độ trễ thông minh, tránh đốt token vô hạn.
- **Safety gate domain-aware**: bài có thí nghiệm mà thiếu `safety_notes` thì quay lại core — đúng tinh thần "an toàn là bắt buộc" của môn Hóa.

### 2.3. Hai tầng kiểm soát chất lượng tách bạch
- `rule_checks()` **tất định** → chỉ `fail` khi chắc chắn (thiếu mục bắt buộc, quiz lệch đáp án, thời lượng = 0) → chặn xuất.
- `judge()` **LLM 1–5 ba trục mềm** (bám mục tiêu / đúng chuyên môn / bám SGK) → chỉ tư vấn, không chặn.
- Triết lý "gate cứng phải an toàn, việc mơ hồ để warn/judge" rất chững chạc — tránh chặn nhầm giáo án vốn đúng.

### 2.4. RAG được thiết kế có chủ đích
- **Bucket theo mục 5512** (objectives/warmup/knowledge/practice) với `content_type` khớp nhãn chunking thật — lọc *mềm*, nhãn sai vẫn không trả rỗng.
- **Cô lập theo `project_id`** (eval đo: 0 rò rỉ chéo) — quan trọng cho multi-user.
- **Ingest idempotent + persistent cache**, tự lành sau khi store nguội trên FS ephemeral của Render — chi tiết kỹ thuật cho thấy hiểu vận hành thật.

### 2.5. Kỷ luật kỹ thuật & eval thật
- **201 test pass, ruff sạch, CI/CD, Docker, observability (LangSmith + usage_events), quota, rate-limit, guardrails injection (EN+VI)**.
- **Eval đo bằng số thật** (20 lượt, mock 0%): checklist pass 98.5%, success 100%, RAG hit 3/3, cost $0.0378/gen. Việc dám đo và công bố cả con số chưa đạt (p95, cost) là dấu hiệu của đội ngũ trưởng thành.
- **Chiến lược fallback tinh tế**: phân biệt "chưa có key → nội dung mẫu hợp lệ" vs "có key nhưng LLM lỗi → trả RỖNG" để **không bao giờ hiện nội dung giả như thật**. Đây là tư duy trust-first hiếm thấy.

---

## 3. Điểm yếu & rủi ro (xếp theo mức độ nghiêm trọng)

### 🔴 3.1. Độ chính xác chuyên môn Hóa học — RỦI RO SỐ MỘT
Đây là rủi ro tồn vong, không phải rủi ro kỹ thuật vặt.
- Checklist hiện **chỉ kiểm tra *sự hiện diện*** của phương trình/mục tiêu, **không kiểm tra *tính đúng***. LLM judge thì *advisory* (không chặn).
- Hệ quả: một phương trình **chưa cân bằng**, **sai hệ số tỉ lượng**, hoặc một **lưu ý an toàn sai** có thể lọt qua mọi gate và vào tay giáo viên — thậm chí vào lớp học.
- Với môn Hóa, sai chuyên môn = mất niềm tin **vĩnh viễn** (giáo viên thử 1 lần thấy sai phương trình sẽ bỏ ngay), và tệ hơn là **rủi ro an toàn thật** (hóa chất).
- **Đây phải là ưu tiên #1.** Tin tốt: phần lớn việc này **giải được bằng code tất định**, không cần LLM (xem §5.1).

### 🟠 3.2. Độ trễ & chi phí khi lên quy mô
- p50 44.7s là *chấp nhận được cho "sinh cả bộ"*, nhưng **p95 115.6s** là trải nghiệm tệ — và nguyên nhân gốc (Qwen free tier RPM → retry 429) sẽ **tệ hơn tuyến tính khi nhiều user dùng chung quota**.
- Cost $0.0378 > mục tiêu $0.03. Không chết người, nhưng ở quy mô 100 user × 15 giáo án/tháng thì biên lợi nhuận mỏng.
- **Phụ thuộc free tier là điểm yếu *cấu trúc*, không phải điểm yếu *tính năng*** — nó giới hạn trần tăng trưởng.

### 🟠 3.3. Khóa cứng vào một provider
- Mọi call chia sẻ chung `OPENAI_BASE_URL` + `OPENAI_API_KEY` → **không chạy đa provider cùng lúc** được (đã ghi nhận trong chính `.env.example`).
- Rủi ro: Qwen đổi giá / rate limit / chính sách → không có đường lui nhanh. Thiếu lớp trừu tượng provider + eval-driven routing.

### 🟢 3.4. RAG cho người dùng không upload — ĐÃ XỬ LÝ (còn lại: độ phủ)
*(Cập nhật: phần lớn đã làm xong, không còn là điểm yếu chính.)*
- **Persistent store đã có**: `vector_store_pg.py` lưu kho trong Postgres → **sống qua restart** (không reset như Chroma đĩa trên Render free FS ephemeral). Đây là nền đúng cho multi-user.
- **Giáo viên không có file vẫn có nguồn neo**: đã thêm **3 tài liệu mẫu SGK Hóa 10 Cánh Diều (Bài 2/4/7)** + nút "chọn tài liệu mẫu" → tự điền tên bài/khối/bộ sách rồi trích như upload. Đúng hướng, giải quyết được nguy cơ "bịa" khi không có nguồn.
- **Việc còn lại (nhỏ hơn nhiều) — độ phủ corpus**: hiện mới 3 bài / 1 khối / 1 bộ sách. Để chất lượng đồng đều cho *mọi* bài, cần mở rộng dần thành **thư viện SGK chuẩn** theo (bộ sách × khối × bài), kèm cơ chế cập nhật khi SGK đổi. Đây là việc *bồi đắp dữ liệu theo thời gian*, không phải lỗ hổng kiến trúc.

### 🟡 3.5. Chưa có dữ liệu người dùng & data flywheel
- Metric "user satisfaction" còn ⏳; chưa thu thập feedback thật. Quan trọng hơn: **edit của giáo viên trên draft chưa được thu lại như tín hiệu** — đây là mỏ vàng để cải thiện prompt/exemplar và sau này fine-tune.

### 🟡 3.6. Eval còn mỏng & dễ trôi (drift)
- Mẫu nhỏ (cost từ 2 lượt, latency từ 20 lượt). Chưa có **golden set giáo án đã được giáo viên duyệt** để chạy **regression eval mỗi lần đổi prompt**. Khi đội đổi prompt liên tục, không có lưới này thì chất lượng sẽ trôi mà không ai biết.

---

## 4. Cần cải thiện ngay (90 ngày tới)

Ưu tiên theo **tác động / công sức**:

1. **[P0] Validator Hóa học tất định** — chèn vào checklist như `fail` cứng (xem §5.1). Đây là việc *giảm rủi ro lớn nhất với chi phí kỹ thuật vừa phải*.
2. **[P0] Golden eval set + regression harness** — 20–30 giáo án mẫu được giáo viên Hóa duyệt; chạy tự động mỗi PR đổi prompt/model. Không có cái này, mọi cải tiến khác đều là "bay không có đồng hồ".
3. **[P1] Cắt latency cảm nhận** — **streaming** từng mục khi sinh (giáo viên thấy core hiện ra trước trong khi quiz đang chạy) + lên gói Qwen trả phí cho core. Latency *cảm nhận* quan trọng hơn latency *tuyệt đối*.
4. **[P1] Mở rộng độ phủ thư viện SGK** — *nền persistent + tài liệu mẫu đã có (✅)*; việc còn lại là bồi đắp dần corpus theo (bộ sách × khối × bài) để mọi giáo án đều có nguồn neo chuẩn, không chỉ vài bài demo.
5. **[P1] Thu tín hiệu edit của giáo viên** — log diff giữa draft AI và bản giáo viên sửa; dashboard "mục nào bị sửa nhiều nhất" → vòng cải tiến prompt có dữ liệu.
6. **[P2] Lớp trừu tượng provider** — tách routing model khỏi base_url để có đường lui & A/B model theo eval.

---

## 5. Tính năng đề xuất (Roadmap)

### 5.1. NOW — củng cố lõi & niềm tin
- **🧪 Chemistry Validator (tất định):**
  - **Cân bằng phương trình**: parse công thức → kiểm tra bảo toàn nguyên tố & điện tích (làm được bằng thuật toán ma trận hệ số, hoặc thư viện như `chempy`). Phương trình lệch → `fail`.
  - **Kiểm tra công thức hợp lệ** (ký hiệu nguyên tố tồn tại, chỉ số hợp lý).
  - **Đối chiếu an toàn**: bảng tra hóa chất nguy hiểm → nếu bài dùng chất X mà thiếu lưu ý an toàn tương ứng → cảnh báo.
- **Trích dẫn nguồn inline (transparency)**: mỗi mục core hiển thị "neo từ SGK trang/đoạn nào" → tăng niềm tin & cho giáo viên kiểm chứng nhanh.
- **Confidence/độ chắc theo mục**: đánh dấu mục nào AI ít chắc (vd phương trình phức tạp) để giáo viên soi kỹ.

### 5.2. NEXT — mở rộng giá trị
- **Xuất PPTX (slide bài giảng)**, không chỉ DOCX — `slide_outline` đã có sẵn, biến nó thành slide thật là giá trị lớn.
- **Xuất quiz sang định dạng dùng được**: Google Forms / Azota / Word in đề + đáp án tách — gắn vào workflow chấm thật của giáo viên.
- **Thư viện giáo án mẫu dựng sẵn (pre-generated)** theo (bộ sách × khối × bài): vừa giảm latency (cache), vừa là nội dung marketing, vừa là điểm neo chất lượng. (Đã bắt đầu với "3 tài liệu mẫu Hóa 10".)
- **Lịch sử phiên bản + cộng tác tổ chuyên môn**: nhiều giáo viên cùng góp ý 1 giáo án — đúng cách giáo viên VN làm việc (sinh hoạt tổ).

### 5.3. LATER — mở rộng thị trường (có kỷ luật)
- **Mở sang môn khác (Lý/Sinh/Toán)** bằng cách trừu tượng hóa `template` + `checklist` + validator theo môn. **Chỉ làm sau khi Hóa đã "tin dùng được"** — đừng mở ngang khi lõi chưa chắc.
- **Cá nhân hóa theo phong cách giáo viên**: học từ các edit lịch sử để draft lần sau hợp gu hơn (few-shot từ chính giáo viên đó).
- **Tích hợp LMS / sổ điểm điện tử** của trường — biến từ công cụ lẻ thành hạ tầng.

---

## 6. Lời khuyên chiến lược (góc Head of AI)

1. **Moat của bạn KHÔNG phải là LLM — mà là *độ sâu chuyên môn + niềm tin***. Ai cũng gọi được Qwen/GPT. Không ai khác có: validator Hóa tất định, checklist 5512, an toàn thí nghiệm, và (tương lai) thư viện giáo án đã được giáo viên duyệt. **Đầu tư vào lớp này, không phải vào việc đổi model.**

2. **Xây data flywheel sớm.** Edit của giáo viên là tài sản quý nhất bạn đang để rơi. Thu lại → cải prompt/exemplar (ngắn hạn) → fine-tune model nhỏ chuyên Hóa (dài hạn). Đây là thứ khiến đối thủ vào sau không đuổi kịp.

3. **Đo lường là vô hình nhưng sống còn.** Trước khi thêm tính năng, hãy có **golden eval set + regression gate trong CI**. Một sản phẩm AI không có eval tự động sẽ âm thầm trôi chất lượng sau mỗi lần "sửa prompt cho hay hơn".

4. **Đi theo kênh *tổ chuyên môn / nhà trường*, không phải giáo viên lẻ.** Phân phối B2B2C (trường mua, giáo viên dùng) bền hơn nhiều so với từng giáo viên tự tìm. Tính năng cộng tác tổ chuyên môn phục vụ đúng kênh này.

5. **Thoát free tier trước khi scale.** Free tier tốt để học và demo, nhưng RPM/cold-start/FS ephemeral là **trần cứng**. Có một lộ trình hạ tầng trả phí rõ ràng (kèm mô hình chi phí — bạn đã có `cost_report.md`, rất tốt) trước khi mời 100 giáo viên thật.

6. **Niềm tin là tính năng số 1, không phải "nice to have".** Mọi quyết định nên hỏi: *"Điều này làm giáo viên tin tưởng hơn hay nghi ngờ hơn?"* — fallback rỗng thay vì nội dung giả, trích dẫn nguồn, confidence, validator Hóa... đều là khoản đầu tư vào tài sản đó.

7. **Cẩn trọng pháp lý & dữ liệu.** Nội dung giáo dục VN có chuẩn; dữ liệu giáo viên là dữ liệu cá nhân. Khi lên quy mô, cần rõ ràng về quyền sở hữu nội dung sinh ra và bảo mật dữ liệu người dùng.

---

## 7. Kết luận

EduDraft AI là một sản phẩm **được xây bằng tư duy kỹ sư trưởng thành**: agentic đúng chỗ, kiểm soát chất lượng nhiều tầng, eval đo thật, và vô số chi tiết vận hành cho thấy đội ngũ hiểu "đưa AI ra thật" khác "demo cho chạy".

Khoảng cách từ đây tới một sản phẩm **giáo viên tin dùng hằng ngày** không nằm ở việc thêm model xịn hơn, mà ở ba việc:

> **(1) Đúng chuyên môn Hóa một cách *chứng minh được* (validator tất định + eval) — (2) Nhanh & rẻ ở quy mô thật (thoát free tier, streaming, persistent RAG) — (3) Xây vòng dữ liệu từ chính giáo viên để tự tốt lên.**

Làm tốt ba điều đó, đây không còn là một đồ án — mà là một sản phẩm EdTech có thật.

---

*Tài liệu này là đánh giá độc lập dựa trên đọc mã nguồn, kiến trúc và báo cáo eval của dự án tại thời điểm 2026-06-29.*
