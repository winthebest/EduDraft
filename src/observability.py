"""Tiện ích quan sát: request-id (trace), đo thời gian, log thống nhất cho toàn project.

Triết lý: log ở các ĐIỂM CẮT NGANG (middleware HTTP, lần gọi LLM, từng node generate)
thay vì rải log khắp mọi hàm -> phủ rộng mà ít nhiễu. Độ chi tiết bật/tắt qua LOG_LEVEL
trong .env (DEBUG/INFO/WARNING/ERROR).

Trace lỗi: mỗi request gắn 1 ``request_id`` ngắn (contextvar) -> chèn vào MỌI dòng log
của request đó (qua LogRecord factory). Lần theo 1 request hỏng: ``grep <id>`` ra cả đường
đi (request -> node -> LLM -> lỗi). Dùng:
    from src.observability import timed
    with timed("node=core"):
        ...                      # -> log "node=core trong 12.34s"
"""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# Logger riêng cho timing -> dễ lọc/grep ("edudraft.timing") tách khỏi log nghiệp vụ.
logger = logging.getLogger("edudraft.timing")

# request_id của request đang xử lý; "-" khi ngoài request (startup, job nền, test).
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def new_request_id() -> str:
    """Sinh + set request_id mới cho contextvar hiện tại (gọi đầu mỗi request)."""
    rid = uuid.uuid4().hex[:8]
    request_id_var.set(rid)
    return rid


def install_request_id_log_factory() -> None:
    """Chèn ``request_id`` (từ contextvar) vào MỌI LogRecord.

    Nhờ vậy format có thể dùng ``%(request_id)s`` an toàn ở mọi nơi (kể cả log ngoài
    request -> "-") và mọi dòng log của cùng 1 request mang cùng id để trace. Idempotent.
    """
    old_factory = logging.getLogRecordFactory()
    if getattr(old_factory, "_edudraft_patched", False):
        return

    def factory(*args, **kwargs):
        record = old_factory(*args, **kwargs)
        record.request_id = request_id_var.get()
        return record

    factory._edudraft_patched = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(factory)


@contextmanager
def timed(
    label: str,
    *,
    log: logging.Logger | None = None,
    level: int = logging.INFO,
) -> Iterator[None]:
    """Đo thời gian khối lệnh và log ``"<label> trong X.XXs"``.

    Lỗi: log kèm elapsed + loại exception (mức WARNING) rồi ném tiếp -> không nuốt lỗi.
    """
    log = log or logger
    start = time.perf_counter()
    try:
        yield
    except Exception as exc:
        log.warning(
            "%s LỖI sau %.2fs: %s: %s",
            label,
            time.perf_counter() - start,
            type(exc).__name__,
            exc,
        )
        raise
    else:
        log.log(level, "%s trong %.2fs", label, time.perf_counter() - start)
