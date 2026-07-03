"""Tầng 'Cần rà soát' (review_flags) — RỌI chỗ rủi ro cho GV, không phán đúng/sai.

Không có nhãn giáo viên, nên đo bằng cách CHÈN LỖI GIẢ vào một draft tốt rồi kiểm
flagger có rọi trúng location + đúng kind không. Đây là 'đồng hồ' cho tầng deterministic.
"""
from src.services import evaluator

EXP_CTX = {"duration_minutes": 45, "lesson_type": "thí nghiệm", "unit_topic": "Axit sunfuric"}
QUIET_CTX = {"duration_minutes": 45, "lesson_type": "lý thuyết"}


def _exp_draft():
    return {
        "objectives": {"kien_thuc": ["a"], "nang_luc": ["b"], "pham_chat": ["c"]},
        "chemical_equations": ["2H₂ + O₂ → 2H₂O"],  # cân bằng đúng
        "safety_notes": ["Đeo kính bảo hộ"],
        "procedure": [
            {"phase": "HĐ1", "muc_tieu": "m", "noi_dung": "Quan sát phản ứng",
             "san_pham": "s", "to_chuc_thuc_hien": "Bước 1", "duration_minutes": 45},
        ],
        "quiz": [{"id": 1, "question": "Câu hỏi lý thuyết", "options": ["A", "B"]}],
        "answer_key": [{"id": 1, "answer": "A"}],
    }


def _quiet_draft():
    return {
        "objectives": {"kien_thuc": ["a"]},
        "procedure": [{"phase": "HĐ1", "noi_dung": "Đọc SGK", "muc_tieu": "m",
                       "san_pham": "s", "to_chuc_thuc_hien": "t", "duration_minutes": 45}],
        "quiz": [{"id": 1, "question": "Câu hỏi", "options": ["A", "B"]}],
        "answer_key": [{"id": 1, "answer": "A"}],
    }


def _kinds_at(flags, location_contains):
    return {f["kind"] for f in flags if location_contains in f["location"]}


def test_injected_unbalanced_equation_flagged_high():
    d = _exp_draft()
    d["chemical_equations"].append("H₂ + O₂ → H₂O")  # lỗi giả: chưa cân bằng
    flags = evaluator.review_flags(d, EXP_CTX)
    eq = next(f for f in flags if f["location"] == "chemical_equations[1]")
    assert eq["kind"] == "pthh" and eq["severity"] == "high"


def test_balanced_equation_not_high():
    flags = evaluator.review_flags(_exp_draft(), EXP_CTX)
    assert not any(f["kind"] == "pthh" and f["severity"] == "high" for f in flags)


def test_injected_quiz_answer_missing_flagged():
    d = _exp_draft()
    d["answer_key"] = []  # lỗi giả: mất đáp án
    flags = evaluator.review_flags(d, EXP_CTX)
    assert any(f["kind"] == "dap_an" and f["severity"] == "high" for f in flags)


def test_missing_safety_on_experiment_flagged():
    d = _exp_draft()
    d.pop("safety_notes")  # lỗi giả: bài thí nghiệm mà bỏ an toàn
    flags = evaluator.review_flags(d, EXP_CTX)
    assert any(f["location"] == "safety_notes" and f["kind"] == "an_toan" for f in flags)


def test_safety_present_still_flagged_for_verification():
    # An toàn sai = nguy hiểm -> luôn rọi để GV xác nhận, kể cả khi đã có.
    flags = evaluator.review_flags(_exp_draft(), EXP_CTX)
    assert any(f["location"] == "safety_notes" and f["severity"] == "high" for f in flags)


def test_injected_danger_keyword_flagged():
    d = _exp_draft()
    d["procedure"][0]["noi_dung"] = "Pha loãng axit đặc vào nước"  # lỗi giả: thao tác nguy hiểm
    flags = evaluator.review_flags(d, EXP_CTX)
    assert "an_toan" in _kinds_at(flags, "procedure[0]")


def test_quiet_lesson_has_no_high_flags():
    # Bài lý thuyết, không hóa chất -> không được sinh flag 'high' (chống nhiễu/cảnh báo thừa).
    flags = evaluator.review_flags(_quiet_draft(), QUIET_CTX)
    assert all(f["severity"] != "high" for f in flags)


def test_high_severity_ranked_before_lower_and_capped():
    d = _quiet_draft()
    d["quiz"][0]["question"] = "Tính khối lượng 0,5 mol NaOH?"  # med: câu có số liệu
    d["chemical_equations"] = ["H₂ + O₂ → H₂O"] * 9  # nhiều pthh high + làm bài thành thí nghiệm
    flags = evaluator.review_flags(d, QUIET_CTX)
    assert len(flags) <= 7  # có cap
    order = [{"high": 0, "med": 1, "low": 2}[f["severity"]] for f in flags]
    assert order == sorted(order)  # high lên đầu


def test_ai_flags_merged_and_clamped():
    ai = [
        {"location": "procedure[0]", "kind": "an_toan", "reason": "Kiểm an toàn"},
        {"location": "key_concepts[0]", "kind": "so_lieu", "reason": "Số liệu đáng ngờ"},
        {"location": "x", "kind": "khong_hop_le", "reason": "abc"},  # kind lạ -> kien_thuc
        {"location": "y", "kind": "kien_thuc", "reason": ""},  # thiếu reason -> bỏ
        "not a dict",  # rác -> bỏ
    ]
    flags = evaluator.review_flags(_quiet_draft(), QUIET_CTX, ai)
    by = {(f["location"], f["kind"]): f for f in flags}
    assert by[("procedure[0]", "an_toan")]["severity"] == "high"  # AI: an toàn -> high
    assert by[("key_concepts[0]", "so_lieu")]["severity"] == "med"  # AI: khác -> tối đa med
    assert ("x", "kien_thuc") in by  # kind lạ chuẩn hóa về kien_thuc
    assert all(f["reason"] for f in flags)  # flag thiếu reason bị loại


def test_evaluate_includes_flags_and_strips_from_soft():
    res = evaluator.evaluate(_exp_draft(), EXP_CTX, run_judge=False)
    assert isinstance(res["flags"], list)
    assert "soft" in res and "flags" not in res["soft"]  # flag annotator đã tách khỏi soft
