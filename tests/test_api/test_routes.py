"""Test API EduDraft: health, auth, project CRUD, flow draft, export."""
from src.api.lesson import common as lesson_common


async def test_health(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


async def test_status(client):
    res = await client.get("/api/v1/status")
    assert res.status_code == 200
    assert res.json()["status"] == "ready"


async def test_projects_require_auth(client):
    res = await client.get("/api/v1/projects")
    assert res.status_code == 401


async def test_login_wrong_password(client):
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@edudraft.ai", "password": "sai"},
    )
    assert res.status_code == 401


async def test_project_crud(auth_client):
    payload = {"title": "Bài kiểm tra CRUD", "grade_level": 9, "unit_topic": "Axit - bazơ"}
    created = await auth_client.post("/api/v1/projects", json=payload)
    assert created.status_code == 201
    pid = created.json()["id"]

    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.status_code == 200
    assert got.json()["title"] == "Bài kiểm tra CRUD"

    upd = await auth_client.put(f"/api/v1/projects/{pid}", json={"title": "Bài kiểm tra CRUD (sửa)"})
    assert upd.status_code == 200
    assert upd.json()["title"] == "Bài kiểm tra CRUD (sửa)"

    listed = await auth_client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert any(p["id"] == pid for p in listed.json())


async def test_list_templates(auth_client):
    res = await auth_client.get("/api/v1/templates")
    assert res.status_code == 200
    body = res.json()
    assert any(t["id"] == "cv5512" for t in body)
    cv = next(t for t in body if t["id"] == "cv5512")
    assert cv["sections"]


async def test_templates_require_auth(client):
    res = await client.get("/api/v1/templates")
    assert res.status_code == 401


async def test_project_stores_template_id(auth_client):
    # Mặc định cv5512 khi không gửi
    created = await auth_client.post("/api/v1/projects", json={"title": "Bài mặc định"})
    assert created.status_code == 201
    assert created.json()["template_id"] == "cv5512"

    # Gửi template_id tường minh -> lưu đúng
    created2 = await auth_client.post(
        "/api/v1/projects",
        json={"title": "Bài template trường", "template_id": "cv5512"},
    )
    pid = created2.json()["id"]
    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.json()["template_id"] == "cv5512"


async def test_project_fr01_fields(auth_client):
    payload = {
        "title": "Axit và bazơ phổ biến",
        "textbook_series": "CTST",
        "lesson_name": "Bài 12 — Axit",
        "num_periods": 2,
    }
    created = await auth_client.post("/api/v1/projects", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["textbook_series"] == "CTST"
    assert body["lesson_name"] == "Bài 12 — Axit"
    assert body["num_periods"] == 2

    # mặc định khi không gửi
    d = await auth_client.post("/api/v1/projects", json={"title": "Bài học mặc định KNTT"})
    assert d.json()["textbook_series"] == "KNTT"
    assert d.json()["num_periods"] == 1


async def test_delete_project(auth_client):
    created = await auth_client.post("/api/v1/projects", json={"title": "Giáo án sẽ bị xóa"})
    pid = created.json()["id"]

    res = await auth_client.delete(f"/api/v1/projects/{pid}")
    assert res.status_code == 204

    # đã xóa -> 404
    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.status_code == 404
    # xóa lần nữa -> 404
    again = await auth_client.delete(f"/api/v1/projects/{pid}")
    assert again.status_code == 404


async def test_flow_then_draft_and_export(auth_client, sample_project, monkeypatch):
    pid = sample_project["id"]

    def fake_retrieve_documents(documents, context, *, top_k):
        assert top_k == 4
        assert documents
        return [
            {
                "doc_id": documents[0]["id"],
                "filename": documents[0]["filename"],
                "heading": "Phản ứng",
                "text": "Dấu hiệu nhận biết phản ứng hóa học.",
                "score": 0.9,
            }
        ]

    # retrieve giờ đi qua helper degrade dùng chung (common.retrieve_or_degrade).
    monkeypatch.setattr(lesson_common, "retrieve_documents", fake_retrieve_documents)

    # Thêm source document
    doc = await auth_client.post(
        f"/api/v1/projects/{pid}/documents",
        json={"filename": "sgk.md", "content": "# Phản ứng\nDấu hiệu nhận biết phản ứng hóa học."},
    )
    assert doc.status_code == 201

    skel = await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    assert skel.status_code == 200
    body = skel.json()
    assert body["draft"]["procedure"]
    assert body["used_mock"] is True  # test ép mock fallback

    checklist = await auth_client.post(f"/api/v1/projects/{pid}/checklist")
    assert checklist.status_code == 200
    assert len(checklist.json()) == 13

    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert draft.status_code == 200
    assert draft.json()["draft"]["procedure"]
    assert len(draft.json()["source_chunks"]) >= 1  # retrieval tìm được chunk

    # Sửa draft + recompute checklist
    upd = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {"homework": "Làm bài 1, 2 SGK"}, "recompute_checklist": True},
    )
    assert upd.status_code == 200
    assert upd.json()["draft"]["homework"] == "Làm bài 1, 2 SGK"
    assert len(upd.json()["checklist"]) == 13  # 13 tiêu chí checklist

    # Export DOCX
    exp = await auth_client.get(f"/api/v1/projects/{pid}/export.docx")
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert len(exp.content) > 1000
