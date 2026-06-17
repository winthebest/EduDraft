"""FR-16 — test thư viện template giáo án CV 5512."""
from src.services import templates


def test_list_templates_has_cv5512():
    items = templates.list_templates()
    assert items, "Phải có ít nhất 1 template"
    ids = [t.id for t in items]
    assert "cv5512" in ids
    # CV 5512 đứng đầu danh sách (mặc định)
    assert items[0].id == "cv5512"


def test_cv5512_sections_complete():
    tpl = templates.get_template("cv5512")
    assert tpl is not None
    # Mục tiêu tách 3 phần + 4 hoạt động CV 5512
    for key in (
        "muc_tieu_kien_thuc",
        "muc_tieu_nang_luc",
        "muc_tieu_pham_chat",
        "hoat_dong_1_mo_dau",
        "hoat_dong_2_hinh_thanh_kien_thuc",
        "hoat_dong_3_luyen_tap",
        "hoat_dong_4_van_dung",
    ):
        assert key in tpl.sections


def test_get_template_unknown_falls_back_to_cv5512():
    tpl = templates.get_template("khong_ton_tai")
    assert tpl is not None
    assert tpl.id == "cv5512"
