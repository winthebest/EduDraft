# Lesson Generation — E2E Pipeline Architecture

## Purpose

Mô tả kiến trúc **từ đầu tới cuối** của luồng sinh một giáo án Hóa 10 theo CV 5512: từ `context` + tài liệu nguồn → nháp đầy đủ module đã kiểm chất lượng → xuất Word. Tài liệu này bổ trợ cho [SPEC/PLAN của Lesson Generator](../plan/lesson-generator/lesson-generator_SPEC_2.0.md) ở góc nhìn **dòng dữ liệu qua từng stage**.

## High-Level Flow

```mermaid
graph LR
    In([context + documents?]) --> S1[① validate]
    S1 --> S2[② retrieve*]
    S2 --> S3[③ core]
    S3 --> S4[④ safety gate]
    S4 --> S5[⑤ materials ‖ quiz]
    S5 --> S6[⑥ merge]
    S6 --> S7[⑦ checklist]
    S7 --> S8[⑧ regen loop*]
    S8 --> S9[⑨ citation + judge]
    S9 --> S10[⑩ export]
    S10 --> Out([DOCX / bundle])
```
`*` = có điều kiện / vòng lặp.

## Data Flow: Input → Output

| | Dạng |
|---|---|
| **Input** | `context{title, grade_level, duration, lesson_type, objectives?}` + `documents[]?` (text nguồn đã trích) |
| **Trung gian** | `GenState{sources, core, materials, quiz, draft, checklist, regen_count, used_mock, warnings}` |
| **Output** | `{draft, checklist, source_chunks, warnings, used_mock}` → Editor → DOCX/ZIP |

---

## Stage 1 — Context Validation
- **Node:** `validate_node` · **Input:** raw context.
- **Process:** normalize (khối, thời lượng, loại bài); schema Pydantic; guardrail phạm vi (chỉ Hóa 10) + prompt-injection.
- **Output:** context chuẩn hóa + `route_after_validate` quyết có `retrieve` hay đi thẳng `core`.
- **Failure:** input sai → 422 với message rõ (không vào graph).

## Stage 2 — Source Retrieval *(có điều kiện)*
- **Node:** `retrieve_node` (chỉ khi có `documents`).
- **Process:** `ensure_ingested` (chunk → embed chunk mới → upsert Chroma, idempotent) → `retrieve_sources` chạy **4 bucket 5512** (objectives/warmup/knowledge/practice), embed 4 query = 1 call, lọc content_type + `project_id`, dedup.
- **Output:** `sources` (list chunk phẳng).
- **Failure:** không nguồn → bỏ qua (generator dựa ngữ cảnh bài, không đổ tài liệu thô).

## Stage 3 — Core Generation (Call 1)
- **Node:** `gen_core_node` → `generator.generate_core`.
- **Process:** LLM ép JSON: overview, objectives (3 phần), key_concepts, chemical_equations, procedure (khung hoạt động a/b/c/d), safety_notes.
- **Output:** `core`.
- **Failure:** LLM lỗi sau retry → `mock_core`, `used_mock=True`.

## Stage 4 — Safety Gate
- **Edge:** `safety_gate`.
- **Process:** `lesson_needs_experiment(context, draft)` && thiếu `safety_notes` → quay lại `core` (đếm `core_regen_count`, cap `max_core_regenerate=1`).
- **Output:** đủ safety → sang `extras`.

## Stage 5 — Materials + Quiz *(song song, Call 2 & 3)*
- **Node:** `gen_extras_node`.
- **Process:** song song — Call 2 học liệu theo từng hoạt động (student_view + teacher_view), Call 3 quiz 5–10 câu + answer_key.
- **Output:** `materials`, `quiz`.
- **Failure:** từng nhóm tự mock (`mock_materials`/`mock_quiz`).

## Stage 6 — Merge
- **Node:** `merge_node` → `draft = core ∪ materials ∪ quiz`.
- **Chống mất mát:** lỗi giữa chừng → `_result_from_state` ghép draft một phần (không mất cả mẻ) phục vụ lưu-một-phần streaming.

## Stage 7 — Quality Checklist (rule-based)
- **Node:** `checklist_node` → `run_checklist` (13 tiêu chí) + cân bằng PTHH (`chem.py`).
- **Output:** `checklist[{key,status,message,evidence,suggestion}]`.

## Stage 8 — Self-Correction Loop *(vòng lặp)*
- **Edge:** `decision_after_checklist` — còn `has_fixable_fail` && `regen_count < max_regenerate(2)` → `regen_node` sinh lại đúng nhóm fail → `merge` → checklist lại; hết → END.

## Stage 9 — Citation Attach + Judge
- **Service:** `citations.attach_activity_sources` (Method B truy hồi ngược, top-k=2, min_score=0.5) + `judge_citation_faithfulness` (LLM lọc trích dẫn lệch).
- **Đánh giá tổng:** `evaluator.judge` 3 trục (tư vấn) + `review_flags` rọi ô cần rà.

## Stage 10 — Export
- **Service:** `export_docx.build_docx` / `build_teacher_docx`.
- **Output:** `export.docx` (giáo án) hoặc `export-bundle.zip` (giáo án + phiếu HS + đáp án GV). Preview client `DocxPreviewPanel` mirror build_docx.

---

## Cross-cutting

| Mối quan tâm | Cơ chế |
|---|---|
| Chịu lỗi LLM | `call_json` retry + backoff 429/503; mock fallback từng nhóm |
| Giới hạn tài nguyên | rate limiter per-model (RPM/đồng thời); quota tháng; khóa 1-lần-sinh (FE) |
| Quan sát | `usage_events` (latency/token/cost giá Qwen) + LangSmith trace |
| Chống 502/OOM | tác vụ nặng `run_in_threadpool`; 1 lần sinh/lúc (Render free) |
