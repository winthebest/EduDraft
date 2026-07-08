# PLAN_2.0.md — Lesson Generator

> Kế hoạch triển khai agent sinh giáo án trên LangGraph. Xem spec: [`lesson-generator_SPEC_2.0.md`](lesson-generator_SPEC_2.0.md).

## 1. Tech Stack

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Orchestration | **LangGraph** `StateGraph` | nhánh + loop (validate/retrieve/core/extras/merge/checklist/regen) |
| LLM client | `langchain-openai` `ChatOpenAI` (OpenAI-compatible) | provider Qwen/DashScope; ép JSON + retry ở `services/llm.py` |
| Schema | Pydantic v2 | validate context + output từng nhóm |
| Fallback | `services/mock_data.py` | mock hợp lệ khi LLM lỗi/không key |

## 2. Environment Variables

```bash
# LLM (dùng chung Qwen/DashScope, OpenAI-compatible)
OPENAI_API_KEY=...           # bắt buộc cho LLM thật; thiếu -> mock fallback
OPENAI_BASE_URL=...          # endpoint DashScope
LLM_MODEL=qwen3-max          # model core mặc định (resolved_model)
LLM_TEMPERATURE=0.4
LLM_TIMEOUT_SECONDS=120

# Điều khiển vòng lặp graph
MAX_REGENERATE=2             # cap loop checklist -> regen
MAX_CORE_REGENERATE=1        # cap loop safety-gate -> core

# Rate limit / đồng thời (Render free)
LLM_MAX_RPM=8
LLM_MAX_CONCURRENCY=2
```

## 3. State & Graph Changes

`src/agents/state.py` — `GenState(TypedDict, total=False)`:
```python
context, documents                       # input
sources, core, materials, quiz, draft, checklist   # trung gian
core_attempts, regen_count, core_regen_count       # điều khiển
used_mock, warnings                      # quan sát
```

`src/agents/graph.py` — `build_generator_graph()`:
```
entry = validate
validate ──route_after_validate──▶ {retrieve | core}
retrieve ─▶ core
core ──safety_gate──▶ {core (loop) | extras}
extras ─▶ merge ─▶ checklist
checklist ──decision_after_checklist──▶ {regen | END}
regen ─▶ merge
```

## 4. Project Structure

```
src/agents/
├── graph.py                 # dựng + compile graph, run_generator()
├── state.py                 # GenState
└── nodes/
    └── lesson_nodes.py      # validate/retrieve/gen_core/gen_extras/merge/checklist/regen
                             #   + route_after_validate, safety_gate
src/services/
├── generator.py             # 3 nhóm call: generate_core / propose+generate_material / quiz
└── mock_data.py             # mock_core, mock_materials, mock_quiz
```

## 5. API Endpoint

- `POST /api/v1/projects/{id}/generate` — chạy graph 1 lần, trả draft + checklist.
- Flow từng bước (streaming): `generate-skeleton`, `skeleton-outline`, fill details — `src/api/lesson/`.
- Chạy trong `run_in_threadpool` (LLM blocking) để không khóa event loop (Render 1 worker).

## 6. Implementation Phases

### Phase 1 — State & graph khung
Định nghĩa `GenState`; dựng graph tuyến tính validate→core→extras→merge→checklist; `run_generator`.

### Phase 2 — 3 nhóm call + mock
`generate_core` (Call 1), `generate_material`/`propose_materials` (Call 2), quiz (Call 3); mỗi nhóm try `call_json` → except → mock. Gắn `used_mock`/`warnings`.

### Phase 3 — Nhánh có điều kiện
`route_after_validate` (có document → retrieve); tích hợp `retrieve_node` gọi RAG (xem [rag-grounding](../rag-grounding/rag-grounding_PLAN_2.0.md)).

### Phase 4 — Safety gate
`safety_gate`: `lesson_needs_experiment` && thiếu `safety_notes` → loop `core` (cap `max_core_regenerate`).

### Phase 5 — Vòng lặp checklist
`checklist_node` (rule-based) + `decision_after_checklist`; `regen_node` sinh lại đúng nhóm fail → `merge`.

### Phase 6 — Streaming từng nấc *(post-MVP)*
Tách sinh khung nhẹ (hiện ngay) khỏi điền chi tiết + học liệu.

## 7. Key Dependencies

`pyproject.toml`:
```
langgraph>=0.2.0
langchain>=0.3.0
langchain-openai>=0.3.0
pydantic>=2.10.0
```

## 8. Rủi ro & Giải pháp

| Rủi ro | Giải pháp |
|---|---|
| LLM 429/503 (Qwen free tier) → rơi mock | backoff lũy thừa + tôn trọng Retry-After ở `call_json`; rate limiter per-model |
| Loop vô hạn (safety / checklist) | cap `max_core_regenerate=1`, `max_regenerate=2`; đếm `core_attempts` |
| Mất trắng cả mẻ khi lỗi giữa chừng | `_result_from_state` ghép draft một phần từ core/materials/quiz đã có |
| 2 lần sinh nặng song song → 502/OOM (Render free) | khóa 1-lần-sinh persist localStorage + TTL ở frontend |

## 9. Milestones

- **M1** — Graph tuyến tính + 3 call + mock chạy end-to-end (draft hợp lệ).
- **M2** — Nhánh retrieve + safety gate.
- **M3** — Vòng lặp checklist tự sửa.
- **M4** — Streaming từng nấc + đo baseline latency/cost.

## CHANGELOG

### v2.0 — extras song song + tách core_regen_count
### v1.0 — pipeline tuyến tính đầu tiên
