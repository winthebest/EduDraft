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


async def test_generate_one_material_streams_incrementally(auth_client):
    """Streaming: mỗi call /generate-material thêm 1 học liệu; gọi lại cùng id -> thay, không nhân đôi."""
    pid, selections = await _project_with_selections(auth_client)
    phase_id, sel = next(iter(selections.items()))
    proposal_id = next(iter(sel.keys()))

    res = await auth_client.post(
        f"/api/v1/projects/{pid}/generate-material",
        json={"phase_id": phase_id, "proposal_id": proposal_id},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "generated"
    assert len(body["materials"]) == 1  # chỉ 1 sau call đầu -> hiện dần
    m = body["materials"][0]
    assert m["id"] == proposal_id and m["phase_id"] == phase_id
    assert m["student_view"] and m["teacher_view"]

    # Gọi lại cùng id -> thay thế tại chỗ, không nhân đôi
    again = await auth_client.post(
        f"/api/v1/projects/{pid}/generate-material",
        json={"phase_id": phase_id, "proposal_id": proposal_id},
    )
    assert len(again.json()["materials"]) == 1

    others = [
        (p, prop)
        for p, d in selections.items()
        for prop in d
        if not (p == phase_id and prop == proposal_id)
    ]
    if others:
        p2, prop2 = others[0]
        third = await auth_client.post(
            f"/api/v1/projects/{pid}/generate-material",
            json={"phase_id": p2, "proposal_id": prop2},
        )
        assert len(third.json()["materials"]) == 2  # danh sách tăng dần


async def test_generate_one_material_unknown_404(auth_client):
    pid, _ = await _project_with_selections(auth_client)
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/generate-material",
        json={"phase_id": "khong-ton-tai", "proposal_id": "x"},
    )
    assert res.status_code == 404


async def test_generate_materials_requires_selection(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Bài chưa chọn học liệu"})
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    # Không chọn gì -> 400
    res = await auth_client.post(f"/api/v1/projects/{pid}/generate-materials")
    assert res.status_code == 400
