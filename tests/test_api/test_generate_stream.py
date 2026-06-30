"""Test endpoint /generate/stream (SSE one-shot): phát stage rồi done, lưu draft thật."""
import json

from src.api.lesson import generate as generate_route


def _parse_sse(text: str) -> list[dict]:
    """Tách các sự kiện SSE 'event: x\\ndata: {...}' thành list {event, data}."""
    events = []
    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        event, data = None, None
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data = json.loads(line[len("data:"):].strip())
        events.append({"event": event, "data": data})
    return events


async def test_generate_stream_emits_stages_then_done(auth_client, sample_project):
    pid = sample_project["id"]
    async with auth_client.stream("POST", f"/api/v1/projects/{pid}/generate/stream") as res:
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/event-stream")
        body = ""
        async for chunk in res.aiter_text():
            body += chunk
    events = _parse_sse(body)
    kinds = [e["event"] for e in events]

    # Có ít nhất 1 stage và kết bằng done.
    assert "stage" in kinds
    assert kinds[-1] == "done"
    # core/extras/checklist phải xuất hiện (mock fallback vẫn chạy đủ graph).
    stages = {e["data"]["stage"] for e in events if e["event"] == "stage"}
    assert {"core", "extras", "checklist"} <= stages

    done = events[-1]["data"]
    assert done["ok"] is True
    assert done["draft"]  # có nội dung
    assert len(done["checklist"]) == 13

    # Draft đã được LƯU: gọi lại GET /draft thấy nội dung.
    got = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert got.status_code == 200
    assert got.json()["draft"]


async def test_generate_stream_partial_save_on_midway_error(auth_client, sample_project, monkeypatch):
    """Lỗi giữa chừng SAU khi đã có core -> vẫn lưu phần đã sinh (ok=false), không mất mẻ."""
    pid = sample_project["id"]

    # Cho graph chạy tới khi có draft rồi raise: patch stream_generator phát core+result(ok=False).
    def fake_stream(context, documents=None):
        yield {"type": "stage", "stage": "core"}
        yield {
            "type": "result", "ok": False,
            "draft": {"lesson_overview": "phần đã sinh"},
            "checklist": [], "source_chunks": [], "used_mock": True,
            "warnings": ["Sinh chưa trọn vẹn (lỗi giữa chừng) — đã giữ phần đã hoàn thành."],
        }

    monkeypatch.setattr(generate_route, "stream_generator", fake_stream)

    async with auth_client.stream("POST", f"/api/v1/projects/{pid}/generate/stream") as res:
        body = "".join([chunk async for chunk in res.aiter_text()])
    events = _parse_sse(body)
    done = events[-1]
    assert done["event"] == "done"
    assert done["data"]["ok"] is False
    assert done["data"]["draft"]["lesson_overview"] == "phần đã sinh"

    # Phần đã sinh được lưu lại.
    got = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert got.json()["draft"]["lesson_overview"] == "phần đã sinh"
