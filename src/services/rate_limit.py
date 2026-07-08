"""Rate limit PER-MODEL (per-process) cho lời gọi LLM — chống 429 khi nhiều user dùng CHUNG quota.

Trần RPM/TPM của DashScope là **theo từng model** (mỗi model một làn riêng, gộp theo account),
nên limiter cũng chia theo model: mỗi model có semaphore đồng thời + bộ giãn cách RPM RIÊNG. Nhờ
vậy khi rải tải qua nhiều model, throughput cộng dồn thay vì bị một cổng chung bóp.

Thứ tự lấy giới hạn (rpm, conc) cho 1 model:
1. ``Settings.llm_model_limits[model]`` — ghi đè từ .env (JSON).
2. ``_DEFAULT_MODEL_LIMITS[model]`` — bảng mặc định bên dưới (đặt DƯỚI trần thật DashScope).
3. ``Settings.llm_max_rpm`` / ``llm_max_concurrency`` — fallback global cho model lạ.

Dùng threading primitives vì ``call_json`` chạy trong threadpool (blocking) — chờ ở đây = xếp
hàng thay vì bị 429. Per-process: nhiều instance Render cần Redis (chưa làm — [[llm-provider-qwen-dashscope]]).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

from src.config import get_settings

logger = logging.getLogger(__name__)

# Trần MẶC ĐỊNH per-model — đặt DƯỚI trần thật DashScope (Singapore, nguồn: Model Studio Rate
# limits) để có margin an toàn. qwq-plus là CỔ CHAI (60 RPM / 100k TPM) -> giữ thấp.
_DEFAULT_MODEL_LIMITS: dict[str, tuple[int, int]] = {
    "qwen3-max": (300, 8),  # trần 600 RPM / 1M TPM
    "qwen-turbo": (300, 8),  # 600 RPM / 5M TPM
    "qwen-flash": (300, 8),  # 600 RPM / 5M TPM
    "qwen3.5-plus": (500, 12),  # 15000 RPM / 5M TPM
    "qwen3.7-plus": (500, 12),  # 15000 RPM / 5M TPM
    "qwen3.5-flash": (500, 12),  # 15000 RPM / 5M TPM
    "qwq-plus": (40, 2),  # 60 RPM / 100k TPM — cổ chai, giữ thấp
    "qwen-vl-plus": (200, 5),  # vision (OCR)
    "qwen-vl-max": (200, 5),  # vision (OCR)
}

_lock = threading.Lock()  # bảo vệ các dict per-model bên dưới (giữ ngắn, KHÔNG giữ khi sleep)
_semaphores: dict[str, threading.Semaphore] = {}
_sema_sizes: dict[str, int] = {}
_next_allowed: dict[str, float] = {}  # model -> monotonic time sớm nhất được gọi tiếp


def _resolve_limits(model: str) -> tuple[int, int]:
    """(rpm, conc) cho model: override .env > bảng mặc định > global fallback.

    Công tắc tổng: rate limit chỉ BẬT khi .env opt-in (llm_max_rpm/llm_max_concurrency > 0 hoặc
    có llm_model_limits). Chưa opt-in -> (0, 0) = TẮT, giữ nguyên hành vi 1 người / test.
    """
    s = get_settings()
    override = (s.llm_model_limits or {}).get(model)
    if override:
        return int(override.get("rpm", 0)), int(override.get("conc", 0))
    if s.llm_max_rpm <= 0 and s.llm_max_concurrency <= 0 and not s.llm_model_limits:
        return (0, 0)  # chưa opt-in -> tắt hoàn toàn
    if model in _DEFAULT_MODEL_LIMITS:
        return _DEFAULT_MODEL_LIMITS[model]
    return s.llm_max_rpm, s.llm_max_concurrency


def _get_semaphore(model: str, size: int) -> threading.Semaphore | None:
    """Semaphore RIÊNG cho model; tạo lại nếu cấu hình size đổi (hiếm — settings cache)."""
    if size <= 0:
        return None
    with _lock:
        if _semaphores.get(model) is None or _sema_sizes.get(model) != size:
            _semaphores[model] = threading.Semaphore(size)
            _sema_sizes[model] = size
        return _semaphores[model]


def _space_out(model: str, rpm: int) -> None:
    """Chờ tới lượt theo RPM của RIÊNG model. Đặt trước 'suất' trong lock (ngắn) rồi sleep
    NGOÀI lock để model khác không bị chặn theo; nhiều caller cùng model tự xếp hàng."""
    if rpm <= 0:
        return
    interval = 60.0 / rpm
    with _lock:
        now = time.monotonic()
        start = max(now, _next_allowed.get(model, 0.0))  # suất của caller này
        _next_allowed[model] = start + interval  # đặt trước cho caller kế
        sleep_for = start - now
    if sleep_for > 0:
        time.sleep(sleep_for)


@contextmanager
def llm_slot(model: str) -> Iterator[None]:
    """Giữ 1 'suất' gọi LLM cho MODEL: chiếm slot đồng thời + giãn cách RPM riêng model.

    No-op nếu model không có giới hạn (rpm & conc <= 0). ``model`` rỗng -> dùng fallback global.
    """
    rpm, conc = _resolve_limits(model or "")
    sema = _get_semaphore(model or "", conc)
    acquired = False
    if sema:
        timeout = get_settings().llm_slot_acquire_timeout
        if timeout > 0:
            acquired = sema.acquire(timeout=timeout)
            if not acquired:
                # Fail-open: quá hạn chờ -> chạy tiếp không giữ slot (tránh khoá cứng) nhưng cảnh báo.
                logger.warning(
                    "llm_slot[%s]: chờ suất đồng thời quá %ds -> bỏ qua giới hạn (fail-open)",
                    model,
                    timeout,
                )
        else:
            sema.acquire()
            acquired = True
    try:
        _space_out(model or "", rpm)
        yield
    finally:
        if acquired and sema is not None:
            sema.release()
