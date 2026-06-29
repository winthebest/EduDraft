"""Test endpoint /generate (one-shot): guard lỗi bất ngờ -> 503 thân thiện thay vì 500 thô."""
from src.api.lesson import generate as generate_route


async def test_generate_returns_503_on_unexpected_error(auth_client, sample_project, monkeypatch):
    pid = sample_project["id"]

    def boom(*a, **k):
        raise RuntimeError("unexpected boom (không phải lỗi LLM)")

    monkeypatch.setattr(generate_route, "run_generator", boom)

    res = await auth_client.post(f"/api/v1/projects/{pid}/generate")
    assert res.status_code == 503
    assert "thử lại" in res.json()["detail"].lower()
