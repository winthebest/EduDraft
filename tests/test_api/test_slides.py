"""Test tool Tạo slide: sinh slide plan (mock) + sinh input dán-được cho AI tạo slide ngoài."""
from src.services import slides


def _draft():
    return {
        "objectives": {"kien_thuc": ["Nêu tính chất của Fe"], "nang_luc": [], "pham_chat": []},
        "key_concepts": ["Sắt", "Hợp chất sắt"],
        "chemical_equations": ["Fe + 2HCl → FeCl₂ + H₂↑"],
        "procedure": [
            {"phase": "Khởi động", "noi_dung": "Tình huống sắt rỉ. Đặt câu hỏi.", "san_pham": "HS nêu vấn đề"},
            {"phase": "Hình thành kiến thức", "noi_dung": "Tính chất hóa học của sắt", "san_pham": "PTHH"},
        ],
        "safety_notes": ["Đeo kính bảo hộ khi làm thí nghiệm"],
        "quiz": [{"id": 1, "question": "Fe phản ứng với HCl tạo ra?"}],
        "homework": "Làm bài 1, 2 trang 50.",
    }


def test_mock_slide_plan_covers_lesson_sections():
    plan = slides.mock_slide_plan({"title": "Sắt", "grade_level": 12}, _draft())
    types = [s["type"] for s in plan["slides"]]
    assert types[0] == "title"
    assert "objectives" in types
    assert "content" in types
    assert "safety" in types  # có safety_notes -> có slide an toàn
    assert "quiz" in types
    assert "closing" in types  # homework -> dặn dò


def test_to_markdown_is_paste_ready_outline():
    ctx = {"title": "Sắt", "grade_level": 12, "textbook_series": "CanhDieu"}
    plan = slides.mock_slide_plan(ctx, _draft())
    md = slides.to_markdown(ctx, plan)
    assert md.startswith("# Sắt")              # H1 = tiêu đề bài
    assert "## Mục tiêu bài học" in md          # mỗi slide = 1 H2
    assert "- " in md                            # có bullet
    assert "Fe + 2HCl → FeCl₂ + H₂↑" in md       # phương trình giữ Unicode
    assert md.count("##") >= 3                    # nhiều slide


def test_to_prompt_has_settings():
    ctx = {"title": "Sắt", "grade_level": 12, "textbook_series": "CanhDieu"}
    plan = slides.mock_slide_plan(ctx, _draft())
    p = slides.to_prompt(ctx, plan)
    assert "Sắt" in p and "slide" in p.lower() and "tiếng Việt" in p


def test_slide_apps_have_input_kind():
    # Mỗi app gợi ý phải khai báo loại input bấm-là-chép (markdown | prompt) cho luồng 1-chạm.
    assert slides.SLIDE_APPS
    for app in slides.SLIDE_APPS:
        assert app.get("input") in ("markdown", "prompt")
        assert app["url"].startswith("http")


async def test_slide_plan_endpoint_then_input(auth_client, sample_project):
    pid = sample_project["id"]
    # Tạo draft trước (mock, không key) qua flow từng bước (sinh khung).
    gen = await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")
    assert gen.status_code == 200

    # Sinh slide plan.
    res = await auth_client.post(f"/api/v1/projects/{pid}/slide-plan")
    assert res.status_code == 200
    body = res.json()
    assert body["slide_plan"]["slides"]
    assert body["used_mock"] is True  # test không có API key
    assert body["markdown"].startswith("#")  # có input markdown dán được
    assert body["prompt"]  # có prompt
    assert any(a["name"] == "Gamma" for a in body["apps"])  # gợi ý app

    # Đọc lại input dán-được (không LLM).
    inp = await auth_client.get(f"/api/v1/projects/{pid}/slide-input")
    assert inp.status_code == 200
    assert inp.json()["markdown"].startswith("#")


async def test_slide_plan_reuses_cache_unless_force(auth_client, sample_project):
    pid = sample_project["id"]
    await auth_client.post(f"/api/v1/projects/{pid}/generate-skeleton")

    first = await auth_client.post(f"/api/v1/projects/{pid}/slide-plan")
    assert first.status_code == 200
    plan1 = first.json()["slide_plan"]

    # Mở lại (force mặc định False) -> tái dùng plan đã lưu, trả y nguyên.
    again = await auth_client.post(f"/api/v1/projects/{pid}/slide-plan")
    assert again.status_code == 200
    assert again.json()["slide_plan"] == plan1

    # force=true -> sinh lại (mock tất định nên nội dung vẫn hợp lệ).
    forced = await auth_client.post(f"/api/v1/projects/{pid}/slide-plan?force=true")
    assert forced.status_code == 200
    assert forced.json()["slide_plan"]["slides"]
