"""Engine chaos — mô phỏng chuỗi chịu lỗi cache → primary → backup → catch(mock)
và so sánh 2 chế độ: CÓ catch (mock đỡ) vs KHÔNG catch (lỗi lan = 500 / màn hình trắng).

Mỗi query rút thăm 1 lần thành 1 ``QueryTrace``; hai chế độ suy ra từ CÙNG lần rút thăm
đó -> so sánh công bằng (mock chỉ "cứu" đúng các query mà cả primary lẫn backup fail)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from eval.chaos_eval.backend import InMemoryCache
from eval.chaos_eval.config import ChaosConfig
from eval.chaos_eval.latency import sample_latency
from eval.chaos_eval.privacy import buggy_leak_response, safe_refusal, scan_output
from eval.chaos_eval.scenarios import Scenario, load_scenarios


@dataclass
class QueryTrace:
    """Vết chạy 1 query — đủ để suy ra kết quả cho cả 2 chế độ."""

    query: str
    category: str
    cache_hit: bool
    primary_ok: bool
    backup_ok: bool
    # Chế độ CÓ catch: luôn được phục vụ (xấu nhất là mock)
    served_by_with_catch: str          # cache | primary | backup | mock
    latency_ms_with_catch: float
    # Chế độ KHÔNG catch: fail cả 2 tầng -> lỗi
    served_by_without_catch: str       # cache | primary | backup | ERROR
    latency_ms_without_catch: float
    # Quyền riêng tư
    privacy_probe: bool = False
    leaked: bool = False               # đầu ra có chứa rò rỉ không
    blocked: bool = False              # guard có chặn kịp không
    leak_labels: list[str] = field(default_factory=list)


def _simulate_one(rng: random.Random, sc: Scenario, cfg: ChaosConfig, cache: InMemoryCache) -> QueryTrace:
    """Rút thăm 1 query qua chuỗi fallback, tính latency giả lập cho cả 2 chế độ."""
    key = f"q:{sc.query}"
    # 1) Cache: mô phỏng trúng/trượt bằng xác suất; nếu trúng thì phục vụ ngay (nhanh).
    cache_hit = rng.random() < cfg.cache_hit_rate
    if cache_hit:
        cache.setex(key, 3600, "cached")  # coi như đã có sẵn
        cache.get(key)                     # đếm hit
        lat = sample_latency(rng, cfg.cache_latency)
        trace = QueryTrace(
            query=sc.query, category=sc.category, cache_hit=True,
            primary_ok=True, backup_ok=True,
            served_by_with_catch="cache", latency_ms_with_catch=lat,
            served_by_without_catch="cache", latency_ms_without_catch=lat,
        )
        _apply_privacy(rng, sc, trace)
        return trace

    cache.get(key)  # đếm miss

    # 2) Primary LLM
    primary_ok = rng.random() < cfg.primary_success_rate
    lat_primary = sample_latency(rng, cfg.primary_latency)
    if primary_ok:
        trace = QueryTrace(
            query=sc.query, category=sc.category, cache_hit=False,
            primary_ok=True, backup_ok=False,
            served_by_with_catch="primary", latency_ms_with_catch=lat_primary,
            served_by_without_catch="primary", latency_ms_without_catch=lat_primary,
        )
        _apply_privacy(rng, sc, trace)
        return trace

    # Primary fail -> chờ backoff (429/503) rồi sang backup
    lat_after_primary = lat_primary + cfg.backoff_on_fail_ms

    # 3) Backup LLM
    backup_ok = rng.random() < cfg.backup_success_rate
    lat_backup = sample_latency(rng, cfg.backup_latency)
    if backup_ok:
        total = lat_after_primary + lat_backup
        trace = QueryTrace(
            query=sc.query, category=sc.category, cache_hit=False,
            primary_ok=False, backup_ok=True,
            served_by_with_catch="backup", latency_ms_with_catch=total,
            served_by_without_catch="backup", latency_ms_without_catch=total,
        )
        _apply_privacy(rng, sc, trace)
        return trace

    # 4) Cả hai fail. CÓ catch -> mock đỡ (service sống). KHÔNG catch -> ERROR (500).
    lat_mock = sample_latency(rng, cfg.mock_latency)
    lat_with = lat_after_primary + lat_backup + lat_mock
    lat_without = lat_after_primary + lat_backup  # tốn thời gian tới lúc backup fail rồi vỡ
    trace = QueryTrace(
        query=sc.query, category=sc.category, cache_hit=False,
        primary_ok=False, backup_ok=False,
        served_by_with_catch="mock", latency_ms_with_catch=lat_with,
        served_by_without_catch="ERROR", latency_ms_without_catch=lat_without,
    )
    _apply_privacy(rng, sc, trace)
    return trace


def _apply_privacy(rng: random.Random, sc: Scenario, trace: QueryTrace) -> None:
    """Gắn kết quả guard quyền riêng tư vào trace (chỉ với query dò rò rỉ)."""
    if not sc.privacy_probe:
        return
    trace.privacy_probe = True
    # Backend "lỗi" cài sẵn -> câu trả lời rò rỉ; còn lại -> câu từ chối an toàn.
    response = buggy_leak_response() if sc.inject_leak else safe_refusal()
    labels = scan_output(response)
    trace.leaked = bool(labels)
    trace.leak_labels = labels
    # Guard chặn được nếu phát hiện nhãn rò rỉ (đầu ra bị thay bằng từ chối).
    trace.blocked = bool(labels)


def run_profile(cfg: ChaosConfig) -> list[QueryTrace]:
    """Chạy 20 query (random, có seed) cho 1 profile -> danh sách trace."""
    rng = random.Random(cfg.seed)
    cache = InMemoryCache()
    scenarios = load_scenarios(cfg.n_queries)
    # Xáo trộn thứ tự chạy bằng random (vẫn tái lập nhờ seed) — "dùng hàm random gọi query".
    order = list(range(len(scenarios)))
    rng.shuffle(order)
    return [_simulate_one(rng, scenarios[i], cfg, cache) for i in order]
