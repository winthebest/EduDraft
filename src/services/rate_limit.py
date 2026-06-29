"""Rate limit GLOBAL (per-process) cho lời gọi LLM — chống 429 khi nhiều user dùng CHUNG quota.

Hai cơ chế (bật/tắt qua .env, xem Settings.llm_max_rpm / llm_max_concurrency):
- **Giãn cách RPM**: đảm bảo tối thiểu ``60/rpm`` giây giữa hai lần gọi (toàn tiến trình) ->
  không vượt trần request/phút của nhà cung cấp.
- **Giới hạn đồng thời**: tối đa N call LLM in-flight cùng lúc -> không mở ồ ạt kết nối.

Dùng threading primitives vì ``call_json`` chạy trong threadpool (blocking) — chờ ở đây = xếp
hàng thay vì bị 429. Render free 1 instance nên per-process là đủ; nhiều instance cần Redis
(chưa làm — xem [[llm-provider-qwen-dashscope]]).
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager

from src.config import get_settings

_interval_lock = threading.Lock()
_next_allowed = 0.0  # monotonic time: thời điểm sớm nhất được phép gọi LLM tiếp

_sema_lock = threading.Lock()
_semaphore: threading.Semaphore | None = None
_sema_size = 0


def _get_semaphore(size: int) -> threading.Semaphore:
    """Semaphore dùng chung; tạo lại nếu cấu hình đổi (hiếm — settings được cache)."""
    global _semaphore, _sema_size
    with _sema_lock:
        if _semaphore is None or _sema_size != size:
            _semaphore = threading.Semaphore(size)
            _sema_size = size
        return _semaphore


def _space_out(rpm: int) -> None:
    """Chặn cho tới khi đủ giãn cách 60/rpm giây kể từ lần gọi trước (toàn tiến trình)."""
    if rpm <= 0:
        return
    interval = 60.0 / rpm
    global _next_allowed
    with _interval_lock:
        now = time.monotonic()
        wait = _next_allowed - now
        if wait > 0:
            time.sleep(wait)
            now = time.monotonic()
        _next_allowed = now + interval


@contextmanager
def llm_slot():
    """Giữ 1 'suất' gọi LLM: chiếm slot đồng thời + chờ tới lượt theo RPM. No-op nếu tắt (0)."""
    s = get_settings()
    sema = _get_semaphore(s.llm_max_concurrency) if s.llm_max_concurrency > 0 else None
    acquired = False
    if sema:
        timeout = s.llm_slot_acquire_timeout
        if timeout > 0:
            acquired = sema.acquire(timeout=timeout)
            if not acquired:
                # Fail-open: quá hạn chờ -> chạy tiếp không giữ slot (tránh khoá cứng) nhưng cảnh báo.
                import logging

                logging.getLogger(__name__).warning(
                    "llm_slot: chờ suất đồng thời quá %ds -> bỏ qua giới hạn (fail-open)", timeout
                )
        else:
            sema.acquire()
            acquired = True
    try:
        _space_out(s.llm_max_rpm)
        yield
    finally:
        if acquired:
            sema.release()
