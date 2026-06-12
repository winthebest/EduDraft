"""Mock fallback cho từng call LLM (mục 6.5, 10).

Dùng khi: chưa có API key, hoặc call lỗi sau khi retry. Mock sinh theo lesson
context để output vẫn liên quan và đủ cấu trúc cho checklist + demo.
"""
from __future__ import annotations

from typing import Any

_DEF_OBJECTIVES = [
    "Học sinh nêu được khái niệm trọng tâm của bài học.",
    "Học sinh vận dụng kiến thức vào ví dụ và bài tập cơ bản.",
    "Học sinh rèn kĩ năng quan sát và làm việc nhóm an toàn.",
]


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


def mock_core(ctx: dict[str, Any]) -> dict[str, Any]:
    topic = ctx.get("unit_topic") or ctx.get("title") or "bài học Hóa học"
    objectives = ctx.get("objectives") or _DEF_OBJECTIVES
    key_concepts = ctx.get("key_concepts") or ["Khái niệm trọng tâm", "Ví dụ minh họa"]
    has_exp = _has_experiment(ctx)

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
        "procedure": [
            {
                "phase": "Khởi động (Warm-up)",
                "duration_minutes": 5,
                "teacher_activity": f"Đặt câu hỏi gợi mở liên quan đến {topic}.",
                "student_activity": "Trả lời, nêu hiểu biết ban đầu.",
            },
            {
                "phase": "Hình thành kiến thức",
                "duration_minutes": 15,
                "teacher_activity": "Trình bày khái niệm trọng tâm, ví dụ minh họa.",
                "student_activity": "Ghi chép, trả lời câu hỏi dẫn dắt.",
            },
            {
                "phase": "Luyện tập",
                "duration_minutes": 12,
                "teacher_activity": "Giao bài tập theo nhóm, quan sát và hỗ trợ.",
                "student_activity": "Làm bài tập, thảo luận nhóm.",
            },
            {
                "phase": "Vận dụng",
                "duration_minutes": 8,
                "teacher_activity": "Đưa tình huống thực tế để học sinh vận dụng.",
                "student_activity": "Giải quyết tình huống, trình bày.",
            },
            {
                "phase": "Tổng kết",
                "duration_minutes": 5,
                "teacher_activity": "Chốt kiến thức, giao bài về nhà.",
                "student_activity": "Hệ thống lại nội dung, ghi nhiệm vụ.",
            },
        ],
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
