"""Quota & kiểm soát chi phí (GĐ5): xem tình trạng, đặt override, chặn khi vượt, cảnh báo."""


async def _me(client):
    return (await client.get("/api/v1/auth/me")).json()


async def test_quota_status_default_unlimited(auth_client):
    me = await _me(auth_client)
    res = await auth_client.get(f"/api/v1/admin/users/{me['id']}/quota")
    assert res.status_code == 200, res.text
    body = res.json()
    # Mặc định env = 0 -> không giới hạn -> limits None, trạng thái bình thường.
    assert body["limits"]["cost"] is None
    assert body["state"] == "normal"
    assert body["has_override"] is False
    assert {"usage", "pct", "worst_dim"} <= set(body)


async def test_non_admin_cannot_view_quota(client):
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": "q.normal@example.com", "password": "secret123", "display_name": "Người Q"},
    )
    uid = res.json()["user"]["id"]
    await client.post(
        "/api/v1/auth/login", json={"email": "q.normal@example.com", "password": "secret123"}
    )
    res = await client.get(f"/api/v1/admin/users/{uid}/quota")
    assert res.status_code == 403


async def test_quota_update_sets_override_and_audits(auth_client):
    me = await _me(auth_client)
    res = await auth_client.patch(
        f"/api/v1/admin/users/{me['id']}/quota",
        json={"monthly_cost_limit": 5.0, "monthly_lesson_limit": 10},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["limits"]["cost"] == 5.0
    assert body["limits"]["lessons"] == 10
    assert body["has_override"] is True

    logs = (await auth_client.get("/api/v1/admin/audit-logs")).json()
    assert any(it["action"] == "quota.update" for it in logs["items"])


async def test_quota_update_empty_payload_422(auth_client):
    me = await _me(auth_client)
    res = await auth_client.patch(f"/api/v1/admin/users/{me['id']}/quota", json={})
    assert res.status_code == 422


async def test_user_list_and_detail_include_quota(auth_client):
    me = await _me(auth_client)
    users = (await auth_client.get("/api/v1/admin/users")).json()["items"]
    row = next(u for u in users if u["id"] == me["id"])
    assert "quota_state" in row and "quota_pct" in row

    detail = (await auth_client.get(f"/api/v1/admin/users/{me['id']}")).json()
    assert detail["quota"] is not None
    assert "state" in detail["quota"]


async def test_settings_expose_default_quota(auth_client):
    s = (await auth_client.get("/api/v1/admin/settings")).json()
    assert "quota" in s
    for k in ["enforce", "default_cost_usd", "default_tokens", "default_lessons"]:
        assert k in s["quota"]


async def test_quota_blocks_generation_when_exceeded(auth_client, sample_project):
    """Bật enforce + đặt hạn mức 1 giáo án/tháng -> sinh bị chặn 429 (đã có 1 giáo án)."""
    from src.config import get_settings

    me = await _me(auth_client)
    await auth_client.patch(
        f"/api/v1/admin/users/{me['id']}/quota",
        json={"monthly_lesson_limit": 1, "enabled": True},
    )
    settings = get_settings()
    settings.quota_enforce = True
    try:
        res = await auth_client.post(
            f"/api/v1/projects/{sample_project['id']}/generate-skeleton"
        )
        assert res.status_code == 429, res.text
        assert "hạn mức" in res.json()["detail"]
    finally:
        settings.quota_enforce = False
        # Gỡ override để không ảnh hưởng test khác.
        await auth_client.patch(
            f"/api/v1/admin/users/{me['id']}/quota", json={"enabled": False}
        )


async def test_quota_not_enforced_when_flag_off(auth_client, sample_project):
    """Enforce TẮT (mặc định) -> dù vượt vẫn không chặn (không trả 429)."""
    me = await _me(auth_client)
    await auth_client.patch(
        f"/api/v1/admin/users/{me['id']}/quota",
        json={"monthly_lesson_limit": 1, "enabled": True},
    )
    try:
        res = await auth_client.post(
            f"/api/v1/projects/{sample_project['id']}/generate-skeleton"
        )
        assert res.status_code != 429, res.text
    finally:
        await auth_client.patch(
            f"/api/v1/admin/users/{me['id']}/quota", json={"enabled": False}
        )


async def test_quota_alert_in_dashboard(auth_client, sample_project):
    me = await _me(auth_client)
    await auth_client.patch(
        f"/api/v1/admin/users/{me['id']}/quota",
        json={"monthly_lesson_limit": 1, "enabled": True},
    )
    try:
        dash = (await auth_client.get("/api/v1/admin/metrics/dashboard?range=7d")).json()
        assert any("hạn mức" in a["message"] for a in dash["alerts"])
    finally:
        await auth_client.patch(
            f"/api/v1/admin/users/{me['id']}/quota", json={"enabled": False}
        )
