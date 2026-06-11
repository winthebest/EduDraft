# Sample Data — EduDraft AI MVP (Hóa học THCS)

**Toàn bộ dữ liệu trong thư mục này là synthetic**, được tạo theo đặc tả `Synthetic_Data_Format_EduDraft.md`: mô phỏng văn phong SGK Hóa học lớp 8–9 nhưng **không sao chép nguyên văn** bất kỳ sách giáo khoa nào. Phương trình hóa học đã được cân bằng và đáp án bài tập đã được giải lại khi tạo dữ liệu; chạy `python validate_data.py` để kiểm chứng tự động.

## Cấu trúc

```text
sample_data/
  projects/
    bai_phan_ung_hoa_hoc/   # Lớp 8 - lý thuyết + quan sát (demo chính, luồng chuẩn end-to-end)
    bai_tinh_theo_pthh/     # Lớp 8 - luyện tập tính toán (test answer key coverage)
    bai_axit_bazo/          # Lớp 9 - thực hành/thí nghiệm (test safety notes bắt buộc)
    bai_on_tap_chuong/      # Lớp 9 - ôn tập, không thí nghiệm (checklist không bắt lỗi thiếu safety)
    bai_input_mong/         # Edge case - input mỏng, thiếu key concepts
  eval/
    eval_cases.jsonl        # 5 case cho script eval Day 13
  validate_data.py          # kiểm tra tự động theo checklist Day 12
```

Mỗi project gồm:

- `input.json` — input mẫu cho lesson form, khớp các trường bảng `lesson_projects`; dùng kép để seed SQLite và làm fixture pytest.
- `sources/*.md` — 2–3 tài liệu nguồn cho RAG-lite; heading là ranh giới chunk, mỗi section 2–6 câu.
- `mock_outputs/call{1,2,3}_*.json` — mock fallback cho 3 lần gọi LLM (call1: lesson core, call2: học liệu, call3: quiz + answer key).

## Quy ước

- Công thức và phương trình viết sẵn dạng Unicode subscript: CaCO₃, H₂SO₄; mũi tên `→`, khí thoát ra `↑`, kết tủa `↓`. Trong mảng `chemical_equations` không ghi điều kiện phản ứng (điều kiện ghi ở phần văn bản).
- Enum thống nhất: `lesson_type` ∈ {`ly_thuyet`, `luyen_tap`, `thuc_hanh`, `on_tap`}; `student_level` ∈ {`basic`, `mixed`, `advanced`}; `subject` cố định `chemistry`.
- Phần thí nghiệm trong file nguồn luôn kèm câu lưu ý an toàn để generator có nguồn trích cho safety notes.
- Toàn bộ text chuẩn hóa Unicode NFC.

## Negative cases (cố ý cài vào để test)

| Vị trí | Sai lệch cố ý | Mục đích |
|---|---|---|
| `bai_input_mong/mock_outputs/call1_lesson_core.json` | Tổng procedure = 38 phút (≠ 45) | Checklist phải bắn `warn` lệch thời lượng |
| `bai_input_mong/mock_outputs/call3_quiz_answer.json` | Quiz 4 câu, answer_key chỉ có 3 (thiếu id 4) | Test metric answer key coverage (0,75) |
| `bai_on_tap_chuong`, `bai_tinh_theo_pthh` | `safety_notes` là mảng rỗng | Bài không có thí nghiệm — checklist KHÔNG được bắt lỗi thiếu safety |

Các case chuẩn (`bai_phan_ung_hoa_hoc`, `bai_axit_bazo`, `bai_tinh_theo_pthh`, `bai_on_tap_chuong`): tổng `duration_minutes` trong procedure cộng đúng 45; mỗi câu quiz có entry answer_key khớp `id`.

## Kiểm tra

```bash
python validate_data.py
```

Script kiểm tra: JSON/JSONL hợp lệ, trường bắt buộc và enum trong `input.json`, cân bằng nguyên tử từng phương trình trong `chemical_equations`, tổng thời lượng procedure, độ phủ quiz/answer key, chuẩn hóa NFC, và đường dẫn `input_file` trong `eval_cases.jsonl`.
