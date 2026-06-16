"""FR-18 — Test endpoint POST /api/v1/projects/{id}/classify."""


async def test_classify_requires_auth(client):
    res = await client.post("/api/v1/projects/1/classify")
    assert res.status_code == 401


async def test_classify_returns_suggestion(auth_client, sample_project):
    res = await auth_client.post(f"/api/v1/projects/{sample_project['id']}/classify")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["lesson_type"] in ("ly_thuyet", "thuc_hanh")
    assert 0.0 <= body["confidence"] <= 1.0
    assert isinstance(body["reason"], str) and body["reason"]
    # Test env không có API key -> mock fallback
    assert body["used_mock"] is True


async def test_classify_unknown_project_404(auth_client):
    res = await auth_client.post("/api/v1/projects/999999/classify")
    assert res.status_code == 404
