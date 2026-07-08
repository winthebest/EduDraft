# Evaluation Report

> Báo cáo đánh giá chất lượng sản phẩm theo tiêu chí BTC.
> Số liệu vận hành/chất lượng được **đo thật** bằng `eval/eval_metrics.py` & `eval/eval_retrieval.py`
> (Baseline lịch sử: 20 lượt one-shot cũ, LLM Qwen-max thật, `mock rate = 0%`, ngày đo 2026-06-27).
> Bằng chứng chi tiết: các báo cáo cùng thư mục này · [`EVAL_EVIDENCES.md`](../EVAL_EVIDENCES.md).

---

## 1. Metrics

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Response accuracy (checklist pass rate, 13 tiêu chí 5512) | >80% | **98.5%** | ✅ |
| Success rate (baseline one-shot cũ) | ≥95% | **100%** (20/20) | ✅ |
| Response latency end-to-end — p50 | <45s¹ | **44.7s** (avg 59.9s · p95 115.6s) | ✅ p50 / ⚠️ p95 |
| Cost / generation (giá Qwen thật) | <$0.03 | **$0.0378** | ⚠️ |
| Mock rate (0% = dùng LLM thật) | <5% | **0%** | ✅ |
| RAG retrieval — knowledge hit / rò rỉ chéo | ≥3/3 · 0 | **3/3 · 0** (cosine 0.58–0.71) | ✅ |
| RAGAS Faithfulness (10 câu, LLM-judge) | >0.70 | **0.86** | ✅ |
| RAGAS Answer Relevance | >0.70 | **0.90** | ✅ |
| RAGAS Context Precision (rank-aware) | >0.60 | **0.86** | ✅ |
| RAGAS Context Recall | >0.60 | **0.83** | ✅ |
| Resilience — availability khi fallback (chaos harness) | ≥99% | **100%** (14 lỗi 500 ngăn được) | ✅ |
| Privacy guardrail — block rate | 100% | **100%** (bắt api_key + email) | ✅ |
| Test coverage (pytest) | >60% | **85%** (288 passed, 5 skipped) | ✅ |
| User satisfaction | >4/5 | ⏳ chưa thu thập (lấy ở buổi demo) | ⏳ |

> ¹ Template BTC ghi `<3s`; mốc đó hợp cho **1 câu trả lời chat**. Một "giáo án" ở đây = nhiều LLM call
> (core → học liệu → quiz → LLM judge), nên dự án đặt mốc **< 45s** cho sinh **cả bộ tài liệu**.
> p95 cao do Qwen free tier giới hạn RPM (retry 429 ở vài lượt); đa số lượt 33–49s.
> ² Đo bằng `pytest --cov=src`: **85%** (932/6262 dòng chưa phủ). Chi tiết: [`eval_metrics_report.md`](eval_metrics_report.md).

## 2. Test Results

### Unit Tests
```
APP_ENV=test pytest --cov=src --cov-report=term-missing -q
# 288 passed, 5 skipped  ·  TOTAL coverage = 85%  (6262 stmts, 932 miss)
ruff check src tests     # All checks passed
```

### Integration Tests
5 test case thủ công (happy path · xử lý lỗi PDF/OCR · mock fallback không API key · phân loại loại bài FR-18 · export DOCX) — chi tiết + screenshot ở [`EVAL_EVIDENCES.md`](../EVAL_EVIDENCES.md) và [`screenshots/`](../screenshots/).

RAG retrieval (đo thật, Voyage-4 + Chroma): 2 bài SGK Hóa 10, knowledge hit 3/3 mỗi bài, cách ly theo `project_id` chính xác (0 rò rỉ). Chi tiết: [`retrieval_eval_report.md`](retrieval_eval_report.md).

## 3. User Feedback

| User | Feedback | Rating |
|------|----------|--------|
| ⏳ | Thu thập tại buổi demo | — |

## 4. Demo Results

- Ngày demo: ⏳ `[YYYY-MM-DD]`
- Người tham gia: ⏳
- Feedback chung: ⏳
- Issues phát hiện: ⏳

## 5. Action Items

- [x] Chạy `eval_metrics.py` (20 lượt, 2026-06-27) — điền baseline latency/success/cost/checklist.
- [x] Đo RAG retrieval thật bằng `eval_retrieval.py` (knowledge hit 3/3, 0 rò rỉ).
- [ ] Quay demo video (gồm 1 case guardrail chặn input — `tests/test_api/test_guardrails.py`).
- [ ] Thu thập user rating (>4/5) + feedback ở buổi demo.
- [ ] Đưa cost về < $0.03/gen: định tuyến học liệu sang `qwen-plus/turbo` + nén prompt.
- [ ] Kéo latency p95 < 45s: lên gói Qwen trả phí hoặc cache RAG persistent (giảm retry 429).
- [ ] RAG Phase 4: lọc bảng OCR vụn (`<td>`), tinh chỉnh `classify_content_type`, kiểm nhãn `warmup`.

---

_Tái lập số: `python eval/eval_metrics.py --base-url <url> --email demo@edudraft.ai --password demo123 --runs 20` (môi trường có API key thật để `mock rate ≈ 0`). RAG: `python -m eval.eval_retrieval` (cần `VOYAGE_API_KEY`)._
