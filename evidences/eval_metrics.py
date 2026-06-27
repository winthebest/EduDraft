#!/usr/bin/env python
"""Đo Evaluation Metrics (Gate 3) cho EduDraft AI.

Chạy N lượt sinh giáo án (`POST /generate`) trên một môi trường (local hoặc production),
đo các chỉ số rồi IN bảng markdown + GHI ra `evidences/results/metrics_report.md`.

Chỉ số đo:
  • Vận hành: latency end-to-end (avg/p50/p95), success rate, cost/generation, mock rate.
  • Chất lượng: checklist pass rate (% tiêu chí 'pass' trên giáo án sinh ra).

Cách dùng:
    python evidences/eval_metrics.py \
        --base-url https://<app>.vercel.app \
        --email demo@edudraft.ai --password demo123 --runs 20

LƯU Ý: chạy trên PRODUCTION (có OPENAI_API_KEY thật) mới ra baseline thật. Chạy local KHÔNG
key sẽ rơi mock (cost≈0, latency thấp) -> số chỉ minh hoạ. cost/generation cần đăng nhập bằng
tài khoản admin (đọc /admin/metrics/overview); không phải admin thì cột cost để trống.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

try:
    import httpx
except ImportError:  # pragma: no cover
    sys.exit("Thiếu httpx — cài: pip install httpx")

# Tên bài đa dạng (đều ≥10 ký tự để qua validator + không dính guardrail injection).
TITLES = [
    "Phản ứng oxi hóa khử",
    "Cấu tạo nguyên tử và bảng tuần hoàn",
    "Axit, bazơ và muối phổ biến",
    "Liên kết hóa học cơ bản",
    "Tốc độ phản ứng và cân bằng",
    "Sự điện li trong dung dịch",
    "Hidrocacbon no và không no",
    "Phản ứng nhiệt phân của muối",
]

# Target (mốc kỳ vọng) — khớp BASELINES trong src/services/metrics.py.
TARGETS = {
    "latency_s": 45.0,        # latency end-to-end mong muốn < 45s
    "success_rate": 0.95,
    "cost_per_gen": 0.03,     # USD/generation
    "mock_rate": 0.05,
    "checklist_pass": 0.80,   # ≥80% tiêu chí pass
}


def pctile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, round((p / 100) * (len(ordered) - 1))))
    return ordered[k]


def checklist_pass_rate(checklist) -> float | None:
    items = [c for c in (checklist or []) if isinstance(c, dict) and "status" in c]
    if not items:
        return None
    return sum(1 for c in items if c.get("status") == "pass") / len(items)


def _fmt_pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.1f}%"


def build_report(base: str, n: int, n_ok: int, latencies, server_elapsed,
                 mocks: int, pass_rates, cost_per_gen) -> str:
    avg = statistics.mean(latencies) if latencies else 0.0
    p50 = pctile(latencies, 50)
    p95 = pctile(latencies, 95)
    success_rate = (n_ok / n) if n else 0.0
    mock_rate = (mocks / n_ok) if n_ok else 0.0
    pass_rate = statistics.mean(pass_rates) if pass_rates else None
    srv = f"{statistics.mean(server_elapsed):.1f}s" if server_elapsed else "—"

    def ok(cond: bool) -> str:
        return "✅" if cond else "⚠️"

    cost_cell = "—" if cost_per_gen is None else f"${cost_per_gen:.4f}"
    cost_ok = "" if cost_per_gen is None else " " + ok(cost_per_gen <= TARGETS["cost_per_gen"])

    return f"""# Evaluation Metrics — EduDraft AI

> Tự sinh bởi `evidences/eval_metrics.py`. Môi trường: `{base}` · Số lượt: **{n_ok}/{n}** thành công.

## 1. Vận hành (operational)

| Metric | Baseline đo được | Target | Đạt | Cách đo |
|---|---:|---:|:--:|---|
| Latency end-to-end (avg) | {avg:.1f}s | < {TARGETS['latency_s']:.0f}s | {ok(avg <= TARGETS['latency_s'])} | wall-clock client, {n_ok} lượt `/generate` |
| Latency p50 / p95 | {p50:.1f}s / {p95:.1f}s | < {TARGETS['latency_s']:.0f}s | {ok(p95 <= TARGETS['latency_s'])} | percentile của {n_ok} lượt |
| Latency (server elapsed) | {srv} | — | — | `elapsed_seconds` trả từ API |
| Success rate | {_fmt_pct(success_rate)} | ≥ {TARGETS['success_rate'] * 100:.0f}% | {ok(success_rate >= TARGETS['success_rate'])} | {n_ok}/{n} request 200 |
| Cost / generation | {cost_cell} | < ${TARGETS['cost_per_gen']:.2f} |{cost_ok or ' —'}| Δ cost_month / số lượt (admin) |
| Mock rate | {_fmt_pct(mock_rate)} | < {TARGETS['mock_rate'] * 100:.0f}% | {ok(mock_rate <= TARGETS['mock_rate'])} | mock/{n_ok} (0% = dùng LLM thật) |

## 2. Chất lượng (quality)

| Metric | Baseline đo được | Target | Đạt | Cách đo |
|---|---:|---:|:--:|---|
| Checklist pass rate | {_fmt_pct(pass_rate)} | ≥ {TARGETS['checklist_pass'] * 100:.0f}% | {ok((pass_rate or 0) >= TARGETS['checklist_pass'])} | TB tỉ lệ tiêu chí 'pass' / tổng 13 tiêu chí |

_Chú thích: chạy trên production có API key thật thì mock rate ≈ 0 và cost/generation phản ánh chi phí thực._
"""


def main() -> None:
    ap = argparse.ArgumentParser(description="Đo evaluation metrics EduDraft (Gate 3).")
    ap.add_argument("--base-url", default="http://localhost:8000", help="URL backend/app")
    ap.add_argument("--email", default="demo@edudraft.ai")
    ap.add_argument("--password", default="demo123")
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--out", default="evidences/results/metrics_report.md")
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    client = httpx.Client(base_url=base, timeout=args.timeout, follow_redirects=True)

    r = client.post("/api/v1/auth/login", json={"email": args.email, "password": args.password})
    if r.status_code != 200:
        sys.exit(f"Đăng nhập thất bại ({r.status_code}): {r.text}")

    def overview():
        rr = client.get("/api/v1/admin/metrics/overview")
        return rr.json() if rr.status_code == 200 else None

    ov0 = overview()
    if ov0 is None:
        print("(!) Tài khoản không phải admin -> bỏ qua cost/generation.")

    latencies: list[float] = []
    server_elapsed: list[float] = []
    pass_rates: list[float] = []
    n_ok = 0
    mocks = 0

    print(f"Chạy {args.runs} lượt /generate trên {base} ...")
    for i in range(args.runs):
        title = f"{TITLES[i % len(TITLES)]} (eval {i + 1})"
        cr = client.post(
            "/api/v1/projects", json={"title": title, "lesson_type": "ly_thuyet"}
        )
        if cr.status_code != 201:
            print(f"  [{i + 1}] tạo project lỗi {cr.status_code}: {cr.text[:120]}")
            continue
        pid = cr.json()["id"]
        t0 = time.perf_counter()
        try:
            gr = client.post(f"/api/v1/projects/{pid}/generate")
        except httpx.HTTPError as exc:
            print(f"  [{i + 1}] generate lỗi mạng: {exc}")
            continue
        dt = time.perf_counter() - t0
        if gr.status_code != 200:
            print(f"  [{i + 1}] generate lỗi {gr.status_code}: {gr.text[:120]}")
            continue
        body = gr.json()
        latencies.append(dt)
        n_ok += 1
        if body.get("elapsed_seconds"):
            server_elapsed.append(float(body["elapsed_seconds"]))
        if body.get("used_mock"):
            mocks += 1
        pr = checklist_pass_rate(body.get("checklist"))
        if pr is not None:
            pass_rates.append(pr)
        tag = f" pass={pr:.0%}" if pr is not None else ""
        print(f"  [{i + 1}] OK {dt:.1f}s mock={body.get('used_mock')}{tag}")

    ov1 = overview()
    cost_per_gen = None
    if ov0 and ov1 and n_ok:
        d_cost = float(ov1.get("cost_month_usd", 0)) - float(ov0.get("cost_month_usd", 0))
        cost_per_gen = d_cost / n_ok if d_cost >= 0 else None

    report = build_report(
        base, args.runs, n_ok, latencies, server_elapsed, mocks, pass_rates, cost_per_gen
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"→ Đã ghi {out}")


if __name__ == "__main__":
    main()
