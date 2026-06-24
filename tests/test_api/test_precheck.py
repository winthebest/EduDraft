"""Bước 9 (flow) — kiểm tra trước khi xuất (thời lượng + cảnh báo mạng)."""
from src.services.precheck import run_precheck


def test_run_precheck_flags_overtime_and_internet():
    content = {
        "procedure": [
            {"duration_minutes": 20},
            {"duration_minutes": 18},
        ],
        "generated_materials": [{"type": "video", "title": "Video minh họa"}],
    }
    res = run_precheck(content, {"duration_minutes": 35})
    assert res["total_minutes"] == 38
    assert res["target_minutes"] == 35
    msgs = " ".join(w["message"] for w in res["warnings"])
    assert "vượt" in msgs  # 38 > 35
    assert "Internet" in msgs  # có video


def test_run_precheck_no_warnings_when_ok():
    content = {"procedure": [{"duration_minutes": 35}], "generated_materials": []}
    res = run_precheck(content, {"duration_minutes": 35})
    assert res["warnings"] == []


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


async def test_precheck_endpoint_sets_stage_checked(auth_client):
    pid = await _synced_project(auth_client)
    res = await auth_client.post(f"/api/v1/projects/{pid}/precheck")
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "checked"
    assert body["target_minutes"] > 0
    # kết quả được lưu vào draft
    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert "precheck" in draft.json()["draft"]
