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
import re as _re
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# Logger riêng cho timing -> dễ lọc/grep ("edudraft.timing") tách khỏi log nghiệp vụ.
logger = logging.getLogger("edudraft.timing")

# request_id của request đang xử lý; "-" khi ngoài request (startup, job nền, test).
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# Quy lượt gọi LLM về user/project/kind để đo usage (token/cost/latency theo user).
# Set ở dependency get_current_user (user) + endpoint sinh (project/kind); LAN xuống
# run_in_threadpool nơi call_json chạy nhờ anyio copy contextvars.
current_user_id_var: ContextVar[int | None] = ContextVar("current_user_id", default=None)
current_project_id_var: ContextVar[int | None] = ContextVar("current_project_id", default=None)
current_kind_var: ContextVar[str] = ContextVar("current_kind", default="llm")


def new_request_id() -> str:
    """Sinh + set request_id mới cho contextvar hiện tại (gọi đầu mỗi request)."""
    rid = uuid.uuid4().hex[:8]
    request_id_var.set(rid)
    return rid


_PROJECT_RE = _re.compile(r"/projects/(\d+)")


def set_path_attribution(path: str) -> None:
    """Gắn project_id + operation cho request từ URL (LAN xuống call_json để ghi usage).

    Vd ``/api/v1/projects/5/generate-skeleton`` -> project_id=5, operation='generate-skeleton'.
    """
    match = _PROJECT_RE.search(path or "")
    current_project_id_var.set(int(match.group(1)) if match else None)
    seg = (path or "").rstrip("/").rsplit("/", 1)[-1]
    current_kind_var.set(seg if seg and not seg.isdigit() else "llm")


def install_request_id_log_factory() -> None:
    """Chèn ``request_id`` (từ contextvar) vào MỌI LogRecord.

    Nhờ vậy format có thể dùng ``%(request_id)s`` an toàn ở mọi nơi (kể cả log ngoài
    request -> "-") và mọi dòng log của cùng 1 request mang cùng id để trace. Idempotent.
    """
    old_factory = logging.getLogRecordFactory()
    if getattr(old_factory, "_edudraft_patched", False):
        return

    def factory(*args, **kwargs) -> logging.LogRecord:
        """LogRecord factory bọc factory cũ, gắn thêm ``request_id`` từ contextvar."""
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
