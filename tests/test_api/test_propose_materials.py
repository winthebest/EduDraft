"""Bước 3+4 (flow) — đề xuất loại học liệu + lưu lựa chọn của giáo viên."""


async def _new_project_with_khung(auth_client):
    created = await auth_client.post(
        "/api/v1/projects", json={"title": "Acid sulfuric", "grade_level": 9}
    )
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    return pid


async def test_propose_materials_returns_proposals_per_activity(auth_client):
    pid = await _new_project_with_khung(auth_client)

    res = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "proposed"
    assert body["used_mock"] is True
    proposals = body["proposals"]
    assert proposals, "phải có đề xuất theo hoạt động"
    # Mỗi đề xuất có id ổn định + type hợp lệ
    for items in proposals.values():
        assert items
        for it in items:
            assert it["id"]
            assert it["type"]


async def test_propose_materials_requires_skeleton(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Chưa có khung"})
    pid = created.json()["id"]
    res = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    assert res.status_code == 400


async def test_selections_saved_and_advances_stage(auth_client):
    pid = await _new_project_with_khung(auth_client)
    prop = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    proposals = prop.json()["proposals"]

    # GV chọn đề xuất đầu tiên của mỗi hoạt động
    selections = {}
    for phase_id, items in proposals.items():
        selections[phase_id] = {items[0]["id"]: {"selected": True}}

    res = await auth_client.put(
        f"/api/v1/projects/{pid}/selections",
        json={"selections": selections, "stage": "configured"},
    )
    assert res.status_code == 200
    assert res.json()["stage"] == "configured"
    assert res.json()["selections"] == selections

    # Lựa chọn được lưu vào draft
    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert draft.json()["draft"]["selections"] == selections
