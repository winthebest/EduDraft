"""Quality checklist rule-based cho môn Hóa (mục 6.6).

13 tiêu chí pass/warn/fail + evidence + gợi ý sửa. Tiêu chí thời lượng tính
tự động từ duration_minutes của procedure. Mỗi item gắn `group` (core/materials/
quiz) để graph biết regenerate nhóm nào khi còn fail sửa được.
"""

from __future__ import annotations

from typing import Any

from src.services.rich_text import plain

# Map key tiêu chí -> nhóm module có thể regenerate (mục 10 / ADR-002)
ITEM_GROUP: dict[str, str] = {
    "objectives": "core",
    "warmup": "core",
    "key_concepts": "core",
    "equations": "core",
    "main_activities": "core",
    "teacher_student": "core",
    "experiment": "core",
    "safety": "core",
    "assessment": "quiz",
    "answer_key": "quiz",
    "differentiation": "core",
    "homework": "materials",
    "duration": "core",
}

_EXP_KEYWORDS = ("thí nghiệm", "thực hành", "phản ứng", "hóa chất", "quan sát", "thuc_hanh")


def lesson_needs_experiment(context: dict[str, Any], draft: dict[str, Any]) -> bool:
    """Đoán bài có cần thí nghiệm/thực hành không (theo từ khóa context + dấu hiệu trong draft)."""
    # Dùng `or ""` chứ KHÔNG phải .get(k, "") vì key có thể tồn tại với giá trị
    # None (vd unit_topic=None từ _build_context) -> .get trả None -> join nổ.
    blob = " ".join(
        [
            context.get("lesson_type") or "",
            context.get("unit_topic") or "",
            " ".join(context.get("key_concepts") or []),
            " ".join(context.get("objectives") or []),
        ]
    ).lower()
    if any(k in blob for k in _EXP_KEYWORDS):
        return True
    # Draft đã có thí nghiệm/an toàn -> coi như bài có thực hành
    return bool(draft.get("safety_notes")) or bool(draft.get("chemical_equations"))


def _item(
    key: str, label: str, status: str, explanation: str, evidence: str = "", suggestion: str = ""
) -> dict[str, str]:
    return {
        "key": key,
        "label": label,
        "status": status,
        "explanation": explanation,
        "evidence": evidence,
        "suggestion": suggestion,
    }


def _short(text: str, n: int = 120) -> str:
    text = " ".join(str(text).split())
    return text[:n] + ("…" if len(text) > n else "")


def objectives_list(draft: dict[str, Any]) -> list[str]:
    """Gộp mục tiêu thành 1 list, chấp nhận cả shape mới (dict 3 phần) lẫn cũ (list)."""
    objs = draft.get("objectives")
    # Mục tiêu giờ có thể là rich text (RTE) -> strip HTML để kiểm độ dài/nội dung không dính thẻ.
    if isinstance(objs, dict):
        return [plain(x) for key in ("kien_thuc", "nang_luc", "pham_chat") for x in (objs.get(key) or [])]
    return [plain(x) for x in (objs or [])]


def total_duration(draft: dict[str, Any]) -> int:
    """Tổng thời lượng (phút) cộng dồn các bước trong procedure."""
    return sum(int(s.get("duration_minutes") or 0) for s in draft.get("procedure", []))


def run_checklist(draft: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    """Chạy toàn bộ kiểm tra tất định trên draft -> danh sách item pass/fail/warn (mục 6)."""
    items: list[dict[str, Any]] = []
    needs_exp = lesson_needs_experiment(context, draft)
    procedure = draft.get("procedure", []) or []

    # 1. Objectives
    objs = objectives_list(draft)
    items.append(
        _item(
            "objectives",
            "Có lesson objectives",
            "pass" if objs else "fail",
            "Đã có mục tiêu bài học." if objs else "Thiếu mục tiêu bài học.",
            _short("; ".join(objs)) if objs else "",
            "" if objs else "Bổ sung 2-4 mục tiêu cụ thể, đo lường được.",
        )
    )

    # 2. Warm-up
    warm = next(
        (
            s
            for s in procedure
            if any(
                k in (s.get("phase", "").lower())
                for k in ("warm", "khởi động", "mở đầu", "mở bài", "xác định vấn đề", "ổn định")
            )
        ),
        None,
    )
    items.append(
        _item(
            "warmup",
            "Có warm-up hoặc hoạt động mở bài",
            "pass" if warm else ("warn" if procedure else "fail"),
            "Có bước mở bài." if warm else "Chưa thấy bước mở bài rõ ràng.",
            _short(warm.get("phase", "")) if warm else "",
            "" if warm else "Thêm 1 bước khởi động ~5 phút đầu tiết.",
        )
    )

    # 3. Key concepts
    kc = draft.get("key_concepts") or []
    items.append(
        _item(
            "key_concepts",
            "Có key concepts / kiến thức trọng tâm",
            "pass" if kc else "fail",
            "Đã có kiến thức trọng tâm." if kc else "Thiếu kiến thức trọng tâm.",
            _short("; ".join(kc)) if kc else "",
            "" if kc else "Liệt kê các khái niệm/công thức trọng tâm.",
        )
    )

    # 4. Phương trình/công thức (nếu bài yêu cầu)
    eqs = draft.get("chemical_equations") or []
    if needs_exp:
        items.append(
            _item(
                "equations",
                "Có phương trình/công thức cần dùng",
                "pass" if eqs else "warn",
                "Đã có phương trình/công thức." if eqs else "Bài có vẻ cần phương trình nhưng chưa có.",
                _short("; ".join(eqs)) if eqs else "",
                "" if eqs else "Bổ sung phương trình phản ứng liên quan (giáo viên kiểm tra lại).",
            )
        )
    else:
        items.append(
            _item(
                "equations",
                "Có phương trình/công thức cần dùng",
                "pass",
                "Bài học không bắt buộc phương trình.",
                _short("; ".join(eqs)),
            )
        )

    # 5. Main activities
    main = [s for s in procedure if s not in ([warm] if warm else [])]
    items.append(
        _item(
            "main_activities",
            "Có main activities",
            "pass" if len(procedure) >= 3 else ("warn" if procedure else "fail"),
            f"Có {len(procedure)} bước trong tiến trình." if procedure else "Thiếu tiến trình bài dạy.",
            _short(" | ".join(s.get("phase", "") for s in main)),
            "" if len(procedure) >= 3 else "Bổ sung các hoạt động hình thành kiến thức và luyện tập.",
        )
    )

    # 6. Mỗi hoạt động có nội dung + cách tổ chức (CV 5512: b) Nội dung, d) Tổ chức)
    # plain(): ô rich text rỗng ("<p></p>") phải tính là thiếu.
    both = bool(procedure) and all(
        plain(s.get("noi_dung")).strip() and plain(s.get("to_chuc_thuc_hien")).strip() for s in procedure
    )
    items.append(
        _item(
            "teacher_student",
            "Mỗi hoạt động có nội dung & tổ chức thực hiện",
            "pass" if both else ("warn" if procedure else "fail"),
            "Mỗi hoạt động đủ Nội dung và Tổ chức thực hiện."
            if both
            else "Một số hoạt động thiếu Nội dung hoặc Tổ chức thực hiện.",
            "",
            "" if both else "Điền đủ Nội dung (b) và Tổ chức thực hiện (d) cho từng hoạt động.",
        )
    )

    # 7. Thí nghiệm/mô phỏng/quan sát (nếu phù hợp)
    if needs_exp:
        proc_blob = " ".join(
            (
                plain(s.get("phase", ""))
                + plain(s.get("muc_tieu", ""))
                + plain(s.get("noi_dung", ""))
                + plain(s.get("san_pham", ""))
                + plain(s.get("to_chuc_thuc_hien", ""))
            ).lower()
            for s in procedure
        )
        has_obs = any(k in proc_blob for k in _EXP_KEYWORDS) or bool(eqs)
        items.append(
            _item(
                "experiment",
                "Có thí nghiệm/mô phỏng/quan sát phù hợp",
                "pass" if has_obs else "warn",
                "Có hoạt động thí nghiệm/quan sát." if has_obs else "Chưa thấy hoạt động thực hành/quan sát.",
                "",
                "" if has_obs else "Thêm thí nghiệm an toàn hoặc mô phỏng/hoạt động quan sát.",
            )
        )
    else:
        items.append(
            _item("experiment", "Có thí nghiệm/mô phỏng/quan sát phù hợp", "pass", "Bài học không bắt buộc thí nghiệm.")
        )

    # 8. Safety notes (nếu có thí nghiệm/hóa chất) — critical
    safety = draft.get("safety_notes") or []
    if needs_exp:
        items.append(
            _item(
                "safety",
                "Có safety notes (bài có thí nghiệm/hóa chất)",
                "pass" if safety else "fail",
                "Đã có ghi chú an toàn." if safety else "Bài có thí nghiệm nhưng thiếu ghi chú an toàn.",
                _short("; ".join(safety)) if safety else "",
                "" if safety else "BẮT BUỘC bổ sung lưu ý an toàn trước khi cho HS thực hành.",
            )
        )
    else:
        items.append(
            _item(
                "safety",
                "Có safety notes (bài có thí nghiệm/hóa chất)",
                "pass",
                "Bài học không có thí nghiệm/hóa chất.",
            )
        )

    # 9. Assessment / quiz
    quiz = draft.get("quiz") or []
    items.append(
        _item(
            "assessment",
            "Có assessment/quiz",
            "pass" if len(quiz) >= 5 else ("warn" if quiz else "fail"),
            f"Có {len(quiz)} câu hỏi kiểm tra." if quiz else "Thiếu câu hỏi kiểm tra.",
            "",
            "" if len(quiz) >= 5 else "Bổ sung quiz 5-10 câu.",
        )
    )

    # 10. Answer key
    ak = draft.get("answer_key") or []
    covered = len(ak) >= len(quiz) and bool(quiz)
    items.append(
        _item(
            "answer_key",
            "Có answer key / solution guide",
            "pass" if covered else ("warn" if ak else "fail"),
            "Có đáp án cho các câu hỏi." if covered else "Đáp án thiếu hoặc chưa phủ hết câu hỏi.",
            "",
            "" if covered else "Bổ sung đáp án/hướng dẫn chấm cho mọi câu (giáo viên kiểm tra lại).",
        )
    )

    # 11. Differentiation
    diff = draft.get("differentiation") or {}
    diff_ok = isinstance(diff, dict) and any(diff.get(k) for k in ("basic", "standard", "advanced"))
    items.append(
        _item(
            "differentiation",
            "Có differentiation",
            "pass" if diff_ok else "warn",
            "Có phân hóa theo trình độ." if diff_ok else "Thiếu phân hóa theo trình độ.",
            _short(diff.get("standard", "")) if diff_ok else "",
            "" if diff_ok else "Thêm gợi ý cho nhóm basic/standard/advanced.",
        )
    )

    # 12. Homework
    hw = plain(draft.get("homework") or "")
    items.append(
        _item(
            "homework",
            "Có homework",
            "pass" if hw.strip() else "warn",
            "Có bài tập về nhà." if hw.strip() else "Thiếu bài tập về nhà.",
            _short(hw),
            "" if hw.strip() else "Thêm nhiệm vụ về nhà ngắn gọn.",
        )
    )

    # 13. Tổng thời lượng (tự động)
    total = total_duration(draft)
    target = int(context.get("duration_minutes") or 45)
    diff_min = abs(total - target)
    if total == 0:
        d_status = "fail"
    elif diff_min <= 5:
        d_status = "pass"
    elif diff_min <= 10:
        d_status = "warn"
    else:
        d_status = "fail"
    items.append(
        _item(
            "duration",
            f"Tổng thời lượng gần {target} phút",
            d_status,
            f"Tổng thời lượng các bước = {total} phút (mục tiêu {target}).",
            f"{total}/{target} phút",
            "" if d_status == "pass" else f"Điều chỉnh duration_minutes để tổng ≈ {target} phút.",
        )
    )

    return items


def fixable_groups(checklist: list[dict[str, Any]]) -> list[str]:
    """Các nhóm module có item fail và có thể regenerate (loại 'duration')."""
    groups: list[str] = []
    for item in checklist:
        if item.get("status") == "fail":
            group = ITEM_GROUP.get(item["key"])
            if group and group not in groups:
                groups.append(group)
    return groups


def has_fixable_fail(checklist: list[dict[str, Any]]) -> bool:
    """True nếu còn item fail mà regenerate có thể sửa (điều kiện lặp lại graph)."""
    return len(fixable_groups(checklist)) > 0
