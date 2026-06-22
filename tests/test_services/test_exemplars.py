"""Test chọn few-shot exemplar động cho generate_core (Call 1)."""
from src.services.exemplars import select_exemplar


def test_select_exemplar_matches_lesson_type():
    # Bài lý thuyết khác -> lấy mẫu lý thuyết bai13 (phần draft, có procedure 4 HĐ).
    draft = select_exemplar({"lesson_type": "ly_thuyet", "title": "Acid và base"})
    assert draft is not None
    assert isinstance(draft.get("procedure"), list) and draft["procedure"]


def test_select_exemplar_excludes_same_lesson():
    # Đang soạn ĐÚNG bài của mẫu -> phải loại (chống rò rỉ), trả None khi chỉ có 1 mẫu.
    draft = select_exemplar(
        {"lesson_type": "ly_thuyet", "title": "Phản ứng oxi hóa – khử"}
    )
    assert draft is None


def test_select_exemplar_no_context():
    # Không lesson_type/title -> vẫn trả 1 mẫu bất kỳ (không rò rỉ vì không trùng tên).
    draft = select_exemplar({})
    assert draft is not None
