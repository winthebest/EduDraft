"""FR-10 — Test sinh lại từng cột của draft (/projects/{id}/regenerate-field)."""


async def _make_project(auth_client) -> int:
    payload = {
        "title": "Mô hình nguyên tử",
        "grade_level": 10,
        "unit_topic": "Nguyên tử",
        "lesson_type": "ly_thuyet",
        "student_level": "mixed",
        "objectives": ["Nêu mô hình nguyên tử"],
        "key_concepts": ["electron", "hạt nhân"],
    }
    res = await auth_client.post("/api/v1/projects", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_regenerate_field_returns_value(auth_client):
    pid = await _make_project(auth_client)
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/regenerate-field",
        json={"field": "lesson_overview", "draft": {"key_concepts": ["electron"]}},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["field"] == "lesson_overview"
    assert body["value"] is not None
    # Test không có API key thật -> mock fallback.
    assert body["used_mock"] is True
    assert "citation" in body


async def test_regenerate_field_rejects_unknown_field(auth_client):
    pid = await _make_project(auth_client)
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/regenerate-field",
        json={"field": "khong_ton_tai", "draft": {}},
    )
    assert res.status_code == 400, res.text


async def test_regenerate_field_requires_auth(client):
    res = await client.post(
        "/api/v1/projects/1/regenerate-field",
        json={"field": "lesson_overview", "draft": {}},
    )
    assert res.status_code == 401
