"""Harness benchmark: sinh giáo án trên bộ đề CỐ ĐỊNH rồi chấm bằng ``evaluator``,
gom điểm và SO với lần chạy trước (đo prompt/model lên hay xuống).

Khác với cổng chất lượng lúc chạy (chấm 1 giáo án cho GV), benchmark chạy hàng loạt
trên cùng bộ đề để biết THAY ĐỔI của bạn (prompt/model) cải thiện hay làm tệ đi.

Dùng:
    python -m benchmark.run                 # chạy cả bộ, có LLM judge, so lần trước
    python -m benchmark.run --limit 1       # chỉ chạy 1 case (smoke test)
    python -m benchmark.run --no-judge      # bỏ chấm mềm (nhanh/rẻ, chỉ rule checks)
    python -m benchmark.run --label "qwen-max v2"   # gắn nhãn cho lần chạy

Lưu ý: chất lượng điểm chỉ có nghĩa khi có API key thật. Không có key -> generator dùng
mock fallback, benchmark sẽ cảnh báo và điểm KHÔNG phản ánh model thật.
"""
from __future__ import annotations

import argparse
import glob
import json
import logging
import os
from datetime import datetime
from typing import Any

from src.agents.graph import run_generator
from src.services import evaluator

_HERE = os.path.dirname(__file__)
_DATASET = os.path.join(_HERE, "dataset.json")
_RESULTS_DIR = os.path.join(_HERE, "results")


def load_cases(path: str = _DATASET) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def score_case(case: dict[str, Any], *, run_judge: bool) -> dict[str, Any]:
    """Sinh giáo án cho 1 case rồi chấm. Trả bản ghi gọn để gom + lưu."""
    context = case["context"]
    gen = run_generator(context, [])
    draft = gen.get("draft") or {}
    ev = evaluator.evaluate(draft, context, gen.get("source_chunks") or [], run_judge=run_judge)
    checks = ev["checks"]
    soft = ev["soft"]
    return {
        "id": case["id"],
        "name": case.get("name", case["id"]),
        "gen_used_mock": bool(gen.get("used_mock")),
        "ready": ev["ready"],
        "n_fail": sum(1 for c in checks if c["status"] == "fail"),
        "n_warn": sum(1 for c in checks if c["status"] == "warn"),
        "fails": [c["id"] for c in checks if c["status"] == "fail"],
        "soft_overall": soft.get("overall"),
        "soft_used_mock": bool(soft.get("used_mock")),
        "axes": [{"id": a["id"], "score": a["score"]} for a in soft.get("axes", [])],
    }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    ready = sum(1 for r in records if r["ready"])
    softs = [r["soft_overall"] for r in records if r["soft_overall"] is not None]
    axis_acc: dict[str, list[float]] = {}
    for r in records:
        for a in r["axes"]:
            axis_acc.setdefault(a["id"], []).append(a["score"])
    return {
        "n": n,
        "ready": ready,
        "pct_ready": round(100 * ready / n) if n else 0,
        "avg_soft": round(sum(softs) / len(softs), 2) if softs else None,
        "total_fail": sum(r["n_fail"] for r in records),
        "axis_avg": {k: round(sum(v) / len(v), 2) for k, v in axis_acc.items()},
        "any_gen_mock": any(r["gen_used_mock"] for r in records),
    }


def _prev_run(results_dir: str) -> dict[str, Any] | None:
    files = sorted(glob.glob(os.path.join(results_dir, "run_*.json")))
    if not files:
        return None
    with open(files[-1], encoding="utf-8") as f:
        return json.load(f)


def _arrow(cur: float | None, prev: float | None, *, higher_better: bool = True) -> str:
    if cur is None or prev is None:
        return "  ·  "
    d = round(cur - prev, 2)
    if d == 0:
        return "  =  "
    up = d > 0
    good = up if higher_better else not up
    sign = "▲" if up else "▼"
    return f" {sign}{abs(d):>4} {'✓' if good else '✗'}"


def print_report(summary: dict[str, Any], records: list[dict[str, Any]], prev: dict | None) -> None:
    psum = prev.get("summary") if prev else None
    prev_cases = {c["id"]: c for c in (prev.get("cases", []) if prev else [])}

    print("\n" + "=" * 64)
    print("BENCHMARK GIÁO ÁN — KẾT QUẢ")
    print("=" * 64)
    if summary["any_gen_mock"]:
        print("⚠  CÓ case dùng MOCK khi sinh (thiếu API key/LLM lỗi) — điểm KHÔNG phản ánh model thật.")
    print(f"{'Case':<32}{'Đạt':>5}{'Fail':>5}{'Warn':>5}{'Điểm AI':>9}")
    print("-" * 64)
    for r in records:
        soft = "—" if r["soft_overall"] is None else f"{r['soft_overall']:.2f}"
        delta = _arrow(r["soft_overall"], (prev_cases.get(r["id"]) or {}).get("soft_overall"))
        print(f"{r['name'][:31]:<32}{'✓' if r['ready'] else '✗':>5}{r['n_fail']:>5}{r['n_warn']:>5}{soft:>9}{delta}")
    print("-" * 64)
    pct = summary["pct_ready"]
    avg = "—" if summary["avg_soft"] is None else f"{summary['avg_soft']:.2f}"
    print(f"{'TỔNG':<32}{pct:>4}%{summary['total_fail']:>5}{'':>5}{avg:>9}", end="")
    if psum:
        print(_arrow(summary["avg_soft"], psum.get("avg_soft")))
    else:
        print()
    if summary["axis_avg"]:
        print("\nĐiểm trung bình theo trục (AI judge):")
        for aid, sc in summary["axis_avg"].items():
            pa = (psum or {}).get("axis_avg", {}).get(aid) if psum else None
            print(f"  - {aid:<18}{sc:>5}{_arrow(sc, pa)}")
    if psum:
        print(f"\nSo với lần trước ({prev.get('label') or prev.get('timestamp', '')}):")
        print(f"  Tỉ lệ đạt: {psum.get('pct_ready')}% → {pct}%   |   "
              f"Tổng lỗi: {psum.get('total_fail')} → {summary['total_fail']}")
    else:
        print("\n(Chưa có lần chạy trước để so sánh — đây là baseline.)")
    print("=" * 64 + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark chất lượng sinh giáo án.")
    ap.add_argument("--limit", type=int, default=0, help="Chỉ chạy N case đầu (0 = tất cả).")
    ap.add_argument("--no-judge", action="store_true", help="Bỏ chấm mềm LLM (chỉ rule checks).")
    ap.add_argument("--label", default="", help="Nhãn cho lần chạy (vd tên prompt/model).")
    ap.add_argument("--dataset", default=_DATASET, help="Đường dẫn bộ đề JSON.")
    ap.add_argument("--out", default=_RESULTS_DIR, help="Thư mục lưu kết quả.")
    args = ap.parse_args()

    logging.basicConfig(level=logging.WARNING)
    cases = load_cases(args.dataset)
    if args.limit:
        cases = cases[: args.limit]

    os.makedirs(args.out, exist_ok=True)
    prev = _prev_run(args.out)

    records = []
    for i, case in enumerate(cases, 1):
        print(f"[{i}/{len(cases)}] {case.get('name', case['id'])} … sinh + chấm", flush=True)
        records.append(score_case(case, run_judge=not args.no_judge))

    summary = summarize(records)
    run = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "label": args.label,
        "judge": not args.no_judge,
        "summary": summary,
        "cases": records,
    }
    out_path = os.path.join(args.out, f"run_{datetime.now():%Y%m%d_%H%M%S}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(run, f, ensure_ascii=False, indent=2)

    print_report(summary, records, prev)
    print(f"Đã lưu: {out_path}")


if __name__ == "__main__":
    main()
