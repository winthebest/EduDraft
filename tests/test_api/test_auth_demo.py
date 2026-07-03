"""Test nút 'dùng thử nhanh' POST /auth/demo (tạo acc demo + đăng nhập luôn)."""
from datetime import UTC, datetime, timedelta

import pytest

from src.config import get_settings
from src.services import login_throttle
from src.storage import repositories
from src.storage.database import SessionLocal


@pytest.fixture(autouse=True)
def _reset_demo_throttle():
    """Bộ đếm tạo acc demo là in-memory per-process -> xóa giữa các test cho độc lập."""
    with login_throttle._LOCK:
        login_throttle._demo_hits.clear()
    yield
    with login_throttle._LOCK:
        login_throttle._demo_hits.clear()


async def test_demo_user_created_and_logged_in(client):
    res = await client.post("/api/v1/auth/demo", json={"kind": "user"})
    assert res.status_code == 201, res.text
    user = res.json()["user"]
    assert user["role"] == "user"
    assert user["email"].startswith("dungthu-")

    # Cookie phiên đã set -> gọi được API cần auth ngay.
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == user["email"]

    # Acc demo được đánh dấu demo_token + hạn mức giáo án/tháng CỨNG.
    with SessionLocal() as db:
        row = repositories.get_user_by_email(db, user["email"])
        assert row is not None and row.demo_token
        quota = repositories.get_quota(db, row.id)
        assert quota is not None
        assert quota.monthly_lesson_limit == get_settings().demo_lesson_limit


async def test_demo_admin_is_viewer_only(client):
    res = await client.post("/api/v1/auth/demo", json={"kind": "admin"})
    assert res.status_code == 201, res.text
    user = res.json()["user"]
    assert user["role"] == "admin_viewer"
    assert user["email"].startswith("adminphu-")

    # Đọc dữ liệu quản trị: OK (admin phụ được xem).
    overview = await client.get("/api/v1/admin/metrics/overview")
    assert overview.status_code == 200

    # Ghi (đổi role/khóa user): bị chặn 403 — admin phụ chỉ xem.
    write = await client.patch(
        f"/api/v1/admin/users/{user['id']}", json={"is_active": False}
    )
    assert write.status_code == 403


async def test_demo_rate_limited_per_ip(client):
    limit = get_settings().demo_accounts_per_ip_hour
    for _ in range(limit):
        res = await client.post("/api/v1/auth/demo", json={"kind": "user"})
        assert res.status_code == 201, res.text
    blocked = await client.post("/api/v1/auth/demo", json={"kind": "user"})
    assert blocked.status_code == 429


async def test_demo_disabled_flag(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_login_enabled", False)
    res = await client.post("/api/v1/auth/demo", json={"kind": "user"})
    assert res.status_code == 403


async def test_expired_demo_accounts_cleaned(client):
    res = await client.post("/api/v1/auth/demo", json={"kind": "user"})
    assert res.status_code == 201
    email = res.json()["user"]["email"]

    with SessionLocal() as db:
        row = repositories.get_user_by_email(db, email)
        # Lùi created_at quá TTL -> hàm dọn phải xóa acc (kèm quota, không vướng FK).
        row.created_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=30)
        db.commit()
        removed = repositories.delete_expired_demo_users(db, ttl_days=7)
        assert removed >= 1
        assert repositories.get_user_by_email(db, email) is None
