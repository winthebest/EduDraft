"""Bước 7-8 (flow) — duyệt/sinh lại học liệu + đồng bộ vào giáo án."""


async def _project_with_materials(auth_client):
    created = await auth_client.post(
        "/api/v1/projects", json={"title": "Acid sulfuric", "grade_level": 9}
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
    return pid, gen.json()["materials"]


async def test_approve_and_sync(auth_client):
    pid, materials = await _project_with_materials(auth_client)
    first = materials[0]

    # Đồng bộ khi chưa duyệt -> 400
    early = await auth_client.post(f"/api/v1/projects/{pid}/sync")
    assert early.status_code == 400

    # Duyệt 1 học liệu
    appr = await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{first['id']}/approve",
        json={"approved": True},
    )
    assert appr.status_code == 200
    assert appr.json()["material"]["approved"] is True

    # Đồng bộ -> stage synced + phụ lục có học liệu đã duyệt
    res = await auth_client.post(f"/api/v1/projects/{pid}/sync")
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "synced"
    assert body["appendix"]
    assert any(first["title"] in a for a in body["appendix"])
    # Mục II liệt kê tiêu đề học liệu kèm số phụ lục, vd "Phiếu... (Phụ lục 1)"
    assert any(first["title"] in m for m in body["draft"]["materials"])


async def test_regenerate_material_resets_approved(auth_client):
    pid, materials = await _project_with_materials(auth_client)
    first = materials[0]
    # Duyệt rồi sinh lại -> approved về False
    await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{first['id']}/approve", json={"approved": True}
    )
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/materials/{first['id']}/regenerate",
        json={"instruction": "Làm dễ hơn cho học sinh lớp 9"},
    )
    assert res.status_code == 200
    assert res.json()["material"]["approved"] is False


async def test_approve_unknown_material_404(auth_client):
    pid, _ = await _project_with_materials(auth_client)
    res = await auth_client.put(
        f"/api/v1/projects/{pid}/materials/khong-ton-tai/approve", json={"approved": True}
    )
    assert res.status_code == 404
