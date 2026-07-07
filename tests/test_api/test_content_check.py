"""content_check.classify_source — luồng DEGRADE (không có key LLM trong test).

Không có OPENAI_API_KEY -> call_json raise LLMError -> classify_source degrade về keyword/regex.
Kiểm: chủ đề đúng từ keyword, detected_lesson trích từ dòng "Bài n:", luôn có cờ degraded.
"""
import io

from pypdf import PdfWriter

from src.services.content_check import classify_source

_CHEM_TEXT = (
    "Bài 2: Thành phần của nguyên tử. Nguyên tử gồm hạt nhân mang điện dương và lớp vỏ "
    "electron. Proton, neutron nằm trong hạt nhân. Cấu hình electron quyết định tính chất "
    "hóa học. Phản ứng hóa học tạo liên kết mới giữa các nguyên tố trong bảng tuần hoàn."
)
_OFFTOPIC_TEXT = (
    "Bài 3: Vòng lặp trong Python. Hàm range trả về dãy số. Dùng for để duyệt danh sách, "
    "option và function là khái niệm lập trình. Biến, kiểu dữ liệu, câu điều kiện if else "
    "giúp điều khiển luồng chương trình khi viết mã nguồn phần mềm ứng dụng web."
)


def test_classify_degrades_and_flags_chemistry():
    v = classify_source(_CHEM_TEXT)
    assert v["degraded"] is True  # không có key -> degrade
    assert v["is_chemistry"] is True  # nhiều tín hiệu Hóa
    assert v["detected_lesson"].lower().startswith("bài 2")


def test_classify_degrades_and_flags_offtopic():
    v = classify_source(_OFFTOPIC_TEXT)
    assert v["degraded"] is True
    assert v["is_chemistry"] is False  # đề Python -> không phải Hóa


def test_classify_parses_llm_verdict(monkeypatch):
    import src.services.content_check as cc

    monkeypatch.setattr(
        cc,
        "call_json",
        lambda *a, **k: {
            "is_chemistry": False,
            "confidence": "HIGH",  # hoa/thường -> chuẩn hóa 'high'
            "detected_lesson": "Bài 5: Cấu tạo bảng tuần hoàn",
            "reason": "Nội dung là đề Toán.",
        },
    )
    v = cc.classify_source(_CHEM_TEXT)
    assert v["degraded"] is False
    assert v["is_chemistry"] is False
    assert v["confidence"] == "high"
    # Số bài lấy TẤT ĐỊNH từ chữ in trong tài liệu ("Bài 2" ở đầu _CHEM_TEXT), KHÔNG theo số
    # LLM đoán ("Bài 5") -> hết nhấp nháy số bài. Tên chủ đề vẫn lấy từ LLM.
    assert v["detected_lesson"] == "Bài 2: Cấu tạo bảng tuần hoàn"


def test_classify_bad_confidence_defaults_medium(monkeypatch):
    import src.services.content_check as cc

    monkeypatch.setattr(cc, "call_json", lambda *a, **k: {"is_chemistry": True, "confidence": "chắc chắn"})
    v = cc.classify_source(_CHEM_TEXT)
    assert v["confidence"] == "medium"  # giá trị lạ -> medium
    assert v["degraded"] is False


def test_classify_empty_text_is_safe():
    v = classify_source("")
    assert v["degraded"] is True
    assert v["detected_lesson"] == ""
    # Text quá ngắn -> subject_off_topic trả False -> không kết luận lạc môn (không chặn nhầm).
    assert v["is_chemistry"] is True


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


async def test_extract_pdf_includes_content_check(auth_client):
    res = await auth_client.post(
        "/api/v1/documents/extract-pdf",
        files={"file": ("sgk.pdf", _blank_pdf_bytes(), "application/pdf")},
    )
    assert res.status_code == 200, res.text
    cc = res.json()["content_check"]
    assert cc is not None
    assert {"is_chemistry", "confidence", "detected_lesson", "reason", "degraded"} <= cc.keys()
