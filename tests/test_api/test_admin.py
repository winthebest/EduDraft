"""Admin API tests: phân quyền + quản lý user (chỉ admin)."""


async def _register(client, email, password="secret123", name="User"):
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": name},
    )
    assert res.status_code == 201, res.text
    user = res.json()["user"]
    # Register giờ TỰ đăng nhập (đặt cookie user mới). Các test admin gọi helper này khi đang
    # là admin chính (env test) rồi tiếp tục thao tác admin -> đăng nhập lại để giữ phiên admin.
    await client.post(
        "/api/v1/auth/login", json={"email": "admin@test.local", "password": "admin-test-123"}
    )
    return user


async def _login(client, email, password="secret123"):
    res = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    return res


async def test_me_returns_role(auth_client):
    me = await auth_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "admin"  # auth_client = admin chính seed từ env test


async def test_non_admin_cannot_list_users(client):
    await _register(client, "normal.user@example.com")
    await _login(client, "normal.user@example.com")
    res = await client.get("/api/v1/admin/users")
    assert res.status_code == 403


async def test_admin_can_list_users(auth_client):
    await _register(auth_client, "listed.user@example.com")
    res = await auth_client.get("/api/v1/admin/users")
    assert res.status_code == 200, res.text
    body = res.json()
    assert {"total", "page", "page_size", "items"} <= body.keys()
    emails = {u["email"] for u in body["items"]}
    assert "demo@edudraft.ai" in emails  # demo vẫn được seed (giờ role user)
    assert "listed.user@example.com" in emails


async def test_list_users_pagination(auth_client):
    for i in range(6):
        await _register(auth_client, f"pageuser{i}@example.com")
    p1 = (await auth_client.get("/api/v1/admin/users?page=1&page_size=3")).json()
    p2 = (await auth_client.get("/api/v1/admin/users?page=2&page_size=3")).json()
    assert p1["total"] >= 7 and p1["page_size"] == 3
    assert len(p1["items"]) == 3 and len(p2["items"]) == 3
    # Trang không chồng nhau.
    ids1 = {u["id"] for u in p1["items"]}
    ids2 = {u["id"] for u in p2["items"]}
    assert ids1.isdisjoint(ids2)


async def test_list_users_filter_by_role_and_search(auth_client):
    u = await _register(auth_client, "rolefilter.target@example.com")
    await auth_client.patch(f"/api/v1/admin/users/{u['id']}", json={"role": "admin"})

    # Lọc role=admin -> có target, không có demo user thường.
    admins = (await auth_client.get("/api/v1/admin/users?role=admin")).json()
    admin_emails = {x["email"] for x in admins["items"]}
    assert "rolefilter.target@example.com" in admin_emails
    assert "demo@edudraft.ai" not in admin_emails
    assert all(x["role"] == "admin" for x in admins["items"])

    # Tìm theo email.
    found = (await auth_client.get("/api/v1/admin/users?q=rolefilter.target")).json()
    assert {x["email"] for x in found["items"]} == {"rolefilter.target@example.com"}
    assert found["total"] == 1


async def test_list_users_filter_by_active(auth_client):
    u = await _register(auth_client, "lockedfilter@example.com")
    await auth_client.patch(f"/api/v1/admin/users/{u['id']}", json={"is_active": False})
    locked = (await auth_client.get("/api/v1/admin/users?active=false")).json()
    assert "lockedfilter@example.com" in {x["email"] for x in locked["items"]}
    assert all(x["is_active"] is False for x in locked["items"])


async def test_admin_can_lock_user_blocks_login(auth_client):
    user = await _register(auth_client, "lock.me@example.com")
    res = await auth_client.patch(
        f"/api/v1/admin/users/{user['id']}", json={"is_active": False}
    )
    assert res.status_code == 200, res.text
    assert res.json()["is_active"] is False

    # User bị khóa không đăng nhập được nữa.
    locked = await _login(auth_client, "lock.me@example.com")
    assert locked.status_code == 403


async def test_admin_can_change_role(auth_client):
    user = await _register(auth_client, "promote.me@example.com")
    res = await auth_client.patch(
        f"/api/v1/admin/users/{user['id']}", json={"role": "admin"}
    )
    assert res.status_code == 200, res.text
    assert res.json()["role"] == "admin"


async def test_admin_cannot_lock_self(auth_client):
    me = await auth_client.get("/api/v1/auth/me")
    my_id = me.json()["id"]
    res = await auth_client.patch(
        f"/api/v1/admin/users/{my_id}", json={"is_active": False}
    )
    assert res.status_code == 400


async def test_admin_can_delete_user(auth_client):
    user = await _register(auth_client, "delete.me@example.com")
    res = await auth_client.delete(f"/api/v1/admin/users/{user['id']}")
    assert res.status_code == 204

    listing = await auth_client.get("/api/v1/admin/users")
    emails = {u["email"] for u in listing.json()["items"]}
    assert "delete.me@example.com" not in emails


async def test_admin_content_lists_users_with_projects(auth_client, sample_project):
    res = await auth_client.get("/api/v1/admin/content")
    assert res.status_code == 200, res.text
    rows = res.json()
    mine = next(r for r in rows if r["email"] == "admin@test.local")
    assert mine["project_count"] >= 1
    titles = {p["title"] for p in mine["projects"]}
    assert sample_project["title"] in titles
    assert "material_count" in mine


async def test_admin_lessons_flat_list(auth_client, sample_project):
    res = await auth_client.get("/api/v1/admin/lessons")
    assert res.status_code == 200, res.text
    rows = res.json()
    row = next(r for r in rows if r["id"] == sample_project["id"])
    assert row["owner_email"] == "admin@test.local"
    assert "material_count" in row and "status" in row


async def test_non_admin_cannot_access_content(client):
    await _register(client, "content.peek@example.com")
    await _login(client, "content.peek@example.com")
    res = await client.get("/api/v1/admin/content")
    assert res.status_code == 403


async def test_usage_events_listing_and_filter(auth_client):
    from src.observability import current_user_id_var
    from src.services.usage import record_event

    me = (await auth_client.get("/api/v1/auth/me")).json()
    tok = current_user_id_var.set(me["id"])
    try:
        record_event(
            ok=True,
            used_mock=False,
            model="qwen-max",
            input_tokens=10,
            output_tokens=5,
            tokens_estimated=True,
            latency_ms=900,
        )
        record_event(ok=False, used_mock=False, model="qwen-max", error_type="rate_limit")
    finally:
        current_user_id_var.reset(tok)

    res = await auth_client.get("/api/v1/admin/ai/usage/events?page=1&page_size=50")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] >= 2
    ev = body["items"][0]
    for k in ["provider", "tokens_estimated", "error_type", "total_tokens", "request_id"]:
        assert k in ev
    assert any(e["provider"] == "qwen" for e in body["items"])

    errs = await auth_client.get("/api/v1/admin/ai/usage/events?ok=false")
    assert all(it["ok"] is False for it in errs.json()["items"])


async def test_ai_errors_and_costs_overview(auth_client):
    from src.observability import current_project_id_var, current_user_id_var
    from src.services.usage import record_event

    me = (await auth_client.get("/api/v1/auth/me")).json()
    ut = current_user_id_var.set(me["id"])
    pt = current_project_id_var.set(1)
    try:
        record_event(
            ok=True, used_mock=False, model="qwen-max",
            input_tokens=100, output_tokens=50, latency_ms=1200,
        )
        record_event(ok=False, used_mock=False, model="qwen-max", error_type="timeout")
    finally:
        current_user_id_var.reset(ut)
        current_project_id_var.reset(pt)

    err = (await auth_client.get("/api/v1/admin/ai/errors")).json()
    assert err["error_calls"] >= 1
    assert "latency_p99_ms" in err
    assert any(t["error_type"] == "timeout" for t in err["by_type"])

    cost = (await auth_client.get("/api/v1/admin/ai/costs")).json()
    assert "by_model" in cost and "top_lessons" in cost and "forecast_month_usd" in cost
    assert any(r["model"] == "qwen-max" for r in cost["by_model"])


async def test_resources_and_settings(auth_client):
    res = await auth_client.get("/api/v1/admin/resources")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    settings = (await auth_client.get("/api/v1/admin/settings")).json()
    assert "pricing" in settings and "baselines" in settings
    assert any(p["model"] == "qwen-max" for p in settings["pricing"])


async def test_audit_log_records_user_actions(auth_client):
    user = await _register(auth_client, "audit.target@example.com")
    await auth_client.patch(f"/api/v1/admin/users/{user['id']}", json={"is_active": False})
    await auth_client.patch(f"/api/v1/admin/users/{user['id']}", json={"role": "admin"})

    logs = (await auth_client.get("/api/v1/admin/audit-logs")).json()
    actions = {it["action"] for it in logs["items"]}
    assert "user.lock" in actions
    assert "role.grant" in actions
    assert any(it["actor_email"] == "admin@test.local" for it in logs["items"])


async def test_user_detail(auth_client, sample_project):
    me = (await auth_client.get("/api/v1/auth/me")).json()
    res = await auth_client.get(f"/api/v1/admin/users/{me['id']}")
    assert res.status_code == 200, res.text
    d = res.json()
    assert d["user"]["email"] == "admin@test.local"
    assert any(le["title"] == sample_project["title"] for le in d["lessons"])
    assert "events" in d and "audit" in d


async def test_user_detail_404(auth_client):
    res = await auth_client.get("/api/v1/admin/users/999999")
    assert res.status_code == 404


async def test_dashboard_and_timeseries(auth_client, sample_project):
    dash = (await auth_client.get("/api/v1/admin/metrics/dashboard?range=7d")).json()
    assert dash["range"] == "7d"
    for k in ["summary", "comparison", "alerts", "baselines"]:
        assert k in dash
    for k in ["active_users", "lessons", "tokens", "cost_usd", "success_rate"]:
        assert k in dash["summary"]
    # sample_project vừa tạo -> nằm trong cửa sổ 7 ngày
    assert dash["summary"]["lessons"] >= 1

    ts = (await auth_client.get("/api/v1/admin/metrics/timeseries?range=7d")).json()
    assert isinstance(ts, list) and len(ts) >= 1
    assert {"date", "lessons", "active_users", "tokens", "cost"} <= set(ts[0])


async def test_metrics_overview_shape(auth_client):
    res = await auth_client.get("/api/v1/admin/metrics/overview")
    assert res.status_code == 200, res.text
    body = res.json()
    for key in [
        "users_total",
        "projects_today",
        "llm_calls_total",
        "tokens_today",
        "cost_month_usd",
        "success_rate",
        "mock_rate",
        "latency_p95_ms",
        "baselines",
    ]:
        assert key in body, key


async def test_usage_event_feeds_metrics(auth_client):
    from src.observability import current_user_id_var
    from src.services.usage import record_event

    me = (await auth_client.get("/api/v1/auth/me")).json()
    token = current_user_id_var.set(me["id"])
    try:
        record_event(
            ok=True,
            used_mock=False,
            model="qwen-max",
            input_tokens=1000,
            output_tokens=500,
            latency_ms=1234,
        )
    finally:
        current_user_id_var.reset(token)

    overview = (await auth_client.get("/api/v1/admin/metrics/overview")).json()
    assert overview["llm_calls_total"] >= 1
    assert overview["tokens_today"] >= 1500
    assert overview["cost_today_usd"] > 0

    users = (await auth_client.get("/api/v1/admin/users")).json()["items"]
    my_row = next(u for u in users if u["id"] == me["id"])
    assert my_row["tokens_total"] >= 1500
    assert my_row["cost_month_usd"] > 0
