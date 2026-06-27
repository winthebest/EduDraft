"""Bước 10 (flow) — xuất trọn bộ ZIP (giáo án + phiếu HS + đáp án GV)."""
import io
import zipfile


async def _synced_project(auth_client):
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
    first = gen.json()["materials"][0]
    await auth_client.put(
        f"/api/v1/projects/{pid}/materials/{first['id']}/approve", json={"approved": True}
    )
    await auth_client.post(f"/api/v1/projects/{pid}/sync")
    return pid


async def test_export_bundle_zip_has_three_docx(auth_client):
    pid = await _synced_project(auth_client)
    res = await auth_client.get(f"/api/v1/projects/{pid}/export-bundle.zip")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/zip"

    zf = zipfile.ZipFile(io.BytesIO(res.content))
    names = zf.namelist()
    assert f"giao_an_{pid}.docx" in names
    assert "phieu_hoc_sinh.docx" in names
    assert "dap_an_giao_vien.docx" in names
    # mỗi docx có nội dung
    for n in names:
        assert len(zf.read(n)) > 1000

    # stage chuyển sang exported
    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["stage"] == "exported"


async def test_export_bundle_requires_draft(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Chưa có draft"})
    pid = created.json()["id"]
    res = await auth_client.get(f"/api/v1/projects/{pid}/export-bundle.zip")
    assert res.status_code == 404
