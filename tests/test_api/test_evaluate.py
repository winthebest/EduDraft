"""Bước Kiểm tra — chấm chất lượng giáo án (rule checks chặn + LLM judge tư vấn)."""
from src.services import evaluator


def _full_draft():
    return {
        "objectives": {"kien_thuc": ["a"], "nang_luc": ["b"], "pham_chat": ["c"]},
        "materials": ["Ống nghiệm"],
        "procedure": [
            {
                "phase": "Khởi động",
                "muc_tieu": "m",
                "noi_dung": "n",
                "san_pham": "s",
                "to_chuc_thuc_hien": "Bước 1: ...",
                "duration_minutes": 45,
            }
        ],
        "quiz": [{"id": 1, "question": "q", "options": ["A", "B"]}],
        "answer_key": [{"id": 1, "answer": "A"}],
    }


def test_rule_ready_pass_on_complete_draft():
    ok, fails = evaluator.rule_ready(_full_draft(), {"duration_minutes": 45})
    assert ok is True
    assert fails == []


def test_rule_ready_blocks_missing_sections():
    ok, fails = evaluator.rule_ready({"objectives": [], "procedure": []}, {"duration_minutes": 45})
    assert ok is False
    ids = {f["id"] for f in fails}
    assert "objectives" in ids and "procedure" in ids and "time_budget" in ids


def test_quiz_answer_mismatch_is_fail():
    draft = _full_draft()
    draft["answer_key"] = []  # còn quiz nhưng mất đáp án
    checks = evaluator.rule_checks(draft, {"duration_minutes": 45})
    assessment = next(c for c in checks if c["id"] == "assessment")
    assert assessment["status"] == "fail"


def test_placeholder_token_blocks():
    draft = _full_draft()
    draft["lesson_overview"] = "TODO viết sau"
    ok, fails = evaluator.rule_ready(draft, {"duration_minutes": 45})
    assert ok is False
    assert any(f["id"] == "placeholder" for f in fails)


def test_equation_balance_detection():
    assert evaluator._equation_unbalanced("2H₂ + O₂ → 2H₂O") is False
    assert evaluator._equation_unbalanced("H₂ + O₂ → H₂O") is True
    # nhãn trạng thái (k)/(l) -> không đủ chắc -> bỏ qua, không cảnh báo nhầm
    assert evaluator._equation_unbalanced("2H₂(k) + O₂(k) → 2H₂O(l)") is None


def test_evaluate_without_judge_returns_empty_soft():
    res = evaluator.evaluate(_full_draft(), {"duration_minutes": 45}, run_judge=False)
    assert res["ready"] is True
    assert res["soft"]["overall"] is None
    assert res["soft"]["axes"] == []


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


async def test_evaluate_endpoint_returns_and_persists(auth_client):
    pid = await _synced_project(auth_client)
    res = await auth_client.post(f"/api/v1/projects/{pid}/evaluate")
    assert res.status_code == 200
    body = res.json()
    assert isinstance(body["ready"], bool)
    assert isinstance(body["checks"], list) and body["checks"]
    assert "soft" in body
    assert "flags" in body and "feedback" in body
    # kết quả được lưu vào draft để tải lại trang vẫn thấy
    draft = await auth_client.get(f"/api/v1/projects/{pid}/draft")
    assert "evaluation" in draft.json()["draft"]


async def test_flag_feedback_persists_and_survives_reeval(auth_client):
    pid = await _synced_project(auth_client)
    flags = (await auth_client.post(f"/api/v1/projects/{pid}/evaluate")).json()["flags"]
    if not flags:
        return  # draft mẫu không có flag nào -> bỏ qua
    fid = flags[0]["id"]

    # Đánh dấu "đã kiểm" -> lưu lại.
    fb = await auth_client.post(
        f"/api/v1/projects/{pid}/flag-feedback", json={"flag_id": fid, "status": "checked"}
    )
    assert fb.status_code == 200
    assert fb.json()["feedback"][fid] == "checked"

    # Chấm lại -> feedback của flag còn tồn tại được giữ.
    again = await auth_client.post(f"/api/v1/projects/{pid}/evaluate")
    assert again.json()["feedback"].get(fid) == "checked"

    # Hoàn tác -> xóa nhãn.
    reset = await auth_client.post(
        f"/api/v1/projects/{pid}/flag-feedback", json={"flag_id": fid, "status": "reset"}
    )
    assert fid not in reset.json()["feedback"]


async def test_flag_feedback_rejects_unknown_flag(auth_client):
    pid = await _synced_project(auth_client)
    await auth_client.post(f"/api/v1/projects/{pid}/evaluate")
    res = await auth_client.post(
        f"/api/v1/projects/{pid}/flag-feedback", json={"flag_id": "khong-co", "status": "checked"}
    )
    assert res.status_code == 404


async def test_admin_flag_stats_aggregates_feedback(auth_client):
    # auth_client (demo seed) là admin -> gọi được /admin/flag-stats.
    pid = await _synced_project(auth_client)
    flags = (await auth_client.post(f"/api/v1/projects/{pid}/evaluate")).json()["flags"]
    if flags:
        await auth_client.post(
            f"/api/v1/projects/{pid}/flag-feedback",
            json={"flag_id": flags[0]["id"], "status": "dismissed"},
        )

    res = await auth_client.get("/api/v1/admin/flag-stats")
    assert res.status_code == 200
    body = res.json()
    assert body["total_flags"] >= len(flags)
    assert isinstance(body["by_kind"], list) and isinstance(body["by_source"], list)
    if flags:
        assert body["total_reviewed"] >= 1
        row = next(r for r in body["by_kind"] if r["key"] == flags[0]["kind"])
        assert row["dismissed"] >= 1 and row["dismissed_rate"] is not None
