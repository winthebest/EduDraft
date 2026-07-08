# Lesson Generator — Tổng quan (Overview)

> Agent LangGraph sinh **nháp giáo án Hóa học THPT lớp 10 theo CV 5512**: khung → học liệu → quiz → đánh giá, có safety gate và vòng lặp tự sửa. Giáo viên ở vị trí quyết định cuối (human-in-the-loop).

**Nguồn code:** `src/agents/graph.py` · `src/agents/state.py` · `src/agents/nodes/lesson_nodes.py` · `src/services/generator.py`

---

## Tóm tắt (Executive Summary)

Soạn một bộ giáo án 5512 đúng chuẩn (mục tiêu tách 3 phần · 4 hoạt động · mỗi hoạt động a/b/c/d, kèm học liệu, quiz + đáp án, lưu ý an toàn thí nghiệm) tốn nhiều giờ gõ tay. Lesson Generator biến **context bài học** (tên bài, khối, thời lượng, loại bài) + **tài liệu nguồn tùy chọn** thành một nháp giáo án đầy đủ module, có **bảng kiểm chất lượng 13 tiêu chí**, để giáo viên rà và sửa tại chỗ trước khi xuất Word.

Điểm khác biệt so với "gọi 1 prompt to": pipeline **nhiều bước có nhánh + vòng lặp** trên LangGraph — chỉ retrieve khi có nguồn; **quay lại sinh core** nếu bài thí nghiệm thiếu lưu ý an toàn; **regenerate đúng nhóm thiếu** khi checklist còn fail sửa được. Mỗi nhóm LLM call tự **fallback mock** khi lỗi/không có key → không "màn hình trắng".

## Mục tiêu (Goals)

- Sinh nháp đầy đủ module 5512: mục tiêu (3 phần) · tiến trình ≥4 hoạt động (a/b/c/d) · kiến thức trọng tâm · học liệu theo hoạt động · quiz 5–10 câu + đáp án · phân hóa · BTVN.
- **Bám nguồn khi có tài liệu** (grounding qua RAG), không đổ thẳng tài liệu thô.
- **An toàn**: bài có thí nghiệm bắt buộc có lưu ý an toàn (safety gate).
- **Tự sửa** theo checklist rule-based mà không cần người can thiệp giữa chừng.
- **Chống sập**: LLM lỗi/thiếu key → mock fallback hợp lệ, vẫn demo được.

### Non-goals

- KHÔNG thẩm định đúng/sai chuyên môn thay giáo viên — chỉ **rọi chỗ cần rà** (xem [quality-evaluation](../quality-evaluation/quality-evaluation_SPEC_2.0.md)).
- KHÔNG tự xuất bản: mọi nháp phải qua giáo viên duyệt.
- KHÔNG hỗ trợ môn khác / lớp khác ngoài Hóa 10 (guardrail phạm vi).

## Kiến trúc: graph nhiều bước có nhánh + loop

```
validate ──(có nguồn?)──▶ retrieve ─▶ core ──(thiếu safety?)──▶ core (loop)
    │                                   │
    └────────(không nguồn)──────────────┘
                                        ▼ (đủ safety)
                        extras (học liệu ‖ quiz song song) ─▶ merge ─▶ checklist
                                                                          │
                                        ┌──(còn fail sửa được & < max)────┘
                                        ▼                                 │
                                      regen ─▶ merge ◀────────────────────┘ (END nếu hết fail / hết lượt)
```

Ba lý do LangGraph là **cần thiết** (không phải chuỗi tuyến tính):
1. **Nhánh có điều kiện** ở `validate → retrieve|core` (chỉ retrieve khi có document).
2. **Nhánh an toàn** `safety_gate`: thiếu `safety_notes` ở bài thí nghiệm → quay lại `core` (cap `max_core_regenerate`).
3. **Vòng lặp checklist** `decision_after_checklist`: còn fail sửa được & `regen_count < max_regenerate` → `regen` nhóm thiếu → `merge` lại.

## Ba nhóm LLM call (generator.py)

| Nhóm | Node | Sinh gì | Fallback mock |
|---|---|---|---|
| Call 1 — **core** | `gen_core_node` | overview, objectives, key_concepts, chemical_equations, procedure (khung hoạt động), safety_notes | `mock_core` |
| Call 2 — **materials** | `gen_extras_node` (song song) | học liệu theo từng hoạt động (student_view + teacher_view) | `mock_materials` |
| Call 3 — **quiz** | `gen_extras_node` (song song) | quiz 5–10 câu + answer_key | `mock_quiz` |

Mỗi call ép JSON qua `llm.call_json` (retry + backoff 429/503); lỗi sau retry → nhóm đó rơi mock, gắn cờ `used_mock=True` + `warnings`.

## State (`GenState`, TypedDict total=False)

```
Input:      context, documents
Trung gian: sources, core, materials, quiz, draft, checklist
Điều khiển: core_attempts, regen_count, core_regen_count
Quan sát:   used_mock, warnings
```

## Tích hợp vào flow sản phẩm

- Flow từng bước (streaming): sinh khung (nấc 1) hiện ngay → điền b/c cho hoạt động (nấc 2) → học liệu/quiz. Xem `src/api/lesson/` (generate, flow).
- Đầu ra `draft` + `checklist` + `source_chunks` → Editor (sửa tại chỗ) → export DOCX.

## Guardrails

- **Input**: schema Pydantic (tên bài ≥10 ký tự, khối 1–12, thời lượng 5–180'), prompt-injection detection (`guardrails.py`).
- **Giữa bước**: ép JSON + retry; safety gate; checklist rule-based; cân bằng phương trình (`chem.py`).
- **Output**: LLM judge 3 trục (tư vấn) + self-correction loop; nút "Hoàn tất" khóa tới khi đạt kiểm tra.

## Chi phí

1 giáo án = core + materials + quiz (+ judge) ≈ 4 LLM call. Baseline đo: ~$0.0378/giáo án (Qwen thật), p50 ~44.7s. Xem [`eval/results/`](../../../eval/results/).

## Identified Gaps — Defer post-MVP

- Streaming học liệu theo nấc mịn hơn (hiện gộp trong `extras`).
- Điều chỉnh cap regenerate theo độ khó bài; hiện `max_regenerate=2`, `max_core_regenerate=1` cố định.
- Định tuyến model theo nhóm (core=qwen-max, học liệu=qwen-plus/turbo) để giảm cost — chưa bật mặc định.

## CHANGELOG

### v2.0
- Tách `extras` chạy song song học liệu + quiz trong 1 node.
- Bổ sung `core_regen_count` tách khỏi `regen_count` để cap loop safety riêng.

### v1.0
- Bản đầu: chuỗi core → materials → quiz tuyến tính, chưa có loop checklist.
