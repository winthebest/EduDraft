"""Tiện ích quan sát: đo thời gian + log thống nhất cho toàn project.

Triết lý: log ở các ĐIỂM CẮT NGANG (middleware HTTP, lần gọi LLM, từng node generate)
thay vì rải log khắp mọi hàm -> phủ rộng mà ít nhiễu. Độ chi tiết bật/tắt qua LOG_LEVEL
trong .env (DEBUG/INFO/WARNING/ERROR).

Dùng:
    from src.observability import timed
    with timed("node=core"):
        ...                      # -> log "node=core trong 12.34s"
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager

# Logger riêng cho timing -> dễ lọc/grep ("edudraft.timing") tách khỏi log nghiệp vụ.
logger = logging.getLogger("edudraft.timing")


@contextmanager
def timed(
    label: str,
    *,
    log: logging.Logger | None = None,
    level: int = logging.INFO,
) -> Iterator[None]:
    """Đo thời gian khối lệnh và log ``"<label> trong X.XXs"``.

    Lỗi cũng được log kèm elapsed (mức WARNING) rồi ném tiếp -> không nuốt exception.
    """
    log = log or logger
    start = time.perf_counter()
    try:
        yield
    except Exception:
        log.warning("%s LỖI sau %.2fs", label, time.perf_counter() - start)
        raise
    else:
        log.log(level, "%s trong %.2fs", label, time.perf_counter() - start)
