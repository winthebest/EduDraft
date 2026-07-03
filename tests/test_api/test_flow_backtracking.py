"""Các ca quay lại/sửa trong flow từng bước."""


async def _project_with_synced_material(auth_client):
    created = await auth_client.post(
        "/api/v1/projects",
        json={"title": "Phản ứng oxi hóa khử", "grade_level": 10},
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
    first = gen.json()["materials"][0]
    await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{first['id']}/approve",
        json={"approved": True},
    )
    await auth_client.post(f"/api/v1/projects/{pid}/sync")
    return pid, first


async def test_edit_after_reviewed_resets_status_to_draft(auth_client):
    pid, _ = await _project_with_synced_material(auth_client)
    reviewed = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {}, "status": "reviewed", "stage": "checked"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "reviewed"
    assert reviewed.json()["stage"] == "checked"

    edited = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={
            "draft": {"homework": "Bài tập bổ sung sau khi duyệt"},
            "recompute_checklist": False,
        },
    )
    assert edited.status_code == 200
    assert edited.json()["status"] == "draft"
    assert edited.json()["stage"] == "checked"

    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["status"] == "draft"


async def test_reviewed_draft_unlocks_export_status(auth_client):
    pid, _ = await _project_with_synced_material(auth_client)
    reviewed = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {}, "status": "reviewed", "stage": "checked"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "reviewed"

    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert draft.status_code == 200
    assert draft.json()["status"] == "reviewed"
    assert draft.json()["stage"] == "checked"

    exported = await auth_client.get(f"/api/v1/projects/{pid}/export.docx")
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


async def test_material_change_after_export_resets_status_to_draft(auth_client):
    pid, first = await _project_with_synced_material(auth_client)
    exported = await auth_client.get(f"/api/v1/projects/{pid}/export-bundle.zip")
    assert exported.status_code == 200
    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["status"] == "exported"
    assert got.json()["stage"] == "exported"

    changed = await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{first['id']}/approve",
        json={"approved": False},
    )
    assert changed.status_code == 200

    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["status"] == "draft"
    assert got.json()["stage"] == "exported"


async def test_configured_can_refresh_proposals_after_skeleton_edit(auth_client):
    created = await auth_client.post(
        "/api/v1/projects",
        json={"title": "Cân bằng phương trình", "grade_level": 10},
    )
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    prop = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    proposals = prop.json()["proposals"]
    selections = {
        phase_id: {items[0]["id"]: {"selected": True}}
        for phase_id, items in proposals.items()
    }
    configured = await auth_client.put(
        f"/api/v1/projects/{pid}/selections",
        json={"selections": selections, "stage": "configured"},
    )
    assert configured.json()["stage"] == "configured"

    edited = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={
            "draft": {"lesson_overview": "Khung đã chỉnh trước khi sinh học liệu"},
            "recompute_checklist": False,
        },
    )
    assert edited.json()["stage"] == "configured"

    refreshed = await auth_client.post(f"/api/v1/projects/{pid}/propose-materials")
    assert refreshed.status_code == 200
    assert refreshed.json()["stage"] == "proposed"
    assert refreshed.json()["proposals"]
