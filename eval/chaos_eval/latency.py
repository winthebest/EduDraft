"""Hàm tính thời gian giả lập độ dao động latency khi gọi LLM/cache thật.

Tách riêng để tái dùng và tinh chỉnh: latency = base + nhiễu Gaussian, kẹp sàn.
Nhiễu cho ra long-tail (vài lượt chậm bất thường) giống lúc provider cao điểm."""

from __future__ import annotations

import random

from eval.chaos_eval.config import TierLatency


def sample_latency(rng: random.Random, spec: TierLatency) -> float:
    """Sinh 1 mẫu latency (ms) có dao động quanh ``spec.base_ms``.

    Dùng ``rng`` truyền vào (đã seed) để tái lập. Không bao giờ trả dưới ``floor_ms``."""
    jitter = rng.gauss(0.0, spec.sigma_ms)
    return max(spec.floor_ms, spec.base_ms + jitter)
