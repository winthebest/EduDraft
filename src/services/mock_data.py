"""Mock fallback cho từng call LLM (mục 6.5, 10).

Dùng khi: chưa có API key, hoặc call lỗi sau khi retry. Mock sinh theo lesson
context để output vẫn liên quan và đủ cấu trúc cho checklist + demo.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.models.schemas import LessonTemplate

_DEF_OBJECTIVES = [
    "Học sinh nêu được khái niệm trọng tâm của bài học.",
    "Học sinh vận dụng kiến thức vào ví dụ và bài tập cơ bản.",
    "Học sinh rèn kĩ năng quan sát và làm việc nhóm an toàn.",
]

# Hoạt động CV 5512 mặc định khi template không cung cấp section_schema.
_DEFAULT_ACTIVITIES = [
    {"key": "hoat_dong_1_mo_dau", "label": "Hoạt động 1: Mở đầu"},
    {"key": "hoat_dong_2_hinh_thanh_kien_thuc", "label": "Hoạt động 2: Hình thành kiến thức mới"},
    {"key": "hoat_dong_3_luyen_tap", "label": "Hoạt động 3: Luyện tập"},
    {"key": "hoat_dong_4_van_dung", "label": "Hoạt động 4: Vận dụng"},
]


def _split_durations(total: int, n: int) -> list[int]:
    """Chia ``total`` phút cho ``n`` hoạt động sao cho tổng đúng bằng total."""
    if n <= 0:
        return []
    base = total // n
    out = [base] * n
    out[0] += total - base * n  # dồn phần dư vào hoạt động đầu
    return out


def _has_experiment(ctx: dict[str, Any]) -> bool:
    text = " ".join(
        [
            ctx.get("lesson_type", ""),
            ctx.get("unit_topic", ""),
            " ".join(ctx.get("key_concepts", [])),
            " ".join(ctx.get("objectives", [])),
        ]
    ).lower()
    keywords = ("thí nghiệm", "thuc_hanh", "thực hành", "phản ứng", "hóa chất", "quan sát")
    return any(k in text for k in keywords)


def _mock_activity(label: str, topic: str, minutes: int) -> dict[str, Any]:
    """1 hoạt động CV 5512 mock với đủ 4 mục a/b/c/d."""
    return {
        "phase": label,
        "duration_minutes": minutes,
        "muc_tieu": f"Giúp học sinh tiếp cận và xử lí nội dung về {topic} ở bước này.",
        "noi_dung": f"Học sinh thực hiện nhiệm vụ học tập liên quan đến {topic}.",
        "san_pham": "Câu trả lời / kết quả nhiệm vụ học sinh hoàn thành.",
        "to_chuc_thuc_hien": (
            "GV giao nhiệm vụ → HS thực hiện → báo cáo, thảo luận → GV nhận xét, kết luận."
        ),
    }


def mock_core(
    ctx: dict[str, Any], template: LessonTemplate | None = None
) -> dict[str, Any]:
    from src.services.templates import get_template

    template = template or get_template(ctx.get("template_id"))
    topic = ctx.get("unit_topic") or ctx.get("title") or "bài học Hóa học"
    objectives_input = ctx.get("objectives") or _DEF_OBJECTIVES
    key_concepts = ctx.get("key_concepts") or ["Khái niệm trọng tâm", "Ví dụ minh họa"]
    has_exp = _has_experiment(ctx)

    schema = template.section_schema or {}
    activities = (schema.get("tien_trinh") or {}).get("activities") or _DEFAULT_ACTIVITIES
    target = int(ctx.get("duration_minutes") or 45)
    durations = _split_durations(target, len(activities))
    procedure = [
        _mock_activity(a.get("label", a.get("key", f"Hoạt động {i + 1}")), topic, durations[i])
        for i, a in enumerate(activities)
    ]
    objectives = {
        "kien_thuc": list(objectives_input),
        "nang_luc": [
            "Phát triển năng lực tự học và giải quyết vấn đề.",
            "Rèn năng lực giao tiếp, hợp tác khi làm việc nhóm.",
        ],
        "pham_chat": [
            "Trung thực, cẩn thận khi quan sát và ghi kết quả.",
            "Có ý thức an toàn và trách nhiệm trong học tập.",
        ],
    }

    safety_notes = (
        [
            "Đeo kính bảo hộ và găng tay khi làm việc với hóa chất.",
            "Chỉ dùng lượng nhỏ dung dịch loãng theo hướng dẫn của giáo viên.",
            "Nếu hóa chất dây vào da/mắt, rửa ngay bằng nhiều nước sạch và báo giáo viên.",
        ]
        if has_exp
        else []
    )
    chemical_equations = (
        ["NaOH + HCl → NaCl + H₂O"] if has_exp else []
    )

    return {
        "lesson_overview": (
            f"Bài học về {topic} giúp học sinh hình thành kiến thức trọng tâm, "
            "luyện tập qua ví dụ và vận dụng vào tình huống thực tế. "
            "(Bản nháp do AI tạo — giáo viên cần kiểm tra chuyên môn và an toàn trước khi dùng.)"
        ),
        "objectives": objectives,
        "key_concepts": key_concepts,
        "chemical_equations": chemical_equations,
        "procedure": procedure,
        "materials": ctx.get("available_materials")
        or ["Sách giáo khoa", "Bảng, phấn/bút", "Phiếu học tập"],
        "safety_notes": safety_notes,
        "differentiation": {
            "basic": "Hoàn thành bài tập theo mẫu có gợi ý từng bước.",
            "standard": "Tự làm bài tập và giải thích cách làm.",
            "advanced": "Mở rộng, đề xuất ví dụ hoặc cách kiểm chứng khác.",
        },
    }


def mock_materials(ctx: dict[str, Any], core: dict[str, Any] | None = None) -> dict[str, Any]:
    topic = ctx.get("unit_topic") or ctx.get("title") or "bài học"
    return {
        "worksheet": [
            {
                "section": "Phiếu học tập",
                "instructions": "Hoàn thành các yêu cầu sau vào phiếu.",
                "items": [
                    f"Nêu khái niệm trọng tâm của {topic}.",
                    "Cho 2 ví dụ minh họa.",
                    "Hoàn thành bảng phân loại/so sánh theo mẫu.",
                ],
            },
            {
                "section": "Câu hỏi củng cố",
                "instructions": "Trả lời ngắn gọn.",
                "items": [
                    "Kiến thức nào quan trọng nhất trong bài?",
                    "Liên hệ một ứng dụng thực tế.",
                ],
            },
        ],
        "slide_outline": [
            f"Slide 1: Tên bài — {topic}",
            "Slide 2: Mục tiêu bài học",
            "Slide 3: Khái niệm trọng tâm",
            "Slide 4: Ví dụ minh họa",
            "Slide 5: Luyện tập",
            "Slide 6: Vận dụng & tổng kết",
        ],
        "homework": (
            f"Ôn lại nội dung {topic}; hoàn thành phiếu học tập và làm bài tập trong SGK."
        ),
    }


def mock_quiz(ctx: dict[str, Any], core: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "quiz": [
            {
                "id": 1,
                "question": "Khái niệm trọng tâm của bài học là gì?",
                "options": ["A. Đáp án A", "B. Đáp án B", "C. Đáp án C", "D. Đáp án D"],
                "type": "multiple_choice",
            },
            {
                "id": 2,
                "question": "Ví dụ nào sau đây minh họa đúng nội dung bài học?",
                "options": ["A. Ví dụ A", "B. Ví dụ B", "C. Ví dụ C", "D. Ví dụ D"],
                "type": "multiple_choice",
            },
            {
                "id": 3,
                "question": "Phát biểu nào sau đây là đúng?",
                "options": ["A.", "B.", "C.", "D."],
                "type": "multiple_choice",
            },
            {
                "id": 4,
                "question": "Trường hợp nào cần lưu ý về an toàn?",
                "options": ["A.", "B.", "C.", "D."],
                "type": "multiple_choice",
            },
            {
                "id": 5,
                "question": "Vận dụng kiến thức để giải tình huống sau...",
                "options": ["A.", "B.", "C.", "D."],
                "type": "multiple_choice",
            },
        ],
        "answer_key": [
            {"id": 1, "answer": "A", "explanation": "Giải thích ngắn cho câu 1."},
            {"id": 2, "answer": "B", "explanation": "Giải thích ngắn cho câu 2."},
            {"id": 3, "answer": "C", "explanation": "Giải thích ngắn cho câu 3."},
            {"id": 4, "answer": "B", "explanation": "Giải thích ngắn cho câu 4."},
            {"id": 5, "answer": "D", "explanation": "Giải thích ngắn cho câu 5."},
        ],
    }
