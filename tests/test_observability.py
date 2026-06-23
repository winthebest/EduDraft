"""Test helper timing dùng chung (src/observability.py)."""
import logging

import pytest

from src.observability import timed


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
    assert any("node=core LỖI sau" in r.message for r in caplog.records)
