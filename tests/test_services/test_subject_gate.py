"""Gác cổng môn học: chặn tài liệu nguồn KHÔNG phải Hóa (subject_off_topic)."""
from src.services.ingest import subject_off_topic

# Đề thi Python (lạc môn) — dài, đầy từ khóa lập trình, KHÔNG có tín hiệu Hóa.
PYTHON_EXAM = (
    "ĐỀ THI CUỐI KỲ MÔN LẬP TRÌNH PYTHON. "
    "Câu 1: Viết một function tính giai thừa của n bằng vòng lặp for. "
    "Câu 2: Cho một list các số nguyên, hãy sắp xếp tăng dần và in ra màn hình. "
    "Câu 3: Định nghĩa một class Student với các thuộc tính name, age và một method "
    "display(). Câu 4: Đọc dữ liệu từ file input.txt, đếm số dòng và ghi kết quả ra "
    "output.txt. Lưu ý: mỗi function phải có docstring, xử lý exception khi mở file. "
    "option, condition, iteration là các khái niệm cần nắm."
) * 2

# SGK Hóa 10 (đúng môn) — nhiều từ khóa Hóa + công thức có chỉ số dưới.
CHEM_DOC = (
    "Bài 2: Thành phần của nguyên tử. Nguyên tử gồm hạt nhân mang điện tích dương và "
    "lớp vỏ electron mang điện tích âm. Trong hạt nhân có proton và neutron. Cấu hình "
    "electron của nguyên tử quyết định vị trí trong bảng tuần hoàn. Phản ứng hóa học: "
    "2H₂ + O₂ → 2H₂O. Số oxi hóa và hóa trị của các nguyên tố thay đổi theo chu kì."
)


def test_off_topic_python_exam_bi_chan():
    assert subject_off_topic(PYTHON_EXAM) is True


def test_chem_doc_khong_bi_chan():
    assert subject_off_topic(CHEM_DOC) is False


def test_text_qua_ngan_khong_ket_luan():
    # OCR hỏng / scan trắng -> quá ít căn cứ -> KHÔNG chặn (để bước rà giáo án lo).
    assert subject_off_topic("Hóa học") is False
    assert subject_off_topic("") is False


def test_function_khong_bi_tinh_la_ion():
    # "ion" nằm trong "function"/"option" KHÔNG được tính là tín hiệu Hóa (ranh giới từ).
    text = ("This function returns an option. " * 20) + "The condition iteration loop."
    assert subject_off_topic(text) is True
