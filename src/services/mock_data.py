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
    # `or ""` chứ không phải .get(k, "") vì key có thể tồn tại với giá trị None.
    text = " ".join(
        [
            ctx.get("lesson_type") or "",
            ctx.get("unit_topic") or "",
            " ".join(ctx.get("key_concepts") or []),
            " ".join(ctx.get("objectives") or []),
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
            "Bước 1: Chuyển giao nhiệm vụ — GV giao nhiệm vụ học tập.\n"
            "Bước 2: Thực hiện nhiệm vụ — HS thực hiện, GV quan sát và hỗ trợ.\n"
            "Bước 3: Báo cáo, thảo luận — HS trình bày, nhóm khác nhận xét, bổ sung.\n"
            "Bước 4: Kết luận, đánh giá — GV nhận xét, chuẩn kiến thức."
        ),
    }


def mock_core(ctx: dict[str, Any], template: LessonTemplate | None = None) -> dict[str, Any]:
    """Lõi giáo án GIẢ (fallback khi không có LLM) — bám khung template để chạy được luồng."""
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
    procedure = []
    for i, a in enumerate(activities):
        label = a.get("label", a.get("key", f"Hoạt động {i + 1}"))
        step = _mock_activity(label, topic, durations[i])
        low = label.lower()
        if "hình thành" in low or "luyện tập" in low:
            step["phieu_hoc_tap"] = [
                f"Trình bày khái niệm trọng tâm của {topic}.",
                f"Hoàn thành bài tập vận dụng liên quan đến {topic}.",
            ]
        if "luyện tập" in low:
            step["phan_cap"] = {
                "ho_tro": f"Câu hỏi cơ bản về {topic}, có gợi ý từ khóa hoặc bảng điền khuyết theo mẫu.",
                "dat_yeu_cau": f"Bài tập chuẩn về {topic} mà phần lớn học sinh cần hoàn thành.",
                "mo_rong": f"Yêu cầu giải thích sâu, liên hệ thực tế hoặc xử lý tình huống mới liên quan {topic}.",
            }
        procedure.append(step)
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
    chemical_equations = ["NaOH + HCl → NaCl + H₂O"] if has_exp else []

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
        "materials": ctx.get("available_materials") or ["Sách giáo khoa", "Bảng, phấn/bút", "Phiếu học tập"],
        "safety_notes": safety_notes,
        "differentiation": {
            "basic": "Hoàn thành bài tập theo mẫu có gợi ý từng bước.",
            "standard": "Tự làm bài tập và giải thích cách làm.",
            "advanced": "Mở rộng, đề xuất ví dụ hoặc cách kiểm chứng khác.",
        },
    }


def mock_skeleton(ctx: dict[str, Any], template: LessonTemplate | None = None) -> dict[str, Any]:
    """Khung mock (Bước 2): lấy mock_core rồi lược bỏ phần chi tiết của học liệu —
    bỏ to_chuc_thuc_hien & phieu_hoc_tap khỏi mỗi hoạt động, gán phase_id."""
    core = mock_core(ctx, template)
    procedure = []
    for i, step in enumerate(core.get("procedure") or []):
        procedure.append(
            {
                "phase_id": f"hd{i + 1}",
                "phase": step.get("phase", ""),
                "duration_minutes": step.get("duration_minutes", 0),
                "muc_tieu": step.get("muc_tieu", ""),
                "noi_dung": step.get("noi_dung", ""),
                "san_pham": step.get("san_pham", ""),
            }
        )
    return {
        "lesson_overview": core.get("lesson_overview", ""),
        "objectives": core.get("objectives", {}),
        "key_concepts": core.get("key_concepts", []),
        "chemical_equations": core.get("chemical_equations", []),
        "procedure": procedure,
        "materials": core.get("materials", []),
    }


# Bước 3 (flow): đề xuất loại học liệu theo "vai trò" hoạt động (suy từ tên hoạt động).
_PROPOSAL_BY_ROLE = {
    "khoi_dong": [
        ("image", "Hình ảnh tình huống", "Gợi mở vấn đề, tạo hứng thú vào bài.", 2),
        ("cau_hoi", "Bộ câu hỏi khởi động", "Khai thác hiểu biết ban đầu của học sinh.", 3),
    ],
    "hinh_thanh": [
        ("video", "Video minh họa", "Trực quan hóa khái niệm/hiện tượng trọng tâm.", 2),
        ("phieu_hoc_tap", "Phiếu học tập nhóm", "Học sinh xác định và sắp xếp kiến thức.", 8),
        ("so_do", "Sơ đồ chưa hoàn chỉnh", "Học sinh điền để chốt kiến thức.", 3),
    ],
    "luyen_tap": [
        ("quiz", "Câu hỏi trắc nghiệm", "Củng cố nhanh kiến thức vừa học.", 5),
        ("tro_choi", "Trò chơi củng cố", "Ôn tập qua hoạt động vui.", 4),
    ],
    "van_dung": [
        ("tinh_huong", "Tình huống vận dụng", "Liên hệ kiến thức với thực tế.", 5),
        ("bang_kiem", "Bảng kiểm đánh giá", "Đánh giá sản phẩm nhóm theo tiêu chí.", 2),
    ],
}


def _phase_role(phase: str) -> str:
    low = (phase or "").lower()
    if any(k in low for k in ("khởi động", "mở đầu", "mở bài", "xác định vấn đề")):
        return "khoi_dong"
    if "hình thành" in low or "kiến thức" in low:
        return "hinh_thanh"
    if "luyện tập" in low:
        return "luyen_tap"
    if "vận dụng" in low:
        return "van_dung"
    return "hinh_thanh"


def mock_proposals(ctx: dict[str, Any], skeleton: dict[str, Any] | None = None) -> dict[str, list[dict[str, Any]]]:
    """Đề xuất học liệu mock theo vai trò từng hoạt động (id gán ở generator)."""
    procedure = (skeleton or {}).get("procedure") or []
    out: dict[str, list[dict[str, Any]]] = {}
    for i, step in enumerate(procedure):
        phase_id = step.get("phase_id") or f"hd{i + 1}"
        role = _phase_role(step.get("phase", ""))
        out[phase_id] = [
            {"type": t, "label": label, "purpose": purpose, "duration_minutes": mins}
            for (t, label, purpose, mins) in _PROPOSAL_BY_ROLE[role]
        ]
    return out


def mock_material(material_type: str, ctx: dict[str, Any], activity: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bước 6 (flow): nội dung học liệu mock theo loại (bản HS + bản GV)."""
    topic = ctx.get("unit_topic") or ctx.get("title") or "bài học"
    samples: dict[str, dict[str, Any]] = {
        "image": {
            "student_view": {
                "description": f"Hình ảnh minh họa tình huống liên quan đến {topic}.",
                "questions": [
                    f"Em quan sát thấy gì liên quan đến {topic}?",
                    "Theo em điều đó xảy ra như thế nào?",
                ],
            },
            "teacher_view": {
                "instructions": [
                    "Chiếu hình khoảng 30 giây, chưa giải thích.",
                    "Mời 2-3 HS nêu dự đoán, ghi nhận lên bảng.",
                    "Dẫn vào câu hỏi trọng tâm của bài.",
                ]
            },
        },
        "video": {
            "student_view": {
                "before": [f"Trước khi xem: dự đoán điều gì xảy ra với {topic}?"],
                "during": ["Khi xem: ghi lại 3 ý chính."],
                "after": ["Sau khi xem: nêu kết luận của em."],
            },
            "teacher_view": {
                "offline_plan": ["Dùng 3 hình ảnh liên tiếp thay video khi mất mạng."],
                "note": "Tải video trước hoặc chuẩn bị ảnh dự phòng.",
            },
        },
        "phieu_hoc_tap": {
            "student_view": {
                "tasks": [
                    f"Nhiệm vụ 1: Trình bày khái niệm trọng tâm của {topic}.",
                    f"Nhiệm vụ 2: Hoàn thành bài tập vận dụng về {topic}.",
                ]
            },
            "teacher_view": {
                "answers": ["Đáp án nhiệm vụ 1: …", "Đáp án nhiệm vụ 2: …"],
                "instructions": ["Chia nhóm 4, phát phiếu, mời 1 nhóm trình bày."],
                "differentiation": "HS yếu có gợi ý từ khóa; HS giỏi giải thích thêm.",
            },
        },
        "so_do": {
            "student_view": {
                "description": f"Sơ đồ về {topic} còn thiếu một số ô.",
                "blanks": ["Ô 1", "Ô 2", "Ô 3"],
            },
            "teacher_view": {"answers": ["Ô 1: …", "Ô 2: …", "Ô 3: …"]},
        },
        "cau_hoi": {
            "student_view": {
                "questions": [
                    f"Câu 1: Nêu một đặc điểm của {topic}.",
                    f"Câu 2: Cho một ví dụ về {topic}.",
                ]
            },
            "teacher_view": {"answers": ["Gợi ý trả lời câu 1: …", "Gợi ý trả lời câu 2: …"]},
        },
        "tinh_huong": {
            "student_view": {
                "situation": f"Một tình huống thực tế liên quan đến {topic}.",
                "product": "Bảng gồm: vấn đề, hậu quả, giải pháp.",
            },
            "teacher_view": {
                "checklist": [
                    "Xác định đúng vấn đề",
                    "Nêu được ít nhất một hậu quả",
                    "Đề xuất được hai giải pháp phù hợp",
                ],
                "guidance": "Chấm theo mức đạt/chưa đạt từng tiêu chí.",
            },
        },
        "bang_kiem": {
            "student_view": {"criteria": ["Em đã nêu đúng vấn đề", "Em đã đề xuất giải pháp"]},
            "teacher_view": {
                "criteria": [
                    {"tieu_chi": "Xác định đúng vấn đề"},
                    {"tieu_chi": "Trình bày rõ ràng"},
                ],
                "note": "Dùng đánh giá sản phẩm nhóm.",
            },
        },
        "tro_choi": {
            "student_view": {
                "rules": ["Chia 2 đội, trả lời nhanh để ghi điểm."],
                "content": [f"Thẻ 1: câu hỏi về {topic}.", "Thẻ 2: câu hỏi củng cố."],
            },
            "teacher_view": {
                "setup": ["Chuẩn bị bộ thẻ câu hỏi."],
                "answers": ["Đáp án thẻ 1: …", "Đáp án thẻ 2: …"],
            },
        },
    }
    if material_type == "quiz":
        q = mock_quiz(ctx)
        return {
            "student_view": {
                "quiz": [{"id": x["id"], "question": x["question"], "options": x["options"]} for x in q["quiz"]]
            },
            "teacher_view": {"answer_key": q["answer_key"]},
        }
    return samples.get(material_type, samples["phieu_hoc_tap"])


def mock_materials(ctx: dict[str, Any], core: dict[str, Any] | None = None) -> dict[str, Any]:
    """Học liệu GIẢ (slide outline + BTVN) cho fallback không-LLM."""
    # Phiếu học tập KHÔNG ở đây nữa — nằm trong procedure (hướng A). Chỉ còn slide + BTVN.
    topic = ctx.get("unit_topic") or ctx.get("title") or "bài học"
    return {
        "slide_outline": [
            f"Slide 1: Tên bài — {topic}",
            "Slide 2: Mục tiêu bài học",
            "Slide 3: Khái niệm trọng tâm",
            "Slide 4: Ví dụ minh họa",
            "Slide 5: Luyện tập",
            "Slide 6: Vận dụng & tổng kết",
        ],
        "homework": (f"Ôn lại nội dung {topic}; hoàn thành phiếu học tập và làm bài tập trong SGK."),
    }


def mock_quiz(ctx: dict[str, Any], core: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bộ câu hỏi trắc nghiệm GIẢ cho fallback không-LLM."""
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
