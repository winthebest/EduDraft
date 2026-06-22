"""Test sinh phiếu học tập cho 1 hoạt động (/projects/{id}/generate-phieu)."""


async def _make_project(auth_client) -> int:
    payload = {
        "title": "Mô hình nguyên tử",
        "grade_level": 10,
        "unit_topic": "Nguyên tử",
        "lesson_type": "ly_thuyet",
        "objectives": ["Nêu mô hình nguyên tử"],
        "key_concepts": ["electron", "hạt nhân"],
    }
    res = await auth_client.post("/api/v1/projects", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_generate_phieu_returns_items(auth_client):
    pid = await _make_project(auth_client)
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/generate-phieu",
        json={"phase": "Hình thành kiến thức", "muc_tieu": "HS nêu khái niệm", "noi_dung": "..."},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert isinstance(body["items"], list) and body["items"]
    assert body["used_mock"] is True  # test không có API key thật -> mock fallback


async def test_generate_phieu_requires_auth(client):
    res = await client.post("/api/v1/projects/1/generate-phieu", json={"phase": "x"})
    assert res.status_code == 401
