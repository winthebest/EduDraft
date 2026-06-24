"""Bước 8 (flow) — đồng bộ học liệu đã duyệt vào giáo án (rule-based)."""
from src.services.assemble import assemble_giaoan


def test_assemble_fills_to_chuc_phieu_and_appendix():
    content = {
        "materials": ["Máy chiếu"],
        "procedure": [
            {"phase_id": "hd2", "phase": "Hình thành kiến thức", "to_chuc_thuc_hien": ""},
            {"phase_id": "hd9", "phase": "Không có học liệu", "to_chuc_thuc_hien": "giữ nguyên"},
        ],
        "generated_materials": [
            {
                "id": "hd2-phieu_hoc_tap-1",
                "phase_id": "hd2",
                "type": "phieu_hoc_tap",
                "title": "Phiếu học tập số 1",
                "student_view": {"tasks": ["Nhiệm vụ 1", "Nhiệm vụ 2"]},
                "teacher_view": {"answers": ["Đáp án 1"]},
                "approved": True,
            },
            {
                "id": "hd2-video-2",
                "phase_id": "hd2",
                "type": "video",
                "title": "Video minh họa",
                "student_view": {},
                "teacher_view": {},
                "approved": False,  # chưa duyệt -> không đồng bộ
            },
        ],
    }
    out = assemble_giaoan(content)

    hd2 = out["procedure"][0]
    # Hoạt động có học liệu đã duyệt -> to_chuc dẫn chiếu tên học liệu + đổ phiếu
    assert "Phiếu học tập số 1" in hd2["to_chuc_thuc_hien"]
    assert "Video minh họa" not in hd2["to_chuc_thuc_hien"]  # chưa duyệt
    assert hd2["phieu_hoc_tap"] == ["Nhiệm vụ 1", "Nhiệm vụ 2"]
    # Hoạt động không có học liệu -> giữ nguyên
    assert out["procedure"][1]["to_chuc_thuc_hien"] == "giữ nguyên"
    # Mục II bổ sung tiêu đề học liệu đã duyệt (giữ cái cũ)
    assert "Máy chiếu" in out["materials"]
    assert "Phiếu học tập số 1" in out["materials"]
    # Phụ lục chỉ gồm học liệu đã duyệt
    assert out["appendix"] == ["Phụ lục 1: Phiếu học tập số 1"]
