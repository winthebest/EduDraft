"""Bước 2 (flow) — endpoint generate-skeleton + chuyển stage 'Duyệt khung'."""


async def test_generate_skeleton_sets_stage_and_returns_khung(auth_client):
    created = await auth_client.post(
        "/api/v1/projects",
        json={"title": "Acid sulfuric", "grade_level": 9, "unit_topic": "Acid sulfuric"},
    )
    pid = created.json()["id"]
    # Trước khi tạo khung: stage mặc định 'info'
    assert created.json()["stage"] == "info"

    res = await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    assert res.status_code == 200
    body = res.json()
    assert body["stage"] == "skeleton"
    assert body["used_mock"] is True  # test không có key -> mock fallback

    proc = body["draft"]["procedure"]
    assert proc, "khung phải có tiến trình"
    # Mỗi hoạt động có phase_id ổn định, CHƯA có tổ chức thực hiện / phiếu (để bước sau)
    assert all(s["phase_id"] for s in proc)
    assert all(not s.get("to_chuc_thuc_hien") for s in proc)
    assert all(not s.get("phieu_hoc_tap") for s in proc)
    # Khung có mục tiêu 3 phần + thiết bị dự kiến
    assert body["draft"]["objectives"]["kien_thuc"]
    assert body["draft"]["materials"]

    # stage cũng phản ánh trên project
    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["stage"] == "skeleton"


async def test_duyet_khung_advances_stage_to_proposed(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Bài duyệt khung"})
    pid = created.json()["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")

    # "Duyệt khung": lưu chỉnh sửa + tiến stage skeleton -> proposed
    res = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {"lesson_overview": "Đã sửa"}, "stage": "proposed"},
    )
    assert res.status_code == 200
    assert res.json()["stage"] == "proposed"


async def test_stage_skip_rejected(auth_client):
    """Nhảy tiến hơn 1 bước (info -> proposed) bị chặn 409."""
    created = await auth_client.post("/api/v1/projects", json={"title": "Bài nhảy stage"})
    pid = created.json()["id"]
    # Có draft để PUT /draft không 404, nhưng vẫn ở stage info
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    # về lại info không qua API được; thử nhảy skeleton -> generated (cách 2 bước)
    res = await auth_client.put(
        f"/api/v1/projects/{pid}/draft", json={"draft": {}, "stage": "generated"}
    )
    assert res.status_code == 409
