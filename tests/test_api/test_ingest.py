"""Test endpoint nạp kho RAG: POST /projects/{id}/documents/ingest + Document.status."""
from src.api.lesson import documents as lesson_documents


async def _add_doc(auth_client, pid, content="# Phản ứng\nDấu hiệu nhận biết phản ứng."):
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/documents",
        json={"filename": "sgk.md", "content": content},
    )
    assert res.status_code == 201, res.text
    # tài liệu mới -> status uploaded (chưa nạp kho)
    assert res.json()["status"] == "uploaded"
    return res.json()


async def test_ingest_marks_documents_embedded(auth_client, sample_project, monkeypatch):
    pid = sample_project["id"]
    await _add_doc(auth_client, pid)

    # monkeypatch ingest_project (tránh gọi Voyage thật); trả số chunk giả lập
    captured = {}

    def fake_ingest(documents, *, project_id):
        captured["project_id"] = project_id
        captured["n_docs"] = len(documents)
        return {"chunk_count": 5}

    monkeypatch.setattr(lesson_documents, "ingest_project", fake_ingest)

    res = await auth_client.post(f"/api/v1/projects/{pid}/documents/ingest")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body == {
        "project_id": pid,
        "document_count": 1,
        "chunk_count": 5,
        "status": "embedded",
    }
    assert captured == {"project_id": pid, "n_docs": 1}

    # GET documents -> status đã thành embedded
    listed = await auth_client.get(f"/api/v1/projects/{pid}/documents")
    assert listed.status_code == 200
    assert [d["status"] for d in listed.json()] == ["embedded"]


async def test_ingest_without_documents_returns_400(auth_client, sample_project):
    pid = sample_project["id"]
    res = await auth_client.post(f"/api/v1/projects/{pid}/documents/ingest")
    assert res.status_code == 400
    assert "chưa có tài liệu" in res.json()["detail"].lower()


async def test_ingest_failure_marks_failed_and_502(auth_client, sample_project, monkeypatch):
    pid = sample_project["id"]
    await _add_doc(auth_client, pid)

    def boom(documents, *, project_id):
        raise RuntimeError("Voyage 429")

    monkeypatch.setattr(lesson_documents, "ingest_project", boom)

    res = await auth_client.post(f"/api/v1/projects/{pid}/documents/ingest")
    assert res.status_code == 502
    assert "thất bại" in res.json()["detail"].lower()

    # tài liệu được đánh dấu failed (không kẹt ở uploaded)
    listed = await auth_client.get(f"/api/v1/projects/{pid}/documents")
    assert [d["status"] for d in listed.json()] == ["failed"]


async def test_ingest_idempotent_status_stays_embedded(auth_client, sample_project, monkeypatch):
    pid = sample_project["id"]
    await _add_doc(auth_client, pid)
    monkeypatch.setattr(lesson_documents, "ingest_project", lambda d, *, project_id: {"chunk_count": 3})

    first = await auth_client.post(f"/api/v1/projects/{pid}/documents/ingest")
    second = await auth_client.post(f"/api/v1/projects/{pid}/documents/ingest")
    assert first.status_code == 200 and second.status_code == 200
    # gọi lại vẫn embedded, không lỗi (idempotent ở tầng ensure_ingested)
    assert second.json()["status"] == "embedded"
