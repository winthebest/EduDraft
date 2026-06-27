"""Bước 6 (flow) — sinh nội dung các học liệu giáo viên đã chọn."""


async def _project_with_selections(auth_client):
    created = await auth_client.post(
        "/api/v1/projects", json={"title": "Acid sulfuric", "grade_level": 9}
    )
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    prop = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    proposals = prop.json()["proposals"]
    # Chọn đề xuất đầu của mỗi hoạt động, kèm 1 config mẫu
    selections = {
        phase_id: {items[0]["id"]: {"selected": True, "config": {"so_cau": 5}}}
        for phase_id, items in proposals.items()
    }
    await auth_client.put(
        f"/api/v1/projects/{pid}/selections",
        json={"selections": selections, "stage": "configured"},
    )
    return pid, selections


async def test_generate_materials_only_selected(auth_client):
    pid, selections = await _project_with_selections(auth_client)
    expected = sum(len(v) for v in selections.values())

    res = await auth_client.post(f"/api/v1/projects/{pid}/generate-materials")
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "generated"
    assert body["used_mock"] is True
    materials = body["materials"]
    assert len(materials) == expected
    for m in materials:
        assert m["id"] and m["type"] and m["phase_id"]
        assert m["approved"] is False
        # Mỗi học liệu có cả bản học sinh và bản giáo viên
        assert m["student_view"]
        assert m["teacher_view"]

    # Lưu vào draft
    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert len(draft.json()["draft"]["generated_materials"]) == expected


async def test_generate_materials_requires_selection(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Bài chưa chọn học liệu"})
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    # Không chọn gì -> 400
    res = await auth_client.post(f"/api/v1/projects/{pid}/generate-materials")
    assert res.status_code == 400
