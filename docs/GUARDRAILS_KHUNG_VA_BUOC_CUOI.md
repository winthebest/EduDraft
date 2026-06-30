# Guardrail: Bước Khung và Bước Cuối

> Tài liệu kỹ thuật mô tả các "chốt chặn" (guardrail) ở hai điểm rủi ro nhất của luồng
> soạn giáo án: **bước Khung** (đầu vào sang đề xuất học liệu) và **bước Cuối**
> (Kiểm tra → Hoàn tất → Xuất). Cập nhật: 2026-06-30.

## Mục lục
- [Triết lý chung](#triết-lý-chung)
- [Phần A — Guardrail bước KHUNG](#phần-a--guardrail-bước-khung)
  - [A1. Luật hình thức tất định (FE)](#a1-luật-hình-thức-tất-định-frontend)
  - [A2. Cổng ngữ nghĩa LLM (BE)](#a2-cổng-ngữ-nghĩa-llm-backend)
  - [A3. Chữ ký khung — cảnh báo dây chuyền](#a3-chữ-ký-khung--cảnh-báo-dây-chuyền)
  - [A4. Sơ đồ chặn bước khung](#a4-sơ-đồ-chặn-bước-khung)
- [Phần B — Guardrail bước CUỐI](#phần-b--guardrail-bước-cuối)
  - [B1. Rule checks tất định — CHẶN](#b1-rule-checks-tất-định--chặn-hoàn-tất)
  - [B2. LLM judge mềm — tư vấn](#b2-llm-judge-mềm--tư-vấn)
  - [B3. "Cần rà soát" (review_flags) — rọi](#b3-cần-rà-soát-review_flags--rọi-chỗ)
  - [B4. Gate Hoàn tất + Xuất (FE)](#b4-gate-hoàn-tất--xuất-frontend)
  - [B5. Chữ ký đồng bộ — sync stale](#b5-chữ-ký-đồng-bộ--sync-stale)
  - [B6. Sơ đồ gate bước cuối](#b6-sơ-đồ-gate-bước-cuối)
- [Guard xuyên suốt: bảo vệ nội dung sửa tay](#guard-xuyên-suốt-bảo-vệ-nội-dung-sửa-tay)
- [Phụ lục — Bảng tham chiếu file/hàm](#phụ-lục--bảng-tham-chiếu-filehàm)

---

## Triết lý chung

Hai nguyên tắc chi phối **toàn bộ** guardrail trong app:

1. **Gate cứng phải AN TOÀN — chỉ chặn khi chắc chắn.** Việc rõ ràng (thiếu mục bắt buộc,
   quiz lệch đáp án, thời lượng = 0, nội dung lạc đề) → **chặn**. Việc mơ hồ (cân bằng
   phương trình, đúng/sai chuyên môn, văn phong) → **cảnh báo/tư vấn**, không chặn. Mục tiêu
   là không bao giờ chặn nhầm một giáo án vốn hợp lệ.

2. **Fail-open khi LLM hỏng.** Mọi cổng dùng LLM đều tự cho qua (`ok=True`) khi không có API
   key hoặc LLM lỗi — người dùng hợp lệ không bị kẹt vì hạ tầng AI. Lớp luật tất định + GV
   tự duyệt vẫn còn đó để bù.

Hệ quả: mỗi guardrail là **nhiều tầng** xếp chồng — tầng tất định (free, chắc tay) gánh phần
"chặn", tầng LLM bù phần ngữ nghĩa, và GV luôn là người quyết định cuối.

---

## Phần A — Guardrail bước KHUNG

**Mục tiêu:** không để một khung rác / lạc đề / trùng lặp đi tiếp sang bước đề xuất & sinh
học liệu — vì mọi thứ phía sau (đề xuất, học liệu, giáo án) đều **sinh ra từ khung**.

Cổng kích hoạt khi GV bấm **"Duyệt khung →"**. Có 2 tầng chặn cứng + 1 tầng cảnh báo.

### A1. Luật hình thức tất định (frontend)

Chạy hoàn toàn ở client, **không gọi LLM** → phản hồi tức thì khi gõ. Là nguồn lỗi chung cho
cả inline error (viền đỏ + dòng lý do dưới ô) lẫn panel "Cần sửa N lỗi".

- **File:** `frontend/src/pages/Editor.jsx`
- **Hàm cốt lõi:** `skeletonFieldErrors(draft, lessonTotal)` → trả map lỗi từng ô;
  `skeletonIssues()` làm phẳng thành danh sách (mỗi lỗi 1 dòng, bấm để cuộn tới ô);
  `badText(value, min)` kiểm 1 đoạn; `dupStats(a, b)` so trùng giữa 2 ô.

**Luật trong từng ô** (`badText`):

| Luật | Điều kiện báo lỗi |
|---|---|
| Để trống | chuỗi rỗng sau trim |
| Quá ngắn | độ dài `< min` (xem ngưỡng dưới) |
| Spam ký tự | 1 ký tự lặp ≥ 7 lần liên tiếp (`aaaaaaa`, `!!!!!!!`) |
| Thiếu chữ | số chữ cái `< 3` (chặn toàn số/ký hiệu) |
| Quá nhiều số/ký tự đặc biệt | tỉ lệ chữ / ký tự không-trắng `< 0.25` |
| Dòng trùng trong ô | có ≥ 2 dòng và tồn tại dòng trùng nhau |
| Lặp từ (spam) | ≥ 6 từ nhưng tỉ lệ từ khác nhau `< 0.4` |

**Ngưỡng tối thiểu** (`SKEL_MIN`): `phase` (tên hoạt động) ≥ 3, `overview` (tổng quan) ≥ 50,
`obj` (mỗi nhóm mục tiêu) ≥ 50, `abc` (a/b/c mỗi hoạt động) ≥ 50, `line` (thiết bị) ≥ 3 ký tự.

**Luật thời lượng:** mỗi hoạt động không vượt thời lượng bài (clamp khi nhập); **tổng** thời
lượng các hoạt động `> lessonTotal` → lỗi `total`.

**Luật TRÙNG / GẦN GIỐNG GIỮA các ô** (chống copy-paste 1 nội dung sang nhiều ô — luật
trong-ô không bắt được). So mọi cặp ô có nội dung thực: tổng quan, 3 nhóm mục tiêu, thiết bị,
và a/b/c của từng hoạt động. Hai phép đo bù nhau:

| Đo | Công thức | Bắt ca |
|---|---|---|
| **Jaccard** | `|giao| / |hợp|` | sửa nhẹ ở **cả hai** ô theo 2 hướng |
| **Overlap** (hệ số chứa) | `|giao| / |tập nhỏ hơn|` | 1 ô là **bản con** của ô kia (copy rồi xóa/thêm vài dòng) |

Ngưỡng: báo "gần giống" khi `jaccard ≥ 0.70` **HOẶC** `overlap ≥ 0.85`, và chỉ xét khi cặp ô
có `≥ 5` từ khác nhau (`SKEL_DUP_MIN_WORDS`) để tránh báo nhầm cụm ngắn. Trùng y hệt → "trùng
nội dung với …".

**Cách chặn:** trong `duyetKhung()`:
```js
const issues = skeletonIssues(draft, duration);
if (issues.length) return;   // còn lỗi hình thức -> KHÔNG gọi LLM, KHÔNG sang bước sau
```
Nút "Duyệt khung" khi bấm sẽ set `touched=true` → mọi ô sai lộ viền đỏ + panel liệt kê lỗi
(bấm từng dòng để cuộn + focus tới đúng ô).

### A2. Cổng ngữ nghĩa LLM (backend)

Bắt các ca **ngữ nghĩa** mà đếm ký tự không thấy: lạc đề (nội dung của bài/lĩnh vực khác),
vô nghĩa / chữ ghép bừa, thô tục - phản cảm, văn bản cố ý chèn để phá, và **các ô liên
quan/trùng nhau**.

- **Endpoint:** `POST /projects/{id}/review-skeleton` (`src/api/lesson/flow.py::review_skeleton`)
- **Service:** `src/services/generator.py::review_skeleton(context, skeleton)` → `(ok, issues)`
- **Model:** `REVIEW_MODEL` (`resolved_review_model`) — mặc định model *thinking*
  (`qwen3-235b-a22b-thinking-2507`), bắt buộc streaming. Xem nhánh streaming opt-in trong
  `call_json`.
- **Quota:** dùng `UserDep` (KHÔNG tính quota) — đây là cổng kiểm, không phải lượt sinh.
- **Không đổi stage:** chỉ là cổng trước khi GV duyệt.

**Hành vi quan trọng:**
- Chỉ cờ khi khung **RÕ RÀNG** không phải kế hoạch bài dạy cho chủ đề đã cho. Nghi ngờ →
  **cho qua**. Tuyệt đối không soi lỗi vụn về văn phong / thiếu chi tiết (tránh chặn nhầm GV thật).
- **Fail-open:** không có API key hoặc `LLMError` → trả `(True, [])`.
- Trả `{"ok": bool, "issues": [str]}`; `ok=false` cần ≥ 1 trường vi phạm rõ ràng, mỗi issue
  mô tả ngắn kèm tên trường.

**Luồng trong `duyetKhung()` (FE)** — thứ tự đúng:
1. `api.updateDraft(...)` — lưu khung hiện tại để LLM đọc đúng nội dung đang sửa.
2. `api.reviewSkeleton(...)` — cổng ngữ nghĩa. Nếu `!review.ok` → set `aiIssues` (hiển thị
   panel "AI phát hiện nội dung không hợp lệ") rồi **return** (chặn, không sang đề xuất).
3. Chỉ khi qua cả 2 cổng → `api.proposeMaterials(...)` → sang bước đề xuất học liệu.

### A3. Chữ ký khung — cảnh báo dây chuyền

Tầng **không chặn** (advisory), giải quyết rủi ro "ảo đồng bộ": GV đã sinh học liệu rồi quay
lại sửa khung → học liệu cũ có thể không còn khớp.

- Lúc **sinh học liệu**, backend đóng dấu chữ ký khung vào `draft._mat_skel_sig`
  (`src/api/lesson/flow.py::_skel_sig` = `phase_id|a|b|c` mỗi hoạt động, nối bằng `§`).
- FE tính lại chữ ký hiện tại (`Editor.jsx::skelSig`, **khớp y hệt** backend) và so. Lệch →
  banner hổ phách "**Khung đã thay đổi sau khi sinh học liệu**" với 3 lựa chọn:
  **Giữ nguyên** · **Cập nhật gợi ý** (re-propose) · **Sinh lại học liệu** (có xác nhận đè).
- "Giữ nguyên" nhớ theo chữ ký đã bỏ qua (`matStaleDismiss`) — đổi khung tiếp mới hiện lại.

### A4. Sơ đồ chặn bước khung

```
GV bấm "Duyệt khung →"
        │
        ▼
[A1] Luật hình thức (FE, tất định)  ──(còn lỗi)──► viền đỏ + panel lỗi, DỪNG
        │ (sạch)
        ▼
   Lưu khung (updateDraft)
        │
        ▼
[A2] Cổng ngữ nghĩa LLM (BE)        ──(ok=false)─► panel "AI phát hiện…", DỪNG
        │ (ok=true, hoặc fail-open)
        ▼
   proposeMaterials → sang bước Đề xuất học liệu
        ┊
        ┊ (sau khi sinh học liệu, nếu quay lại sửa khung)
        ▼
[A3] Lệch chữ ký khung → banner cảnh báo dây chuyền (KHÔNG chặn)
```

---

## Phần B — Guardrail bước CUỐI

**Mục tiêu:** không để giáo án thiếu cấu trúc / có lỗi rõ ràng được **Hoàn tất** và **Xuất**;
đồng thời **rọi** những chỗ chuyên môn rủi ro cao để GV kiểm chứng. Một lần bấm "Kiểm tra chất
lượng" chạy 3 tầng song song; kết quả lưu vào `draft.evaluation`.

- **Endpoint:** `POST /projects/{id}/evaluate` (`src/api/lesson/generate.py::evaluate_lesson`)
- **Service:** `src/services/evaluator.py::evaluate(content, context, sources)` →
  `{ready, checks, soft, flags}`

### B1. Rule checks tất định — CHẶN Hoàn tất

`evaluator.rule_checks()` — không LLM. Mỗi check `pass` / `warn` / `fail`. **`fail` = chặn
Hoàn tất**; `warn` chỉ nhắc. `ready = không có check nào fail`.

| id | Nhóm | Mức khi lỗi | Điều kiện |
|---|---|---|---|
| `objectives` | Cấu trúc | **fail** | thiếu mục tiêu bài học (mục I) |
| `objectives_parts` | Cấu trúc | warn | thiếu 1 trong 3 phần kiến thức/năng lực/phẩm chất |
| `materials` | Cấu trúc | warn | chưa liệt kê thiết bị & học liệu (mục II) |
| `procedure` | Cấu trúc | **fail** | thiếu tiến trình dạy học (mục III) |
| `activity_core` | Cấu trúc | **fail** | có hoạt động thiếu a) Mục tiêu / b) Nội dung / c) Sản phẩm |
| `activity_tochuc` | Cấu trúc | warn | có hoạt động chưa có d) Tổ chức thực hiện |
| `time_budget` | Thời lượng | **fail** nếu = 0; warn nếu lệch > 5 phút | tổng phút các hoạt động |
| `internet` | Thời lượng | warn | có học liệu phụ thuộc Internet (video/link) |
| `assessment` | Đánh giá | **fail** nếu quiz lỗi; warn nếu không có quiz | mỗi câu cần ≥ 2 lựa chọn + có đáp án khớp `answer_key` |
| `equations` | Chuyên môn | warn | phương trình **chắc chắn** chưa cân bằng (best-effort, tri-state, bỏ qua khi không tự kiểm được) |
| `placeholder` | Hoàn thiện | **fail** | còn token tạm: `todo`, `tbd`, `placeholder`, `xxx`, `lorem ipsum` |

> Lưu ý thiết kế: cân bằng phương trình chỉ **warn** (không fail) vì parser cố ý nghiêm — gặp
> token lạ (nhãn trạng thái `(k)`, `·nH₂O`, điện tích…) thì **bỏ qua** để không cảnh báo nhầm.

### B2. LLM judge mềm — tư vấn

`evaluator.judge()` — chấm 1–5 ba trục, **KHÔNG chặn**, chỉ hiển thị tham khảo. Dùng model
sinh nội dung (`resolved_generator_model`).

| Trục | Trọng số | Nội dung |
|---|---|---|
| `alignment` | 0.3 | mục tiêu ↔ hoạt động ↔ sản phẩm ↔ câu hỏi có nhất quán |
| `subject_accuracy` | 0.4 | kiến thức, phương trình, hiện tượng, **an toàn** có đúng |
| `sgk_grounding` | 0.3 | bám tài liệu nguồn, không bịa trái nguồn |

`overall` = trung bình có trọng số. Chưa có key / LLM lỗi → `used_mock=True`, panel hiển thị
"chưa chấm được phần chuyên môn" — **rule checks ở trên vẫn có hiệu lực**.

### B3. "Cần rà soát" (review_flags) — rọi chỗ

Tầng 3, **advisory** — RỌI chỗ rủi ro cao để GV **kiểm chứng**, KHÔNG phán đúng/sai và **KHÔNG
ảnh hưởng `ready`**. Triết lý: model chưa đủ giỏi để *verify* lập luận Hóa, nhưng *định vị* chỗ
đáng rà thì làm được.

- **Tầng tất định** (`_deterministic_flags`, free) gánh phần `high` đáng tin:
  - Phương trình: lệch → `high`; không tự kiểm được → `low`.
  - Quiz: thiếu đáp án/lựa chọn → `high` (`dap_an`); câu có số liệu/đơn vị → `med`.
  - An toàn (`an_toan`): bài có thí nghiệm/hóa chất → flag `high` cho lưu ý an toàn (kể cả khi
    thiếu); thao tác/hóa chất nguy hiểm trong tiến trình (regex hẹp: axit đặc, khí độc, kim
    loại kiềm) → `high`.
- **Tầng LLM annotator** gập **vào chính call judge** (0 call mới): bù thêm `med`. AI chỉ được
  `high` cho `an_toan`; còn lại tối đa `med` — tầng tất định mới là nguồn `high`.
- Gộp: dedupe theo `(location, kind)`, xếp theo severity, **cap 7** flag.
- GV đánh dấu mỗi flag **"Đã kiểm" / "Bỏ qua"** → lưu lại (giữ khi tải lại) và là nhãn
  precision cho flywheel (nhóm hay bị "bỏ qua" = hay báo thừa).

### B4. Gate Hoàn tất + Xuất (frontend)

Đây là **chốt chặn cứng** ở FE, dựa trên kết quả B1:

- **`canFinalize = !finalized && Boolean(evaluation?.ready)`** — chỉ cho bấm "Hoàn tất" khi đã
  chấm chất lượng và **không còn lỗi đỏ**. Nút Hoàn tất disabled kèm tooltip "Cần Kiểm tra chất
  lượng đạt yêu cầu trước".
- **`finalize()`** → lưu lần cuối, `status = "reviewed"`, `stage = "checked"`.
- **`finalized = status === "reviewed" || "exported"`** → chỉ **sau** khi finalized mới **mở
  khóa Xuất** (PDF / Word / ZIP trọn bộ) trong `ExportPanel`. Trước đó các nút xuất bị khóa.
- **Tự vô hiệu hóa kết quả cũ:** `setField()` (mọi lần sửa nội dung) gọi `setEvaluation(null)`
  → kết quả chấm cũ không còn đúng, buộc GV **kiểm tra lại** trước khi Hoàn tất. Đây là chốt
  chống "đã đạt rồi sửa bậy rồi xuất".

### B5. Chữ ký đồng bộ — sync stale

Song song với A3, ở phía sau bước Đồng bộ: học liệu đổi (duyệt thêm/bớt, sửa tay) sau khi đã
đồng bộ vào giáo án → giáo án tổng hợp có thể lỗi thời.

- Lúc **đồng bộ**, backend đóng dấu `draft._sync_mat_sig` (`flow.py::_sync_sig` = tập
  `id:rev` của học liệu **đã duyệt**, sắp xếp). Mỗi lần GV sửa tay 1 học liệu thì `rev` tăng
  (`update_material`).
- FE tính lại (`Editor.jsx::syncSig`) và so. Lệch → banner "**Học liệu đã thay đổi sau lần
  đồng bộ**" với nút **Đồng bộ lại** (advisory, không chặn).

### B6. Sơ đồ gate bước cuối

```
GV bấm "Kiểm tra chất lượng"
        │
        ▼
  evaluator.evaluate()
        ├── [B1] rule_checks  → ready = (không có fail)   ── CHẶN ──┐
        ├── [B2] judge (1-5, 3 trục)   → tư vấn (không chặn)        │
        └── [B3] review_flags (cap 7)  → rọi chỗ rà (không chặn)    │
                                                                    ▼
                                              canFinalize = ready && chưa finalized
                                                                    │
                                              ┌──── ready=false ────┴── nút Hoàn tất DISABLED
                                              │
                                         ready=true
                                              ▼
                                       GV bấm "Hoàn tất"
                                              │  status=reviewed, stage=checked
                                              ▼
                                    MỞ KHÓA Xuất PDF / Word / ZIP
                                              ┊
                                              ┊ (nếu sửa nội dung sau đó)
                                              ▼
                                  setEvaluation(null) → phải Kiểm tra lại
                                  [B5] lệch chữ ký đồng bộ → banner "Đồng bộ lại"
```

---

## Guard xuyên suốt: bảo vệ nội dung sửa tay

Áp dụng ở mọi bước có nút "Sinh lại" — chống AI ghi đè mất phần GV đã chỉnh tay:

- **`requestRegenField(fieldKey, label)`** (`Editor.jsx`): nếu ô **đang có nội dung** →
  mở `ConfirmDialog` "bản AI mới sẽ THAY THẾ phần đã chỉnh tay" trước khi gọi `regenField`.
- **"Sinh lại học liệu"** (từ banner A3) cũng qua xác nhận "sẽ thay thế học liệu hiện có
  (kể cả phần đã sửa tay / đã duyệt)".
- **Sửa tay học liệu** (`update_material`, BE) luôn `approved=False` + tăng `rev` → buộc GV
  rà & duyệt lại, đồng thời kích hoạt cảnh báo đồng bộ lại (B5).

---

## Phụ lục — Bảng tham chiếu file/hàm

| Guardrail | Loại | File | Hàm / endpoint |
|---|---|---|---|
| A1 Luật hình thức khung | FE tất định | `frontend/src/pages/Editor.jsx` | `skeletonFieldErrors`, `skeletonIssues`, `badText`, `dupStats` |
| A2 Cổng ngữ nghĩa khung | BE LLM (fail-open) | `src/services/generator.py`, `src/api/lesson/flow.py` | `review_skeleton`, `POST /review-skeleton` |
| A3 Chữ ký khung | advisory | `src/api/lesson/flow.py`, `Editor.jsx` | `_skel_sig`, `skelSig`, banner `showMatStale` |
| B1 Rule checks | BE tất định (chặn) | `src/services/evaluator.py` | `rule_checks`, `_structure_checks`, `_assessment_checks`, `_time_checks`, `_placeholder_checks`, `_equation_checks` |
| B2 LLM judge | BE LLM (tư vấn) | `src/services/evaluator.py` | `judge`, `_normalize_judge` |
| B3 review_flags | advisory | `src/services/evaluator.py` | `review_flags`, `_deterministic_flags`, `_normalize_ai_flag` |
| B4 Gate Hoàn tất/Xuất | FE (chặn) | `frontend/src/pages/Editor.jsx` | `canFinalize`, `finalize`, `finalized`, `ExportPanel` |
| B5 Chữ ký đồng bộ | advisory | `src/api/lesson/flow.py`, `Editor.jsx` | `_sync_sig`, `syncSig`, banner `showSyncStale` |
| Bảo vệ sửa tay | FE confirm | `frontend/src/pages/Editor.jsx` | `requestRegenField`, `ConfirmDialog` |

### Endpoint liên quan
- `POST /projects/{id}/review-skeleton` — cổng ngữ nghĩa khung (A2).
- `POST /projects/{id}/evaluate` — chấm chất lượng bước cuối (B1–B3), lưu `draft.evaluation`.
- `POST /projects/{id}/generate-materials` — đóng dấu `_mat_skel_sig` (A3).
- `PUT /projects/{id}/materials/{mid}` — sửa tay, `approved=False` + `rev++` (B5, bảo vệ sửa tay).
- `POST /projects/{id}/sync` — đóng dấu `_sync_mat_sig` (B5).
