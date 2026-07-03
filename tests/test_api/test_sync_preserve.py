"""Đồng bộ lại thông minh: giữ d) đã sửa tay khi học liệu của hoạt động KHÔNG đổi;
keep_approved cho đường sửa học liệu tại phụ lục màn Đồng bộ."""


async def _synced_project(auth_client, approve_count=2):
    """Project đi hết flow tới synced, duyệt ``approve_count`` học liệu (mỗi cái 1 phase)."""
    created = await auth_client.post(
        "/api/v1/projects", json={"title": "Tốc độ phản ứng hóa học", "grade_level": 10}
    )
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    prop = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    proposals = prop.json()["proposals"]
    selections = {
        phase_id: {items[0]["id"]: {"selected": True}}
        for phase_id, items in proposals.items()
    }
    await auth_client.put(
        f"/api/v1/projects/{pid}/selections",
        json={"selections": selections, "stage": "configured"},
    )
    gen = await auth_client.post(f"/api/v1/projects/{pid}/generate-materials")
    materials = gen.json()["materials"]
    assert len(materials) >= 2, "cần ≥2 học liệu ở 2 phase để test preserve"
    for m in materials[:approve_count]:
        await auth_client.put(
            f"/api/v1/projects/{pid}/materials/{m['id']}/approve",
            json={"approved": True},
        )
    res = await auth_client.post(f"/api/v1/projects/{pid}/sync")
    assert res.status_code == 200
    return pid, materials[:approve_count], res.json()["draft"]


async def test_resync_preserves_manual_to_chuc(auth_client):
    pid, approved, draft = await _synced_project(auth_client)
    assert draft.get("_sync_phase_sigs"), "sync phải stamp chữ ký theo hoạt động"

    mat_a, mat_b = approved[0], approved[1]
    phase_a = mat_a["phase_id"]

    # GV sửa TAY d) của hoạt động A (trên bản in).
    manual = "<p>Bước 1: GV kể chuyện mở đầu <b>do tôi tự viết</b>.</p>"
    procedure = draft["procedure"]
    for step in procedure:
        if step["phase_id"] == phase_a:
            step["to_chuc_thuc_hien"] = manual
    up = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {"procedure": procedure}, "recompute_checklist": False},
    )
    assert up.status_code == 200

    # Học liệu của hoạt động B đổi (sửa tay giữ approved) -> chỉ B "lệch".
    edit = await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{mat_b['id']}",
        json={
            "student_view": {"content": "nội dung mới"},
            "teacher_view": {"content": "đáp án mới"},
            "keep_approved": True,
        },
    )
    assert edit.status_code == 200
    body = edit.json()["material"]
    assert body["approved"] is True, "keep_approved phải giữ approved"
    assert int(body["rev"]) == int(mat_b.get("rev", 0) or 0) + 1

    # Đồng bộ lại: d) của A (không đổi học liệu) GIỮ NGUYÊN bản sửa tay.
    res = await auth_client.post(f"/api/v1/projects/{pid}/sync")
    assert res.status_code == 200
    new_proc = {s["phase_id"]: s for s in res.json()["draft"]["procedure"]}
    assert new_proc[phase_a]["to_chuc_thuc_hien"] == manual


async def test_update_material_default_still_unapproves(auth_client):
    """Không truyền keep_approved -> hành vi cũ: sửa là bỏ duyệt (ở bước Học liệu)."""
    pid, approved, _draft = await _synced_project(auth_client, approve_count=1)
    mat = approved[0]
    edit = await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{mat['id']}",
        json={"student_view": {"content": "x"}, "teacher_view": {"content": "y"}},
    )
    assert edit.status_code == 200
    assert edit.json()["material"]["approved"] is False
