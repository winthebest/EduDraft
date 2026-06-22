# Quy trình OCR sách giáo khoa scan thành JSON/Markdown — bản cập nhật V2

Tài liệu này mô tả quy trình xử lý PDF sách giáo khoa dạng scan/image thành dữ liệu có cấu trúc như JSON hoặc Markdown.

Bản V2 được tinh chỉnh cho các bài có layout giống ví dụ: một bài học gồm tiêu đề bài, mục tiêu học tập, nội dung chính, hình minh họa, chú thích hình, sidebar trái/phải, box màu, câu hỏi bên lề, phần ghi nhớ/tổng kết và trang bài tập.

Mục tiêu không chỉ là lấy plain text, mà là giữ được:

```text
text + bbox/layout + page + confidence + semantic block type + region + reading order + traceability
```

---

## 1. Flow tổng thể

```text
PDF scan / screenshot
→ render từng trang thành ảnh
→ OCR bằng Document AI hoặc Cloud Vision
→ lưu raw OCR: text + bbox + confidence + page
→ chuẩn hóa OCR output thành schema nội bộ
→ detect layout regions: main, sidebar, full_width, footer, header
→ group colored boxes / bordered boxes
→ detect figures / captions / subfigures
→ rule-based semantic labeling
→ build reading order theo từng region
→ xuất structured JSON
→ optional: dùng Gemini normalize JSON hoặc Markdown
→ lưu vào database / search engine / học liệu
→ human review các block lỗi hoặc confidence thấp
```

Kiến trúc khuyến nghị:

```text
Document AI / Cloud Vision = OCR hình học
Rule-based parser = ổn định layout
Gemini = hiểu semantic, normalize, kiểm tra sau cùng
```

Không nên dùng một mình Gemini nếu cần bounding boxes chính xác từng dòng hoặc từng token.

---

## 2. Chuẩn bị input

Vì PDF scan/image thường không extract text trực tiếp được, cần render từng trang thành ảnh trước khi OCR.

Ví dụ:

```text
input.pdf
→ page_001.png
→ page_002.png
→ page_003.png
→ page_004.png
→ page_005.png
```

Khuyến nghị:

```text
DPI: khoảng 300
Format: PNG hoặc JPEG chất lượng cao
Giữ page number để map ngược về PDF gốc
Không crop mất header, footer, số trang
Không resize làm méo tỉ lệ trang
```

Nếu ảnh bị nghiêng hoặc chất lượng thấp, nên tiền xử lý thêm:

```text
- deskew: sửa nghiêng trang
- denoise: giảm nhiễu
- contrast enhancement: tăng tương phản
- remove shadow: giảm bóng scan
- normalize orientation: xoay đúng chiều
```

---

## 3. Chạy OCR

Có hai lựa chọn chính:

```text
Ưu tiên: Document AI OCR
Dự phòng / đơn giản hơn: Cloud Vision DOCUMENT_TEXT_DETECTION
```

Với sách giáo khoa có nhiều layout phức tạp, nên ưu tiên **Document AI OCR** vì cần lấy được layout tốt hơn, không chỉ lấy plain text.

Output OCR cần lấy đủ:

```text
full_text
page number
page width / height
blocks
paragraphs
lines
words / tokens
bounding boxes
confidence
```

Không nên chỉ lấy plain text, vì plain text sẽ làm mất thông tin vị trí và dễ làm lẫn thứ tự đọc giữa nội dung chính, sidebar, hình và bài tập.

---

## 4. Lưu raw OCR

Sau khi OCR, cần lưu lại dữ liệu gốc trước khi xử lý layout.

Ví dụ cấu trúc thư mục:

```text
raw_ocr/page_001.json
raw_ocr/page_002.json
raw_ocr/page_003.json
raw_ocr/page_004.json
raw_ocr/page_005.json
```

Mỗi JSON nên có dạng:

```json
{
  "page": 3,
  "width": 768,
  "height": 1024,
  "full_text": "...",
  "blocks": [],
  "paragraphs": [],
  "lines": [],
  "tokens": []
}
```

Lý do cần lưu raw OCR:

```text
Không phải OCR lại nếu code layout sai
Có thể debug lỗi OCR
Có thể so sánh Cloud Vision và Document AI
Có thể highlight chữ trên ảnh/PDF bằng bbox
Có thể dùng confidence để phát hiện đoạn cần review
Có thể trace ngược từ JSON final về OCR gốc
```

---

## 5. Chuẩn hóa OCR output thành schema nội bộ

Mỗi OCR engine có format khác nhau. Vì vậy nên chuẩn hóa về một schema nội bộ trước khi viết rule layout.

Ví dụ schema cho line:

```json
{
  "id": "p003_l041",
  "page": 3,
  "text": "Hình 4.4. Hình dạng của AO s và AO p",
  "bbox": [90, 515, 430, 545],
  "confidence": 0.97,
  "source": {
    "ocr_engine": "document_ai",
    "raw_type": "line"
  }
}
```

Quy ước bbox nên thống nhất ngay từ đầu:

```text
bbox = [x_min, y_min, x_max, y_max]
```

Nếu dùng normalized bbox:

```text
bbox_normalized = [x_min, y_min, x_max, y_max]
range: 0 → 1000
```

Không nên trộn nhiều chuẩn bbox trong cùng một pipeline.

---

## 6. Nguyên tắc quan trọng: tách `type` và `region`

Với sách giáo khoa, một block có hai đặc điểm khác nhau:

```text
type   = block là gì về mặt nội dung / semantic
region = block nằm ở đâu trên trang / layout role
```

Ví dụ, một box “EM CÓ BIẾT” có thể nằm ở sidebar trái, sidebar phải hoặc full-width. Vì vậy không nên để `sidebar` là semantic type duy nhất.

Nên dùng:

```json
{
  "id": "p001_b012",
  "type": "info_box",
  "region": "right_sidebar",
  "label": "EM CÓ BIẾT",
  "text": "...",
  "bbox": [500, 540, 715, 835]
}
```

Danh sách `region` khuyến nghị:

```text
main
left_sidebar
right_sidebar
full_width
header
footer
page_margin
floating
unknown
```

Lợi ích:

```text
Không bị nhầm info_box với sidebar
Dễ build reading order riêng cho main và sidebar
Dễ xuất Markdown đúng logic bài học
Dễ xử lý các trang full-width như trang ghi nhớ/tổng kết
```

---

## 7. Taxonomy block type khuyến nghị

Bản V2 dùng bộ type sau để phù hợp hơn với sách giáo khoa dạng bài học + bài tập.

### 7.1. Nhóm tiêu đề và cấu trúc bài

```text
document_title
lesson_badge
lesson_title
exercise_page_title
section_heading
subsection_heading
subsubsection_heading
```

Ví dụ:

```text
lesson_badge       → ô “Bài 4”
lesson_title       → tiêu đề bài học lớn
section_heading    → “I. ...”, “II. ...”
subsection_heading → “1. ...”, “2. ...”
exercise_page_title → “BÀI TẬP”
```

### 7.2. Nhóm nội dung học tập

```text
paragraph
definition
example
inline_example_label
numbered_point
bullet_list
learning_objective
summary_box
```

Gợi ý:

```text
main_text nên đổi thành paragraph
Các ý đánh số tròn màu xanh nên dùng numbered_point
Các đoạn định nghĩa quan trọng nên dùng definition
```

### 7.3. Nhóm hình ảnh

```text
figure
figure_image
figure_caption
subfigure_label
diagram_label
```

Dùng cho các hình có nhãn con như a), b), c), d).

### 7.4. Nhóm sidebar và box màu

```text
info_box
term_note
question_box
side_question
opening_question
colored_box
bordered_box
callout_box
```

Ví dụ:

```text
info_box         → “EM CÓ BIẾT”
term_note        → box giải thích thuật ngữ/kí hiệu
question_box     → box có icon hỏi hoặc câu hỏi màu cam
opening_question → câu hỏi mở đầu bài học
side_question    → câu hỏi bên lề
```

### 7.5. Nhóm bài tập

```text
exercise
sub_question
answer_choice
exercise_instruction
solution_hint
```

Phân biệt:

```text
Bài 1, Bài 2, Bài 3       → exercise
Ý a), b), c) trong Bài 5   → sub_question
Lựa chọn A, B, C           → answer_choice
```

### 7.6. Nhóm kỹ thuật / bỏ qua

```text
footer
page_number
watermark
page_decoration
unknown
```

---

## 8. Hậu xử lý layout bằng code

Đây là bước biến OCR thô thành JSON có cấu trúc.

Một số rule cơ bản:

```text
Dòng bắt đầu bằng “Bài 4” ở đầu trang, font lớn → lesson_badge hoặc lesson_title
Dòng tiêu đề lớn cạnh badge → lesson_title
Dòng bắt đầu bằng “I.”, “II.” → section_heading
Dòng bắt đầu bằng “1.”, “2.” → subsection_heading
Dòng bắt đầu bằng “Hình 4.” → figure_caption
Dòng bắt đầu bằng “Bài 1”, “Bài 2” trong phần BÀI TẬP → exercise
Dòng a), b), c) trong một bài tập → sub_question
Dòng A., B., C. trong câu trắc nghiệm → answer_choice
Block nằm trong khung màu xanh/lam → info_box / term_note / summary_box
Block nằm trong khung màu cam hoặc có icon hỏi → question_box / side_question
```

---

## 9. Detect layout regions, không chỉ detect columns

Với sách giáo khoa, không phải trang nào cũng là 1 cột hoặc 2 cột chuẩn. Nhiều trang có dạng:

```text
main content + sidebar phải
sidebar trái + main content
main content + nhiều box nổi bên phải
full-width box
single flow bài tập
```

Vì vậy nên detect `layout_regions` thay vì chỉ detect `columns`.

Ví dụ:

```json
{
  "page": 3,
  "layout_regions": [
    {
      "id": "p003_main",
      "role": "main",
      "bbox": [50, 40, 500, 950]
    },
    {
      "id": "p003_sidebar_right",
      "role": "right_sidebar",
      "bbox": [510, 80, 720, 920]
    }
  ]
}
```

### 9.1. Detect main region và sidebar

Dựa vào bbox của line/block:

```text
- Lấy x_min, x_max, center_x của từng line
- Bỏ qua footer, page number, watermark nếu detect được
- Tính vùng text density chính
- Tìm vùng hẹp sát mép trái/phải có nhiều text/box → sidebar
- Nếu block chiếm gần hết chiều ngang → full_width
```

Heuristic:

```python
def assign_region(block, page_width, page_height):
    x1, y1, x2, y2 = block["bbox"]
    w = x2 - x1
    h = y2 - y1
    cx = (x1 + x2) / 2

    if y1 > page_height * 0.90:
        return "footer"

    if w > page_width * 0.70:
        return "full_width"

    if x2 < page_width * 0.42:
        return "left_sidebar" if w < page_width * 0.35 else "main"

    if x1 > page_width * 0.58:
        return "right_sidebar" if w < page_width * 0.35 else "main"

    return "main"
```

Lưu ý: rule này chỉ là khởi đầu. Nên kết hợp thêm màu nền, box border và text density.

---

## 10. Reading order theo region

Đây là phần rất quan trọng vì sidebar có thể bị chèn sai vào nội dung chính nếu chỉ sort toàn bộ line theo `y`.

Nguyên tắc:

```text
main_flow: sort theo y_min rồi x_min trong region main/full_width
sidebars: sort riêng theo y_min rồi x_min
figures: sort riêng theo y_min rồi x_min
exercises: sort theo số bài hoặc y_min
footer/page_number: tách riêng hoặc bỏ qua khi xuất Markdown
```

Không nên trộn sidebar vào main flow. Nên lưu riêng:

```json
{
  "page": 3,
  "reading_order": {
    "main_flow": ["p003_b001", "p003_b002", "p003_b003"],
    "sidebars": ["p003_b010", "p003_b011"],
    "figures": ["p003_f001"]
  }
}
```

Nếu muốn liên kết sidebar với nội dung chính, nên dùng field riêng:

```json
{
  "id": "p003_b010",
  "type": "side_question",
  "region": "right_sidebar",
  "text": "...",
  "linked_to": "p003_b003"
}
```

---

## 11. Detect colored boxes và sidebar

OCR chỉ cho text + bbox thì chưa đủ để biết màu nền. Muốn detect box màu/sidebar tốt, cần dùng ảnh render của trang.

Quy trình:

```text
1. Render page thành ảnh
2. Tính màu nền trung bình của trang
3. Detect vùng có border hoặc nền màu khác trắng
4. Group các line nằm trong cùng một colored/bordered region
5. Classify box cha trước, sau đó mới classify text con
```

Heuristic:

```python
def is_colored_box(region_bg_color, page_bg_color, threshold=35):
    diff = color_distance(region_bg_color, page_bg_color)
    return diff > threshold
```

Rule sidebar:

```python
def is_sidebar_region(region, page_width, page_height):
    x1, y1, x2, y2 = region["bbox"]
    w = x2 - x1
    h = y2 - y1

    near_edge = x1 < page_width * 0.15 or x2 > page_width * 0.85
    narrow = w < page_width * 0.40
    tall_enough = h > page_height * 0.12

    return near_edge and narrow and tall_enough
```

Các box thường gặp:

```text
EM CÓ BIẾT → info_box
Box giải thích thuật ngữ/kí hiệu → term_note
Dấu hỏi / màu cam → question_box hoặc side_question
Màu xanh lá cuối bài → summary_box
Ví dụ → example hoặc inline_example_label + paragraph
Khung mục tiêu bài học → learning_objective
```

Ví dụ output:

```json
{
  "id": "p001_box009",
  "type": "info_box",
  "region": "right_sidebar",
  "label": "EM CÓ BIẾT",
  "text": "...",
  "bbox": [500, 540, 715, 835],
  "background_color": "#EAF4FF",
  "children": [
    {
      "id": "p001_b010",
      "type": "paragraph",
      "text": "...",
      "source": {
        "raw_line_ids": ["p001_l050", "p001_l051"]
      }
    }
  ]
}
```

Điểm quan trọng:

```text
colored box là block cha
text bên trong là content hoặc children của box
```

---

## 12. Detect headings

Heading nên detect bằng nhiều tín hiệu, không chỉ bằng regex.

Tín hiệu nên dùng:

```text
- Text pattern
- Line height lớn hơn body text
- Dòng ngắn
- Nằm gần đầu section hoặc đầu page
- Có khoảng trắng lớn phía trên/dưới
- Màu chữ hoặc màu nền khác
- In hoa toàn bộ hoặc gần toàn bộ
```

Pattern gợi ý:

```python
HEADING_PATTERNS = [
    r"^Bài\s+\d+[:.\s]",
    r"^Chương\s+\d+[:.\s]",
    r"^Phần\s+\d+[:.\s]",
    r"^[IVXLCDM]+\.\s+",
    r"^\d+\.\s+",
    r"^Mục\s+tiêu",
    r"^Ghi\s+nhớ",
    r"^Luyện\s+tập",
    r"^Bài\s+tập",
    r"^Thực\s+hành"
]
```

Heuristic:

```python
def is_heading(line, median_line_height):
    text = line["text"].strip()
    x1, y1, x2, y2 = line["bbox"]
    height = y2 - y1

    pattern_hit = any(re.search(p, text, re.I) for p in HEADING_PATTERNS)
    short_line = len(text) <= 90
    large_text = height >= median_line_height * 1.25
    mostly_upper = sum(c.isupper() for c in text) > max(3, len(text) * 0.5)

    return pattern_hit or (short_line and large_text) or (short_line and mostly_upper)
```

Gợi ý level:

```text
Chương 4 / BÀI 4       → level 0 hoặc 1
I. MÔ HÌNH NGUYÊN TỬ  → level 1
1. Khái niệm           → level 2
a), b), c)             → sub_question hoặc answer_choice, không mặc định là heading
```

---

## 13. Detect figure, captions và subfigures

Caption hình nên detect bằng regex. Đây là rule rất ổn định với sách giáo khoa.

```python
FIGURE_CAPTION_RE = re.compile(
    r"^\s*(Hình|Hinh)\s+(\d+)\.(\d+)(?:[.:：\-–]\s*)?(.*)$",
    re.IGNORECASE
)

def detect_figure_caption(line):
    m = FIGURE_CAPTION_RE.match(line["text"].strip())
    if not m:
        return None

    return {
        "type": "figure_caption",
        "figure_id": f"{m.group(2)}.{m.group(3)}",
        "caption_text": m.group(4).strip(),
        "bbox": line["bbox"]
    }
```

Nên hỗ trợ các biến thể:

```text
Hình 4.1
Hình 4.1:
Hình 4.1.
Hình 4.1 – Sơ đồ ...
Hinh 4.1
```

### 13.1. Link caption với figure

```text
- Caption thường nằm ngay dưới hình
- Figure thường là vùng ảnh/diagram phía trên caption
- Tìm vùng non-text gần caption, cùng region hoặc cùng x-range
- Nếu không chắc, chỉ lưu caption trước, figure_bbox để null
```

### 13.2. Detect subfigure labels

Nhiều sách giáo khoa có hình con a), b), c), d). Nên lưu `subfigures` riêng.

```json
{
  "id": "p003_fig001",
  "type": "figure",
  "figure_id": "4.4",
  "bbox": [60, 520, 480, 675],
  "subfigures": [
    {"label": "a", "bbox": [70, 540, 150, 650]},
    {"label": "b", "bbox": [170, 540, 250, 650]},
    {"label": "c", "bbox": [280, 540, 360, 650]},
    {"label": "d", "bbox": [390, 540, 470, 650]}
  ],
  "caption": {
    "id": "p003_b021",
    "type": "figure_caption",
    "text": "Hình 4.4. Hình dạng của AO s và AO p"
  }
}
```

---

## 14. Detect exercises: “Bài 1”, “Bài 2”...

Cần phân biệt:

```text
Bài 4. Mô hình nguyên tử...  → lesson_title / lesson_badge
Bài 4. Từ khái niệm...       → exercise
```

Không nên chỉ dựa vào chữ “Bài”. Phải dùng context.

Regex:

```python
EXERCISE_RE = re.compile(
    r"^\s*Bài\s+(\d+)(?:[.:：\-–]\s*)?(.*)$",
    re.IGNORECASE
)
```

Rule phân loại:

```text
Nếu đang ở section “BÀI TẬP” → exercise
Nếu xuất hiện theo chuỗi Bài 1, Bài 2, Bài 3... → exercise
Nếu dòng nằm đầu bài, font lớn, gần title chính → lesson_title hoặc lesson_badge
Nếu text sau “Bài x” là một câu hỏi dài → exercise
Nếu nằm trong phần luyện tập/thực hành/vận dụng → exercise
```

Ví dụ code:

```python
def classify_bai_line(line, context):
    text = line["text"].strip()
    m = re.match(r"^Bài\s+(\d+)", text, re.I)
    if not m:
        return None

    line_height = line["bbox"][3] - line["bbox"][1]
    median_height = context["median_line_height"]
    current_section = context.get("current_section", "").lower()
    near_top_page = line["bbox"][1] < context["page_height"] * 0.18

    if current_section in {"bài tập", "luyện tập", "thực hành", "vận dụng"}:
        return "exercise"

    if near_top_page and line_height >= median_height * 1.4:
        return "lesson_title"

    if len(text) > 80:
        return "exercise"

    return "exercise"
```

### 14.1. Detect sub_question và answer_choice

Cần phân biệt ý nhỏ trong bài tập với lựa chọn trắc nghiệm.

```text
a), b), c) trong bài tự luận → sub_question
A., B., C., D. trong câu trắc nghiệm → answer_choice
(a), (b), (c) có thể là answer_choice hoặc sub_question tùy context
```

Heuristic:

```python
def classify_list_item(line, context):
    text = line["text"].strip()

    if re.match(r"^[A-D][\.\)]\s+", text):
        return "answer_choice"

    if re.match(r"^\(?[a-d]\)?[\.\)]\s+", text):
        if context.get("current_block_type") == "exercise":
            return "sub_question"
        return "answer_choice"

    return None
```

---

## 15. Rule priority khi classify block

Với sách giáo khoa có nhiều box màu, nên group box trước khi classify từng line. Nếu classify line trước, text trong box dễ bị gắn nhãn nhầm thành paragraph.

Thứ tự khuyến nghị:

```text
1. Detect page decoration: watermark, footer, page number
2. Detect colored regions / bordered boxes
3. Group lines inside each box
4. Detect figures and captions
5. Detect headings / lesson title
6. Detect exercises / questions / answer choices
7. Detect definition / example / numbered points / bullet lists
8. Detect paragraphs
9. Build reading order by region
```

Ví dụ classifier:

```python
def classify_line(line, context):
    text = line["text"].strip()

    if is_footer_or_page_number(line, context):
        return "footer"

    if detect_figure_caption(line):
        return "figure_caption"

    bai_type = classify_bai_line(line, context)
    if bai_type:
        return bai_type

    list_item_type = classify_list_item(line, context)
    if list_item_type:
        return list_item_type

    if is_heading(line, context["median_line_height"]):
        return "heading"

    if line.get("inside_colored_box"):
        label = context.get("box_label", "").lower()
        if "em có biết" in label:
            return "info_box_text"
        if context.get("has_question_icon"):
            return "question_box_text"
        return "colored_box_text"

    if looks_like_definition(line, context):
        return "definition"

    if looks_like_numbered_point(line, context):
        return "numbered_point"

    return "paragraph"
```

---

## 16. Tách nội dung chính và nội dung phụ

Với sách giáo khoa, không nên gom tất cả thành một chuỗi text. Nên tách thành các nhóm riêng để giữ logic bài học.

Cấu trúc gợi ý:

```json
{
  "main_flow": [],
  "sidebars": [],
  "figures": [],
  "questions": [],
  "exercises": [],
  "footers": []
}
```

Ví dụ:

```json
{
  "page": 3,
  "main_flow": [
    {
      "type": "section_heading",
      "text": "II. ORBITAL NGUYÊN TỬ"
    },
    {
      "type": "subsection_heading",
      "text": "1. Khái niệm"
    },
    {
      "type": "definition",
      "text": "..."
    }
  ],
  "sidebars": [
    {
      "type": "side_question",
      "region": "right_sidebar",
      "text": "..."
    }
  ],
  "figures": [
    {
      "figure_id": "4.4",
      "caption": "Hình dạng của AO s và AO p"
    }
  ]
}
```

---

## 17. Schema JSON final nên dùng

Mỗi block nên có `id` để trace và debug.

```json
{
  "document_id": "hoa_hoc_10_bai_4",
  "source_file": "input.pdf",
  "lesson_title": "Mô hình nguyên tử và orbital nguyên tử",
  "ocr_engine": "document_ai",
  "bbox_type": "pixel",
  "pages": [
    {
      "page": 3,
      "width": 768,
      "height": 1024,
      "layout": {
        "regions": [
          {
            "id": "p003_main",
            "role": "main",
            "bbox": [50, 40, 500, 950]
          },
          {
            "id": "p003_right_sidebar",
            "role": "right_sidebar",
            "bbox": [510, 80, 720, 920]
          }
        ]
      },
      "blocks": [
        {
          "id": "p003_b001",
          "type": "section_heading",
          "region": "main",
          "level": 1,
          "text": "II. ORBITAL NGUYÊN TỬ",
          "raw_text": "II. ORBITAL NGUYÊN TỬ",
          "bbox": [60, 180, 300, 210],
          "reading_order": 1,
          "confidence": 0.96,
          "source": {
            "raw_line_ids": ["p003_l001"],
            "ocr_engine": "document_ai"
          }
        }
      ],
      "reading_order": {
        "main_flow": ["p003_b001", "p003_b002"],
        "sidebars": ["p003_b010"],
        "figures": ["p003_fig001"]
      }
    }
  ]
}
```

Các field nên có:

```text
id             ID duy nhất của block
page           số trang
text           nội dung OCR sau normalize nhẹ
raw_text       nội dung OCR gốc nếu cần
bbox           bbox pixel hoặc normalized
bbox_type      pixel / normalized_1000
type           loại block semantic
region         vùng layout: main, left_sidebar, right_sidebar, full_width...
level          cấp heading nếu có
reading_order  thứ tự đọc trong nhóm
confidence     confidence tổng hợp
source         trace về OCR gốc
linked_to      liên kết với block khác nếu có
children       block con nếu đây là colored box / figure / exercise
```

---

## 18. Traceability: map final JSON về raw OCR

Đây là phần rất nên có khi làm production.

Mỗi block sau xử lý nên biết nó được tạo từ line/token nào của OCR gốc:

```json
{
  "id": "p003_b021",
  "type": "figure_caption",
  "region": "main",
  "text": "Hình 4.4. Hình dạng của AO s và AO p",
  "bbox": [90, 690, 460, 725],
  "source": {
    "ocr_engine": "document_ai",
    "raw_line_ids": ["p003_l041"],
    "raw_token_ids": ["p003_t301", "p003_t302", "p003_t303"],
    "confidence": 0.97
  }
}
```

Lợi ích:

```text
Debug được lỗi classify
Highlight được block trên ảnh/PDF
So sánh output trước/sau khi Gemini normalize
Cho phép reviewer sửa block nhưng vẫn giữ nguồn gốc
Không mất dữ liệu OCR gốc
```

---

## 19. Dùng Gemini sau cùng, không dùng để OCR hình học chính

Gemini là bước tùy chọn, không bắt buộc.

Không cần Gemini nếu mục tiêu chỉ là:

```text
trích xuất full text
lưu JSON
search
hiển thị lại nội dung
highlight theo bbox
```

Nên dùng Gemini nếu muốn:

```text
sửa lỗi OCR nhẹ
chuẩn hóa JSON schema
gắn nhãn semantic: definition, example, question, exercise
gộp/tách paragraph hợp lý
tạo Markdown học liệu
tạo glossary / flashcard / câu hỏi học tập
kiểm tra block type bất thường
```

Lưu ý quan trọng:

```text
Gemini có thể hiểu layout tốt, nhưng bbox thường chỉ nên xem là approximate.
Nếu cần crop/highlight chính xác, dùng bbox từ Document AI / Cloud Vision.
```

Prompt nên giới hạn rõ:

```text
Bạn chỉ normalize JSON.
Không thêm kiến thức ngoài.
Không chép lại toàn bộ nội dung dài.
Không paraphrase nếu không cần.
Giữ nguyên page, bbox, block id, source id và thứ tự block.
Không thay đổi bbox.
Nếu không chắc type, đặt type = "unknown".
Output JSON hợp lệ.
```

Ví dụ prompt:

```text
Bạn là bộ chuẩn hóa JSON OCR cho sách giáo khoa tiếng Việt.
Input là danh sách block đã có text, bbox, page, id, type dự đoán, region dự đoán.
Nhiệm vụ:
1. Sửa lỗi OCR nhẹ nếu rất rõ ràng.
2. Chuẩn hóa type theo schema cho trước.
3. Không thêm kiến thức ngoài tài liệu.
4. Không đổi bbox, page, id, source.
5. Không gộp block nếu việc gộp làm mất trace raw_line_ids.
6. Nếu region/type không chắc, giữ nguyên hoặc đặt unknown.
7. Trả về JSON hợp lệ.
```

---

## 20. Xuất Markdown

Sau khi có JSON final, có thể xuất Markdown để đọc hoặc dùng làm học liệu.

Nguyên tắc:

```text
- main_flow xuất theo reading_order
- sidebar xuất thành blockquote hoặc callout
- figure caption giữ nguyên “Hình x.y”
- exercise xuất thành danh sách riêng
- footer, watermark, page number thường bỏ qua
- definition có thể xuất thành callout riêng
- summary_box xuất thành callout “Ghi nhớ” hoặc “Tóm tắt”
```

Ví dụ Markdown:

```markdown
# Bài 4. Mô hình nguyên tử và orbital nguyên tử

> **Mục tiêu**
> - ...

## I. Mô hình nguyên tử

### 1. Mô hình Rutherford – Bohr

Nội dung chính...

![Hình 4.1](figures/page_001_fig_001.png)

**Hình 4.1.** Hai mô hình nguyên tử của helium

> **Em có biết**
> Nội dung sidebar...

> **Câu hỏi**
> Nội dung câu hỏi bên lề...

## Bài tập

### Bài 1

Nội dung bài 1...

- a) ...
- b) ...
- c) ...
```

---

## 21. Human review UI

Nên có giao diện kiểm tra thủ công cho các block rủi ro.

Các block nên đưa vào review:

```text
confidence thấp
bbox quá nhỏ hoặc quá lớn
text quá ngắn nhưng được gắn heading
sidebar bị lẫn vào main_flow
caption không link được với figure
exercise không có số thứ tự
sub_question bị nhầm với answer_choice
box màu không có label rõ ràng
block type = unknown
Gemini thay đổi text quá nhiều so với raw_text
```

Thông tin UI nên hiển thị:

```text
ảnh page gốc
bbox highlight
text OCR gốc
text sau normalize
block type
region
confidence
raw_line_ids
nút sửa type / sửa region / sửa text / merge / split / bỏ qua
```

---

## 22. Pipeline khuyến nghị

```text
1. Nhận PDF
2. Render từng trang thành ảnh 300 DPI
3. Gửi ảnh/PDF vào Document AI OCR
4. Lưu raw OCR JSON đầy đủ
5. Chuẩn hóa OCR output thành format nội bộ
6. Tính thống kê trang:
   - median line height
   - text density
   - page margins
   - possible layout regions
7. Detect geometry/layout:
   - main region
   - left/right sidebar
   - full_width regions
   - colored boxes / bordered boxes
   - figures / diagrams
8. Group box/figure trước khi classify line
9. Rule-based semantic labeling:
   - heading
   - paragraph
   - definition
   - example
   - numbered_point
   - caption
   - question
   - exercise
   - summary
10. Build reading order:
   - main_flow riêng
   - sidebars riêng
   - figures riêng
   - exercises riêng
11. Xuất structured JSON có traceability
12. Optional: Gemini normalize schema và kiểm tra semantic
13. Xuất Markdown nếu cần
14. Lưu DB / Elasticsearch / vector database
15. Tạo giao diện kiểm tra thủ công cho block confidence thấp
```

---

## 23. Checklist kiểm thử với một bài sách giáo khoa

Khi test với một bài cụ thể, cần kiểm tra:

```text
[ ] Lesson badge và lesson title được tách đúng
[ ] Learning objective không bị trộn vào paragraph chính
[ ] Main content không bị lẫn sidebar
[ ] Info box / question box / summary box được group thành box cha
[ ] Caption “Hình x.y” được nhận đúng
[ ] Figure được link đúng với caption gần nhất
[ ] Subfigure a), b), c), d) được lưu nếu detect được
[ ] Section heading và subsection heading đúng level
[ ] Numbered points không bị gộp sai thành paragraph thường
[ ] Definition được đánh dấu nếu cần cho học liệu
[ ] Trang BÀI TẬP nhận exercise_page_title
[ ] Bài 1, Bài 2... nhận type exercise
[ ] Ý a), b), c) trong bài tập nhận sub_question
[ ] Lựa chọn A, B, C nhận answer_choice
[ ] Footer, page number, watermark không nằm trong main_flow
[ ] JSON final trace được về raw_line_ids
[ ] Markdown xuất ra đọc đúng thứ tự bài học
```

---

## 24. Kết luận

Bạn cần làm 5 phần chính:

```text
OCR tốt
→ giữ bbox/layout/confidence
→ rule-based layout parser có region + type riêng
→ structured JSON có traceability
→ optional Gemini làm sạch và chuẩn hóa
```

Với PDF sách giáo khoa scan, phần quan trọng nhất là **không lấy plain text đơn thuần**. Hãy giữ `bbox`, `confidence`, `page`, `block id`, `region`, `source raw_line_ids`, rồi dùng code để tách nội dung chính, hình, chú thích, sidebar, box màu và bài tập.

Cấu trúc đúng nên là:

```text
raw OCR không mất dữ liệu
layout_regions để hiểu bố cục
semantic type để hiểu nội dung
structured JSON dễ debug
Markdown dễ đọc
Gemini chỉ hỗ trợ normalize, không thay thế bbox OCR
```
