"""Rate limit PER-MODEL: công tắc tổng, thứ tự resolve, và độc lập giữa các model."""
import types

import pytest

from src.services import rate_limit as rl


def _settings(rpm=0, conc=0, limits=None):
    return types.SimpleNamespace(
        llm_max_rpm=rpm,
        llm_max_concurrency=conc,
        llm_model_limits=limits or {},
        llm_slot_acquire_timeout=0,
    )


@pytest.fixture(autouse=True)
def _reset_state():
    # State per-model là global module -> dọn giữa các test để không rò rỉ.
    rl._semaphores.clear()
    rl._sema_sizes.clear()
    rl._next_allowed.clear()
    yield


def test_off_khi_chua_opt_in(monkeypatch):
    monkeypatch.setattr(rl, "get_settings", lambda: _settings())
    assert rl._resolve_limits("qwen3-max") == (0, 0)  # 1 người/dev -> tắt hoàn toàn


def test_bang_mac_dinh_khi_opt_in(monkeypatch):
    monkeypatch.setattr(rl, "get_settings", lambda: _settings(rpm=45, conc=10))
    assert rl._resolve_limits("qwen3-max") == (300, 8)   # từ bảng
    assert rl._resolve_limits("qwq-plus") == (40, 2)     # cổ chai giữ thấp
    assert rl._resolve_limits("model-la") == (45, 10)    # model lạ -> fallback global


def test_env_override_thang_bang(monkeypatch):
    monkeypatch.setattr(
        rl, "get_settings",
        lambda: _settings(limits={"qwq-plus": {"rpm": 10, "conc": 1}}),
    )
    assert rl._resolve_limits("qwq-plus") == (10, 1)  # override thắng cả bảng


def test_cung_model_gian_cach_khac_model_doc_lap(monkeypatch):
    monkeypatch.setattr(rl, "get_settings", lambda: _settings(rpm=45, conc=10))
    sleeps = []
    monkeypatch.setattr(rl.time, "sleep", lambda s: sleeps.append(round(s, 2)))

    rl._space_out("m1", 60)  # lần đầu m1 -> không chờ
    rl._space_out("m1", 60)  # lần 2 cùng m1 (interval 1.0s) -> chờ ~1.0s
    rl._space_out("m2", 60)  # model KHÁC -> làn riêng, không bị chặn theo

    assert sleeps == [1.0]
