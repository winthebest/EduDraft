#!/usr/bin/env python
"""CLI chaos harness — chạy các profile, ghi results.json + report.md.

    python -m eval.chaos_eval.run                 # 3 profile mặc định
    python -m eval.chaos_eval.run --profiles baseline severe

Không cần network, không API key, không Redis. Tái lập bằng seed trong config."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from eval.chaos_eval.config import ChaosConfig, default_profiles
from eval.chaos_eval.harness import run_profile
from eval.chaos_eval.metrics import compute, summarize_served_by

OUT_DIR = Path("eval/chaos_eval/results")


def _run_all(profiles: list[ChaosConfig]) -> dict:
    payload: dict = {"profiles": []}
    for cfg in profiles:
        traces = run_profile(cfg)
        metrics = compute(traces)
        payload["profiles"].append(
            {
                "config": {
                    "name": cfg.name,
                    "description": cfg.description,
                    "primary_success_rate": cfg.primary_success_rate,
                    "backup_success_rate": cfg.backup_success_rate,
                    "cache_hit_rate": cfg.cache_hit_rate,
                    "n_queries": cfg.n_queries,
                    "seed": cfg.seed,
                    "primary_model": cfg.primary_model,
                    "backup_model": cfg.backup_model,
                    "temperature": cfg.temperature,
                    "max_tokens": cfg.max_tokens,
                },
                "metrics": {k: asdict(v) for k, v in metrics.items()},
                "served_by": summarize_served_by(traces),
                "traces": [asdict(t) for t in traces],
            }
        )
    return payload


def _md_report(payload: dict) -> str:
    lines: list[str] = []
    lines.append("# Chaos / Fallback Resilience — EduDraft AI\n")
    lines.append(
        "> Bằng chứng độ bền: mô phỏng OFFLINE chuỗi **cache → primary → backup → catch(mock)**, "
        "so sánh **CÓ catch vs KHÔNG catch**. Tái lập: `python -m eval.chaos_eval.run`.\n"
    )
    for p in payload["profiles"]:
        c = p["config"]
        m = p["metrics"]
        lines.append(f"\n## Profile `{c['name']}` — {c['description']}\n")
        lines.append(
            f"- Primary **{c['primary_model']}** ({c['primary_success_rate']:.0%}) · "
            f"Backup **{c['backup_model']}** ({c['backup_success_rate']:.0%}) · "
            f"cache {c['cache_hit_rate']:.0%} · {c['n_queries']} query · seed {c['seed']}\n"
        )
        lines.append("| Metric | Giá trị | Mốc | Giải thích |")
        lines.append("|---|---:|---|---|")
        for mv in m.values():
            unit = "" if mv["unit"] == "count" else mv["unit"]
            lines.append(f"| {mv['label']} | {mv['value']:.1f} {unit} | {mv['benchmark']} | {mv['explain']} |")
        sb = p["served_by"]
        lines.append(
            f"\n**Phân bổ tầng phục vụ (có catch):** cache={sb['cache']} · primary={sb['primary']} "
            f"· backup={sb['backup']} · mock={sb['mock']}\n"
        )
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Chaos/Fallback resilience harness (offline).")
    ap.add_argument("--profiles", nargs="*", help="Lọc theo tên profile (mặc định: tất cả).")
    args = ap.parse_args()

    profiles = default_profiles()
    if args.profiles:
        wanted = set(args.profiles)
        profiles = [p for p in profiles if p.name in wanted]
        if not profiles:
            raise SystemExit(f"Không có profile khớp {args.profiles}")

    payload = _run_all(profiles)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "report.md").write_text(_md_report(payload), encoding="utf-8")

    # Tóm tắt ra stdout
    for p in payload["profiles"]:
        m = p["metrics"]
        print(
            f"[{p['config']['name']:9}] "
            f"avail(catch)={m['availability_with_catch']['value']:.0f}% "
            f"avail(no-catch)={m['availability_without_catch']['value']:.0f}% "
            f"catch_rate={m['catch_rate']['value']:.0f}% "
            f"errors_prevented={m['errors_prevented']['value']:.0f} "
            f"privacy_block={m['privacy_block_rate']['value']:.0f}%"
        )
    print(f"\n→ {OUT_DIR/'results.json'}\n→ {OUT_DIR/'report.md'}")


if __name__ == "__main__":
    main()
