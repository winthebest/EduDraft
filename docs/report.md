# Evaluation Report — EduDraft AI

> Báo cáo đánh giá phục vụ Gate 3. Gồm: metrics vận hành + chất lượng (có baseline thực đo),
> bằng chứng test thủ công, và độ phủ test tự động.

---

## 1. Evaluation Metrics

Chọn **≥2 metric, gồm 1 vận hành + 1 chất lượng** (theo yêu cầu Gate 3). Số baseline được đo
tự động bằng script `evidences/eval_metrics.py` (chạy N lượt `/generate` trên production).

| Metric | Loại | Target | Actual (điền từ script) | Cách đo |
|---|---|---:|---:|---|
| Latency end-to-end (p95) | Vận hành | < 45s | `[chạy script]` | wall-clock client, 20 lượt `/generate` |
| Success rate | Vận hành | ≥ 95% | `[chạy script]` | số request 200 / tổng |
| Cost / generation | Vận hành | < $0.03 | `[chạy script]` | Δ `cost_month_usd` / số lượt |
| Checklist pass rate | Chất lượng | ≥ 80% | `[chạy script]` | TB tỉ lệ tiêu chí 'pass' / 13 tiêu chí |
| Retrieval quality (RAG) | Chất lượng | — | xem `retrieval_eval_report.md` | đo bằng `eval_retrieval.py` |

### Cách lấy số baseline

```bash
# Chạy trên PRODUCTION (có API key thật) để có số thật:
python evidences/eval_metrics.py \
  --base-url https://<app>.vercel.app \
  --email demo@edudraft.ai --password demo123 --runs 20
```

Script sẽ in bảng và ghi ra `evidences/results/metrics_report.md` (dán số vào bảng trên hoặc
nộp kèm file đó). Đo trên môi trường có API key thật để `mock rate ≈ 0` và cost phản ánh thực tế.

> Mốc target khớp `BASELINES` trong `src/services/metrics.py`; cũng xem realtime ở Admin →
> Bảng điều hành (latency p95, success rate, mock rate, cost).

---

## 2. Bằng chứng test thủ công (manual)

Xem [`../EVAL_EVIDENCES.md`](../EVAL_EVIDENCES.md) — 5 test case: happy path, xử lý lỗi PDF/OCR,
mock fallback (không API key), phân loại loại bài (FR-18), export DOCX. Screenshot ở
`../screenshots/`.

## 3. Test tự động (pytest)

```bash
APP_ENV=test pytest -q
# 189 passed, 5 skipped  (test_api / test_agents / test_services / test_rag + guardrails)
ruff check src tests     # All checks passed
```

## 4. Demo Results

- Ngày demo: `[YYYY-MM-DD]`
- Feedback chung: `[tóm tắt]`
- Issues phát hiện: `[danh sách]`

## 5. Action Items

- [ ] Chạy `eval_metrics.py` trên production, điền số baseline vào mục 1.
- [ ] Quay demo video (gồm 1 case guardrail chặn input — xem `tests/test_api/test_guardrails.py`).
