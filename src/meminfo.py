"""Đo RAM tiến trình bằng thư viện chuẩn — thay cho Metrics trả phí của Render.

Render free 512MB; nếu generate đẩy RSS chạm trần -> OOM -> worker bị kill -> 502.
Log con số này để biết app cách trần bao xa mà không cần gói VIP.
"""

from __future__ import annotations


def peak_rss_mb() -> float:
    """RSS đỉnh của tiến trình (MB). -1 nếu nền tảng không hỗ trợ (vd Windows dev)."""
    try:
        import resource  # chỉ có trên Unix/Linux (Render); Windows sẽ ImportError
    except ImportError:
        return -1.0
    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(kb / 1024, 1)  # ru_maxrss = KB trên Linux
