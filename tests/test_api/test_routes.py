"""Test API EduDraft: health, auth, project CRUD, generate, draft, export."""
from src.services import retrieval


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
    payload = {"title": "Bài test", "grade_level": 9, "unit_topic": "Axit - bazơ"}
    created = await auth_client.post("/api/v1/projects", json=payload)
    assert created.status_code == 201
    pid = created.json()["id"]

    got = await auth_client.get(f"/api/v1/projects/{pid}")
    assert got.status_code == 200
    assert got.json()["title"] == "Bài test"

    upd = await auth_client.put(f"/api/v1/projects/{pid}", json={"title": "Bài test sửa"})
    assert upd.status_code == 200
    assert upd.json()["title"] == "Bài test sửa"

    listed = await auth_client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert any(p["id"] == pid for p in listed.json())


async def test_generate_then_draft_and_export(auth_client, sample_project, monkeypatch):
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

    monkeypatch.setattr(retrieval, "retrieve_documents", fake_retrieve_documents)

    # Thêm source document
    doc = await auth_client.post(
        f"/api/v1/projects/{pid}/documents",
        json={"filename": "sgk.md", "content": "# Phản ứng\nDấu hiệu nhận biết phản ứng hóa học."},
    )
    assert doc.status_code == 201

    gen = await auth_client.post(f"/api/v1/projects/{pid}/generate")
    assert gen.status_code == 200
    body = gen.json()
    # 13 tiêu chí checklist
    assert len(body["checklist"]) == 13
    # Bài thực hành -> mock có safety_notes
    assert body["draft"]["safety_notes"]
    assert body["used_mock"] is True  # test ép mock fallback
    assert len(body["source_chunks"]) >= 1  # retrieval tìm được chunk

    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert draft.status_code == 200
    assert draft.json()["draft"]["procedure"]

    # Sửa draft + recompute checklist
    upd = await auth_client.put(
        f"/api/v1/projects/{pid}/draft",
        json={"draft": {"homework": "Làm bài 1, 2 SGK"}, "recompute_checklist": True},
    )
    assert upd.status_code == 200
    assert upd.json()["draft"]["homework"] == "Làm bài 1, 2 SGK"

    # Export DOCX
    exp = await auth_client.get(f"/api/v1/projects/{pid}/export.docx")
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert len(exp.content) > 1000
