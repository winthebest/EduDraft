# Kế hoạch chuyển sang flow tạo giáo án & học liệu theo giai đoạn

> Tài liệu thiết kế (Phase 0). Mục tiêu: chuyển EduDraft AI từ **sinh một phát**
> (one-shot) sang **flow 10 bước có giáo viên duyệt giữa chừng** mô tả trong
> [`flow-tao-giao-an-va-hoc-lieu.md`](flow-tao-giao-an-va-hoc-lieu.md).
>
> **Phạm vi đã chốt:** giữ nguyên lĩnh vực **Hóa học THCS** (system prompt, checklist
> 13 tiêu chí, format công thức không đổi). Flow 10 bước là **khung tương tác chung**;
> nội dung sinh ra vẫn là Hóa THCS, không tổng quát hóa môn.

---

## 1. Khác biệt cốt lõi so với hiện tại

Hiện tại `POST /projects/{id}/generate` chạy LangGraph một lần, sinh **toàn bộ**
(core + học liệu + quiz) rồi lưu vào `Draft`. Giáo viên chỉ sửa *sau khi* đã sinh hết.

Flow mới đảo nguyên tắc: **"đề xuất → giáo viên chọn → rồi mới sinh"**. AI không sinh
học liệu nào khi giáo viên chưa chọn. Vì vậy cần:

- Tách quá trình sinh thành **các giai đoạn rời** (mỗi giai đoạn 1 endpoint).
- Lưu **trạng thái trung gian** (khung, đề xuất, lựa chọn, cấu hình) giữa các lần gọi.
- Một **state machine** ràng buộc thứ tự giai đoạn.

Endpoint `generate` cũ **được giữ lại** (đường tắt "sinh nhanh toàn bộ") để không vỡ
luồng demo hiện hành; flow mới chạy song song qua các endpoint giai đoạn.

---

## 2. State machine — `project.stage`

Thêm cột `stage` cho `LessonProject` (tách khỏi `status` hiện có `draft|reviewed|exported`,
vốn dùng cho vòng đời xuất bản). `stage` mô tả vị trí trong flow tạo:

```
info ──► skeleton ──► proposed ──► configured ──► generated ──► synced ──► checked ──► exported
 (1)       (2)          (3,4)         (5)            (6,7)         (8)        (9)        (10)
```

| stage | Sau bước | Ý nghĩa | Hành động hợp lệ tiếp theo |
|---|---|---|---|
| `info` | 1 | Đã nhập thông tin bài học | `generate-skeleton` |
| `skeleton` | 2 | Có khung giáo án (chưa học liệu) | sửa khung, `propose-materials` |
| `proposed` | 3 | AI đã đề xuất *loại* học liệu/hoạt động | `select-materials` (bước 4) |
| `configured` | 4–5 | GV đã chọn + cấu hình học liệu | `generate-materials` |
| `generated` | 6 | Đã sinh nội dung học liệu đã chọn | duyệt từng cái, `sync` |
| `synced` | 7–8 | Đã ghép học liệu vào mục II/III | `precheck` |
| `checked` | 9 | Đã kiểm tra (thời lượng, cảnh báo mạng) | `export-bundle` |
| `exported` | 10 | Đã xuất trọn bộ | — (có thể quay lại sửa) |

**Quy tắc:** chuyển stage chỉ tiến 1 bước theo thứ tự; cho phép *lùi* khi GV sửa
(vd đang `generated` mà sửa khung → quay lại `skeleton`, các đề xuất/lựa chọn phía sau
được đánh dấu stale). Endpoint sai stage → trả `409 Conflict` kèm stage hiện tại.

> Migration nhẹ: cột mới `stage` default `info`; project cũ (đã có draft) seed thành
> `synced` để không kẹt. SQLite dev tự thêm cột qua `ALTER TABLE` ở startup (xem mục 6).

---

## 3. Mô hình dữ liệu — mở rộng `Draft.content_json`

Không tạo bảng mới. Mở rộng `Draft.content_json` thành 1 object có các khối tách bạch
theo giai đoạn. Các khối core/học liệu/quiz hiện tại **giữ nguyên khóa** (export/checklist/FE
cũ không phải đổi); chỉ **thêm** các khối mới:

```jsonc
{
  // ── Bước 2: khung (đã có, từ generate_core nhưng KHÔNG phiếu chi tiết) ──
  "lesson_overview": "…",
  "objectives": { "kien_thuc": [], "nang_luc": [], "pham_chat": [] },
  "materials": ["…"],            // mục II — DỰ KIẾN ở bước 2, được ghi đè ở bước 8
  "procedure": [                  // tiến trình: mỗi hoạt động ở bước 2 mới có
    {                            // muc_tieu/noi_dung/san_pham, CHƯA phiếu/học liệu
      "phase": "Khởi động",
      "duration_minutes": 5,
      "muc_tieu": "…", "noi_dung": "…", "san_pham": "…",
      "to_chuc_thuc_hien": "",   // điền ở bước 8 (đồng bộ)
      "phieu_hoc_tap": []        // điền ở bước 6 nếu được chọn
    }
  ],

  // ── Bước 3: đề xuất loại học liệu, KHÓA THEO HOẠT ĐỘNG (chưa nội dung) ──
  "material_proposals": {
    "<phase_id>": [
      { "id": "img-khoi-dong", "type": "image", "label": "Hình ảnh tình huống",
        "purpose": "…", "duration_minutes": 2 }
    ]
  },

  // ── Bước 4–5: lựa chọn + cấu hình của GV (không LLM) ──
  "selections": {
    "<phase_id>": {
      "<proposal_id>": {
        "selected": true,
        "config": { "hinh_thuc": "nhom_4", "thoi_gian": 8, "so_nhiem_vu": 3,
                    "phan_hoa": true, "co_dap_an": true, "kho_giay": "A4" }
      }
    }
  },

  // ── Bước 6: nội dung học liệu đã sinh (mỗi item có bản HS + bản GV) ──
  "generated_materials": [
    { "id": "img-khoi-dong", "phase_id": "…", "type": "image",
      "title": "Hình ảnh khởi động",
      "student_view": { … }, "teacher_view": { … },
      "approved": false }      // bước 7
  ],

  // ── Bước 9: kết quả kiểm tra trước xuất ──
  "precheck": {
    "total_minutes": 36, "target_minutes": 35,
    "warnings": ["Vượt 1 phút", "Video phụ thuộc Internet"]
  }
}
```

`phase_id`: id ổn định cho mỗi hoạt động (vd slug `khoi-dong`, `hinh-thanh-kien-thuc`) —
sinh ở bước 2 và giữ nguyên xuyên suốt để khớp proposals/selections/materials.

---

## 4. Endpoint theo bước (REST, dưới `/projects/{id}`)

| Bước | Method + path | LLM? | Tái dùng | Mới |
|---|---|---|---|---|
| 2 | `POST /generate-skeleton` | có | `generate_core` (prompt rút gọn: bỏ phiếu, quiz) | tách prompt "chỉ khung" |
| 3 | `POST /propose-materials` | có | `_context_block`, sources | `propose_materials()` |
| 4 | `PUT  /selections` | không | repo | lưu `selections.selected` |
| 5 | `PUT  /selections/{phase}/{pid}/config` | không | repo | lưu `config` |
| 6 | `POST /generate-materials` | có | `generate_phieu`, quiz, + loại mới | `generate_material(type, config)` |
| 7 | `PUT  /materials/{mid}/approve` & `regenerate-field`-style | tùy | `generate_field` | duyệt/sửa từng học liệu |
| 8 | `POST /sync` | không | merge | ghép mục II + `to_chuc_thuc_hien` mục III |
| 9 | `POST /precheck` | không | `run_checklist` | rule tổng-thời-gian + cảnh báo mạng |
| 10 | `GET  /export-bundle.zip` | không | `build_docx` | nhiều artifact + zip |

Endpoint cũ giữ nguyên: `generate`, `regenerate-field`, `generate-phieu`, `draft`,
`checklist`, `export.docx`.

---

## 5. Generator: hàm cần thêm (trong `src/services/generator.py`)

- **`generate_skeleton(context, sources)`** — như `generate_core` nhưng prompt yêu cầu
  **chỉ** mục tiêu + thiết bị *dự kiến* + tiến trình (muc_tieu/noi_dung/san_pham), KHÔNG
  sinh `phieu_hoc_tap`, `to_chuc_thuc_hien` chi tiết, quiz. Gán `phase_id` cho mỗi hoạt động.
- **`propose_materials(context, skeleton, sources)`** — trả map `phase_id → [đề xuất loại]`,
  mỗi đề xuất chỉ có `type/label/purpose/duration`, **không nội dung**.
- **`generate_material(material_type, context, activity, config, sources)`** — dispatch theo
  `type`. Các loại từ tài liệu flow:
  - `phieu_hoc_tap` → tái dùng `generate_phieu` (+ config: số nhiệm vụ, phân hóa, đáp án).
  - `quiz` → tái dùng `generate_quiz` (+ config: số câu, phân bố nhận biết/thông hiểu/vận dụng).
  - `image` (hình ảnh khởi động) → mô tả ảnh + câu hỏi + bản GV (mới).
  - `video` (kịch bản dùng link) → trước/trong/sau khi xem + phương án mất mạng (mới).
  - `tinh_huong` (vận dụng) → tình huống + sản phẩm + bảng kiểm (mới).
  - `bang_kiem` → tiêu chí đánh giá (mới).
  Mỗi loại trả `{student_view, teacher_view}` đúng tinh thần "Bản học sinh / Bản giáo viên".

Mỗi hàm theo đúng pattern `_llm_json(... no_key_fn=mock, on_error_fn=rỗng/mock ...)` đang dùng,
để giữ mock-fallback chạy khi không có API key.

---

## 6. Việc ở tầng dữ liệu / hạ tầng

- `db_models.py`: thêm `LessonProject.stage` (`String(20)`, default `"info"`).
- `storage/`: startup `ALTER TABLE lesson_projects ADD COLUMN stage` nếu thiếu (SQLite dev),
  seed project cũ → `synced`.
- `schemas.py`: thêm Pydantic model cho từng request/response giai đoạn.
- `mock_data.py`: thêm mock cho `propose_materials` và các loại học liệu mới.
- Checklist (`checklist.py`): thêm tiêu chí tổng-thời-lượng và cảnh báo phụ-thuộc-Internet
  (dùng cho bước 9; không phá 13 tiêu chí cũ).

---

## 7. Frontend

`Editor.jsx` chuyển thành **wizard nhiều bước** (hoặc thêm các page con theo stage). Mỗi
stage map 1 màn:

- Khung giáo án (sửa + "Duyệt khung").
- Danh sách đề xuất học liệu theo hoạt động (checkbox "chọn nhanh").
- Form cấu hình nhanh per học liệu.
- Xem trước học liệu (bản HS / bản GV) + duyệt từng cái.
- Màn kiểm tra trước xuất (cảnh báo + lựa chọn xử lý).
- Trang xuất trọn bộ (chọn artifact / tải ZIP).

`api.js`: thêm hàm gọi mỗi endpoint giai đoạn. Router (`App.jsx`) có thể giữ 1 route
`/projects/:id` và điều hướng nội bộ theo `stage`.

---

## 8. Lộ trình phase (làm dọc BE→FE, mỗi phase demo được)

| Phase | Bước flow | Nội dung | Demo được |
|---|---|---|---|
| **0** | — | Tài liệu này (state machine + schema) | ✅ XONG |
| **1** | 2 | `stage`, `generate-skeleton`, FE khung + "Duyệt khung" | ✅ XONG |
| **2** | 3–4 | `propose-materials`, `selections`, FE chọn nhanh | ✅ XONG |
| **3** | 5–6 | config + `generate-material` (gồm loại mới) | ✅ XONG |
| **4** | 7–8 | duyệt từng học liệu, `sync` mục II/III | ✅ XONG |
| **5** | 9 | `precheck` (thời lượng + cảnh báo mạng) | ✅ XONG |
| **6** | 10 | `export-bundle.zip` nhiều artifact | ✅ XONG |

---

## 9. Rủi ro & quyết định còn mở

- **Tương thích ngược:** project/draft cũ phải vẫn mở được ở Editor. Cách xử lý: seed
  stage `synced` + các khối mới mặc định rỗng; Editor cũ đọc đúng các khóa core/quiz cũ.
- **`phase_id` ổn định:** nếu GV sửa khung làm đổi số/thứ tự hoạt động → cần re-key
  proposals/selections. Phase 1 sẽ chốt cách sinh & giữ `phase_id`.
- **Loại học liệu mới (image/video/tình huống/bảng kiểm):** chưa có trong export DOCX
  hiện tại → Phase 4/6 bổ sung renderer.
- **LangGraph:** các node `core/extras/checklist` được tái dùng làm logic giai đoạn; bản
  thân `generator_graph` (one-shot) giữ cho endpoint `generate` cũ.

---

Sau khi bạn duyệt tài liệu này, Phase 1 bắt đầu code: cột `stage` + `generate-skeleton` + FE khung.
