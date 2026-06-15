"""FR-03 — sinh giáo án bám khung template (CV 5512 đầy đủ)."""
from src.models.schemas import LessonTemplate
from src.services import generator
from src.services.checklist import objectives_list, run_checklist
from src.services.mock_data import mock_core
from src.services.templates import get_template

_CTX = {
    "title": "Axit và bazơ",
    "unit_topic": "Axit",
    "lesson_type": "thuc_hanh",
    "duration_minutes": 45,
    "objectives": ["Nêu được tính chất của axit"],
}


def test_mock_core_objectives_split_three_parts():
    core = mock_core(_CTX)
    objs = core["objectives"]
    assert set(objs) == {"kien_thuc", "nang_luc", "pham_chat"}
    # mục tiêu kiến thức lấy từ input giáo viên
    assert "Nêu được tính chất của axit" in objs["kien_thuc"]


def test_mock_core_procedure_has_abcd_fields():
    core = mock_core(_CTX)
    assert core["procedure"]
    for step in core["procedure"]:
        for key in ("muc_tieu", "noi_dung", "san_pham", "to_chuc_thuc_hien"):
            assert step.get(key), f"thiếu {key}"
        assert "teacher_activity" not in step
    # tổng thời lượng đúng bằng target
    assert sum(s["duration_minutes"] for s in core["procedure"]) == 45


def test_cv5512_has_four_activities():
    core = mock_core(_CTX, get_template("cv5512"))
    assert len(core["procedure"]) == 4


def test_changing_template_changes_structure():
    custom = LessonTemplate(
        id="truong_x",
        name="Khung trường X",
        sections=["hd1", "hd2"],
        section_schema={
            "tien_trinh": {
                "activities": [
                    {"key": "hd1", "label": "HĐ 1"},
                    {"key": "hd2", "label": "HĐ 2"},
                ]
            }
        },
    )
    core = mock_core(_CTX, custom)
    assert len(core["procedure"]) == 2
    assert core["procedure"][0]["phase"] == "HĐ 1"


def test_generate_core_falls_back_to_mock_with_new_shape():
    # Không có API key trong test -> generate_core tự rơi về mock shape mới.
    core, used_mock = generator.generate_core(_CTX)
    assert used_mock is True
    assert isinstance(core["objectives"], dict)
    assert core["procedure"][0]["to_chuc_thuc_hien"]


def test_cv5512_exemplar_loaded():
    tpl = get_template("cv5512")
    assert tpl.exemplar, "cv5512 phải có exemplar"
    ex = tpl.exemplar[0] if isinstance(tpl.exemplar, list) else tpl.exemplar
    assert set(ex["objectives"]) == {"kien_thuc", "nang_luc", "pham_chat"}
    assert ex["procedure"]


def test_exemplar_goes_into_prompt():
    tpl = get_template("cv5512")
    block = generator._template_block(tpl)
    assert "VÍ DỤ THAM KHẢO" in block
    assert "tĩnh điện" in block  # nội dung đặc trưng của exemplar


def test_exemplar_not_copied_into_mock_output():
    # Mock không dùng exemplar -> output KHÔNG được chứa nội dung exemplar.
    import json as _json

    core = mock_core(_CTX, get_template("cv5512"))
    blob = _json.dumps(core, ensure_ascii=False)
    assert "tĩnh điện" not in blob


def test_checklist_still_13_with_new_shape():
    core = mock_core(_CTX)
    items = run_checklist(core, _CTX)
    assert len(items) == 13
    # tiêu chí #6 đọc field mới (noi_dung + to_chuc_thuc_hien) -> pass
    ts = next(i for i in items if i["key"] == "teacher_student")
    assert ts["status"] == "pass"
    # objectives_list gộp đúng 3 phần
    assert objectives_list(core)
