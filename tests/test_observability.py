"""Test helper timing + request-id trace (src/observability.py)."""
import logging

import pytest

from src.observability import (
    install_request_id_log_factory,
    new_request_id,
    request_id_var,
    timed,
)


def test_timed_logs_elapsed_on_success(caplog):
    with caplog.at_level(logging.INFO, logger="edudraft.timing"):
        with timed("node=core"):
            pass
    assert any("node=core trong" in r.message for r in caplog.records)


def test_timed_logs_and_reraises_on_error(caplog):
    with caplog.at_level(logging.WARNING, logger="edudraft.timing"):
        with pytest.raises(ValueError):
            with timed("node=core"):
                raise ValueError("boom")
    # log kèm loại exception để biết lỗi gì
    assert any("node=core LỖI sau" in r.getMessage() and "ValueError" in r.getMessage()
               for r in caplog.records)


def test_new_request_id_sets_contextvar():
    rid = new_request_id()
    assert len(rid) == 8
    assert request_id_var.get() == rid


def test_log_factory_injects_request_id():
    install_request_id_log_factory()  # idempotent
    rid = new_request_id()
    record = logging.getLogRecordFactory()(
        "x", logging.INFO, "f.py", 1, "msg", None, None
    )
    assert record.request_id == rid
