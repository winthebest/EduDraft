"""Đánh giá chất lượng giáo án + học liệu sau khi sinh (bước Kiểm tra).

Hai tầng, tách bạch:

- ``rule_checks()`` — kiểm tra TẤT ĐỊNH (không LLM). Mỗi check ``pass/warn/fail``.
  ``fail`` = lỗi rõ ràng -> CHẶN Hoàn tất/xuất. ``warn`` = chỉ nhắc, không chặn.
- ``judge()`` — LLM chấm 1-5 ba trục mềm (bám mục tiêu / đúng chuyên môn / bám SGK).
  CHỈ tư vấn, KHÔNG chặn; tự fallback khi chưa có API key hoặc LLM lỗi.

``evaluate()`` gộp cả hai. ``ready`` = không còn check nào ``fail``.

Triết lý: gate cứng phải AN TOÀN — chỉ ``fail`` khi chắc chắn (thiếu mục bắt buộc,
quiz lệch đáp án, thời lượng = 0). Việc mơ hồ (cân bằng phương trình, đúng/sai chuyên
môn) để mức ``warn`` hoặc cho LLM judge, tránh chặn nhầm giáo án vốn đúng.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from src.config import get_settings
from src.services.checklist import lesson_needs_experiment, objectives_list, total_duration
from src.services.llm import LLMError, call_json, llm_available
from src.services.precheck import _has_internet_dependency
from src.services.rich_text import plain

logger = logging.getLogger(__name__)

_VN_OBJ = {"kien_thuc": "kiến thức", "nang_luc": "năng lực", "pham_chat": "phẩm chất"}
# Token rõ ràng là chỗ trống chưa điền -> fail. Cố ý hẹp để không báo nhầm nội dung thật.
_PLACEHOLDER = re.compile(r"\b(todo|tbd|placeholder|xxx|lorem ipsum)\b", re.IGNORECASE)


def _check(cid: str, label: str, status: str, message: str, evidence: str = "", suggestion: str = "") -> dict[str, str]:
    return {
        "id": cid,
        "label": label,
        "status": status,
        "message": message,
        "evidence": evidence,
        "suggestion": suggestion,
    }


def _short(text: str, n: int = 140) -> str:
    text = " ".join(str(text).split())
    return text[:n] + ("…" if len(text) > n else "")


# --------------------------------------------------------------------------- #
# Tầng 1 — rule checks (tất định)
# --------------------------------------------------------------------------- #


def _structure_checks(content: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    objs = objectives_list(content)
    checks.append(
        _check(
            "objectives",
            "Mục tiêu bài học (I)",
            "pass" if objs else "fail",
            "Đã có mục tiêu bài học." if objs else "Thiếu mục tiêu bài học (mục I).",
            suggestion="" if objs else "Bổ sung mục tiêu kiến thức / năng lực / phẩm chất.",
        )
    )
    objd = content.get("objectives")
    if objs and isinstance(objd, dict):
        missing = [k for k in ("kien_thuc", "nang_luc", "pham_chat") if not objd.get(k)]
        if missing:
            checks.append(
                _check(
                    "objectives_parts",
                    "Mục tiêu đủ 3 phần (CV 5512)",
                    "warn",
                    "Thiếu phần: " + ", ".join(_VN_OBJ[k] for k in missing) + ".",
                    suggestion="CV 5512 yêu cầu tách rõ kiến thức / năng lực / phẩm chất.",
                )
            )

    has_mat = bool(content.get("materials"))
    checks.append(
        _check(
            "materials",
            "Thiết bị & học liệu (II)",
            "pass" if has_mat else "warn",
            "Đã có thiết bị/học liệu." if has_mat else "Chưa liệt kê thiết bị & học liệu (mục II).",
            suggestion="" if has_mat else "Bổ sung mục II — thiết bị, hóa chất, học liệu.",
        )
    )

    proc = content.get("procedure") or []
    checks.append(
        _check(
            "procedure",
            "Tiến trình dạy học (III)",
            "pass" if proc else "fail",
            f"Có {len(proc)} hoạt động." if proc else "Thiếu tiến trình dạy học (mục III).",
            suggestion="" if proc else "Thêm các hoạt động ở mục III.",
        )
    )
    if proc:
        # a) Mục tiêu, b) Nội dung, c) Sản phẩm là CỐT -> thiếu = fail.
        core = (("muc_tieu", "a"), ("noi_dung", "b"), ("san_pham", "c"))
        bad_core, miss_tc = [], []
        for i, s in enumerate(proc):
            name = s.get("phase") or f"Hoạt động {i + 1}"
            # plain(): ô rich text rỗng ("<p></p>") phải bị coi là THIẾU như chuỗi rỗng.
            miss = [lab for key, lab in core if not plain(s.get(key)).strip()]
            if miss:
                bad_core.append(f"{name} thiếu {', '.join(miss)}")
            if not plain(s.get("to_chuc_thuc_hien")).strip():
                miss_tc.append(name)
        if bad_core:
            checks.append(
                _check(
                    "activity_core",
                    "Hoạt động đủ a) b) c)",
                    "fail",
                    f"{len(bad_core)} hoạt động thiếu mục cốt (a/b/c).",
                    evidence=_short("; ".join(bad_core)),
                    suggestion="Mỗi hoạt động cần a) Mục tiêu, b) Nội dung, c) Sản phẩm.",
                )
            )
        else:
            checks.append(_check("activity_core", "Hoạt động đủ a) b) c)", "pass", "Các hoạt động đều có a) b) c)."))
        if miss_tc:
            checks.append(
                _check(
                    "activity_tochuc",
                    "Tổ chức thực hiện (d)",
                    "warn",
                    f"{len(miss_tc)} hoạt động chưa có d) Tổ chức thực hiện.",
                    evidence=_short("; ".join(miss_tc)),
                    suggestion="Bổ sung d) Tổ chức thực hiện (4 bước) cho từng hoạt động.",
                )
            )
    return checks


def _assessment_checks(content: dict[str, Any]) -> list[dict[str, Any]]:
    quiz = content.get("quiz") or []
    answer_key = content.get("answer_key") or []
    if not quiz:
        # Thiếu quiz KHÔNG phải lỗi -> để mức "info" (gợi ý bổ sung), không hiện như cảnh báo.
        return [
            _check(
                "assessment",
                "Câu hỏi đánh giá",
                "info",
                "Bài chưa có câu hỏi trắc nghiệm.",
                suggestion="Có thể thêm vài câu hỏi kiểm tra nhanh để đánh giá — tuỳ chọn, không bắt buộc.",
            )
        ]
    ak_ids = {a.get("id") for a in answer_key}
    bad: list[str] = []
    for q in quiz:
        qid = q.get("id")
        opts = q.get("options") or []
        if len(opts) < 2:
            bad.append(f"Câu {qid}: dưới 2 lựa chọn")
        elif qid not in ak_ids:
            bad.append(f"Câu {qid}: thiếu đáp án")
    if bad:
        return [
            _check(
                "assessment",
                "Quiz khớp đáp án",
                "fail",
                f"{len(bad)} câu hỏi lỗi (thiếu lựa chọn hoặc đáp án).",
                evidence=_short("; ".join(bad)),
                suggestion="Mỗi câu cần ≥2 lựa chọn và 1 đáp án tương ứng trong answer_key.",
            )
        ]
    return [_check("assessment", "Quiz khớp đáp án", "pass", f"{len(quiz)} câu hỏi đều có ≥2 lựa chọn và đáp án.")]


def _time_checks(content: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    total = total_duration(content)
    target = int(context.get("duration_minutes") or 45)
    checks: list[dict[str, Any]] = []
    if total == 0:
        checks.append(
            _check(
                "time_budget",
                "Thời lượng hoạt động",
                "fail",
                "Chưa có thời lượng cho hoạt động nào.",
                suggestion="Điền số phút cho từng hoạt động ở mục III.",
            )
        )
    elif abs(total - target) > 5:
        over = total > target
        checks.append(
            _check(
                "time_budget",
                "Thời lượng hoạt động",
                "warn",
                f"Tổng {total} phút, {'vượt' if over else 'thiếu'} {abs(total - target)} phút "
                f"so với {target} phút/tiết.",
                suggestion="Cân đối lại thời lượng các hoạt động cho khớp tiết.",
            )
        )
    else:
        checks.append(
            _check(
                "time_budget", "Thời lượng hoạt động", "pass", f"Tổng {total} phút, khớp thời lượng {target} phút/tiết."
            )
        )
    if _has_internet_dependency(content):
        checks.append(
            _check(
                "internet",
                "Phụ thuộc Internet",
                "warn",
                "Có học liệu phụ thuộc Internet (video/liên kết).",
                suggestion="Tải video trước hoặc chuẩn bị phương án khi mất mạng.",
            )
        )
    return checks


def _placeholder_checks(content: dict[str, Any]) -> list[dict[str, Any]]:
    blob = json.dumps(content, ensure_ascii=False)
    hits = sorted({m.group(0).lower() for m in _PLACEHOLDER.finditer(blob)})
    if hits:
        return [
            _check(
                "placeholder",
                "Không còn nội dung tạm",
                "fail",
                "Còn dấu vết nội dung chưa hoàn thiện: " + ", ".join(hits) + ".",
                suggestion="Thay các chỗ TODO/placeholder bằng nội dung thật trước khi hoàn tất.",
            )
        ]
    return []


# --- cân bằng phương trình (best-effort, chỉ WARN) --------------------------- #

_SUB_TO_DIGIT = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_ELEMENT_TOKEN = re.compile(r"([A-Z][a-z]?)(\d*)|(\()|(\))(\d*)")


def _atom_counts(formula: str) -> dict[str, int]:
    """Đếm nguyên tử trong 1 công thức (hỗ trợ ngoặc). Ném lỗi nếu gặp token lạ.

    Cố ý nghiêm: ký tự không nhận ra (nhãn trạng thái '(k)', '·nH₂O', điện tích…) -> raise,
    để hàm gọi BỎ QUA (không cảnh báo nhầm).
    """
    s = formula.translate(_SUB_TO_DIGIT).strip()
    if not s or not re.fullmatch(r"[A-Za-z0-9()]+", s):
        raise ValueError("token lạ")
    stack: list[dict[str, int]] = [{}]
    i = 0
    while i < len(s):
        m = _ELEMENT_TOKEN.match(s, i)
        if not m or m.start() != i:
            raise ValueError("không parse được")
        if m.group(1):  # nguyên tố
            sym = m.group(1)
            n = int(m.group(2)) if m.group(2) else 1
            stack[-1][sym] = stack[-1].get(sym, 0) + n
        elif m.group(3):  # (
            stack.append({})
        elif m.group(4):  # )
            grp = stack.pop()
            mult = int(m.group(5)) if m.group(5) else 1
            for k, v in grp.items():
                stack[-1][k] = stack[-1].get(k, 0) + v * mult
        i = m.end()
    if len(stack) != 1:
        raise ValueError("ngoặc lệch")
    return stack[0]


def _side_counts(side: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for term in side.split("+"):
        term = term.strip()
        if not term:
            continue
        m = re.match(r"^(\d+)\s*", term)
        coef = int(m.group(1)) if m else 1
        body = term[m.end() :] if m else term
        for k, v in _atom_counts(body).items():
            counts[k] = counts.get(k, 0) + v * coef
    return counts


def _equation_unbalanced(eq: str) -> bool | None:
    """True/False nếu chắc chắn; None nếu KHÔNG đủ chắc để kết luận (bỏ qua, không warn)."""
    parts = re.split(r"→|->|=", str(eq))
    if len(parts) != 2:
        return None
    try:
        return _side_counts(parts[0]) != _side_counts(parts[1])
    except ValueError:
        return None


def _equation_checks(content: dict[str, Any]) -> list[dict[str, Any]]:
    eqs = [str(e) for e in (content.get("chemical_equations") or []) if str(e).strip()]
    if not eqs:
        return []
    suspect = [e for e in eqs if _equation_unbalanced(e) is True]
    if suspect:
        return [
            _check(
                "equations",
                "Cân bằng phương trình",
                "warn",
                f"{len(suspect)} phương trình có thể CHƯA cân bằng (cần GV kiểm tra).",
                evidence=_short("; ".join(suspect)),
                suggestion="Rà lại hệ số phản ứng — đây là cảnh báo tự động, có thể nhầm.",
            )
        ]
    return []


def rule_checks(content: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    """Toàn bộ check tất định cho 1 giáo án (pass/warn/fail)."""
    return [
        *_structure_checks(content),
        *_time_checks(content, context),
        *_assessment_checks(content),
        *_equation_checks(content),
        *_placeholder_checks(content),
    ]


def rule_ready(content: dict[str, Any], context: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    """(ready, danh sách check fail) — dùng cho guard nhanh không cần LLM."""
    checks = rule_checks(content, context)
    fails = [c for c in checks if c["status"] == "fail"]
    return (not fails), fails


# --------------------------------------------------------------------------- #
# Tầng 2 — LLM judge (mềm, chỉ tư vấn)
# --------------------------------------------------------------------------- #

_AXES = {
    "alignment": ("Bám mục tiêu", 0.3),
    "subject_accuracy": ("Đúng chuyên môn & an toàn", 0.4),
    "sgk_grounding": ("Bám SGK / chống bịa", 0.3),
}

_JUDGE_SYSTEM = (
    "Bạn là chuyên gia thẩm định giáo án Hóa học THPT lớp 10 Việt Nam theo Công văn 5512. "
    "Chấm KHÁCH QUAN, nêu vấn đề cụ thể. Luôn trả về DUY NHẤT một object JSON hợp lệ, "
    "không kèm giải thích ngoài JSON. Viết tiếng Việt."
)


def _compact_draft(content: dict[str, Any]) -> str:
    objd = content.get("objectives")
    # plain(): LLM judge chấm NỘI DUNG -> hạ rich text về text thuần, khỏi nhiễu tag HTML.
    procedure = [
        {
            "phase": s.get("phase"),
            "muc_tieu": plain(s.get("muc_tieu")),
            "noi_dung": plain(s.get("noi_dung")),
            "san_pham": plain(s.get("san_pham")),
            "to_chuc": _short(plain(s.get("to_chuc_thuc_hien")), 300),
        }
        for s in (content.get("procedure") or [])
    ]
    quiz = [
        {"id": q.get("id"), "question": q.get("question"), "options": q.get("options")}
        for q in (content.get("quiz") or [])
    ]
    compact = {
        "overview": plain(content.get("lesson_overview")),
        "objectives": objd,
        "materials": content.get("materials"),
        "safety_notes": content.get("safety_notes"),
        "chemical_equations": content.get("chemical_equations"),
        "procedure": procedure,
        "differentiation": content.get("differentiation"),
        "quiz": quiz,
        "answer_key": content.get("answer_key"),
    }
    return json.dumps(compact, ensure_ascii=False)


def _sources_block(sources: list[dict[str, Any]] | None, limit: int = 6) -> str:
    if not sources:
        return "(Không có tài liệu nguồn — bỏ qua trục bám SGK hoặc chấm trung lập.)"
    rows = []
    for i, s in enumerate(sources[:limit]):
        rows.append(f"[{i + 1}] {s.get('filename', '')} — {s.get('heading', '')}\n{_short(s.get('text', ''), 500)}")
    return "\n\n".join(rows)


def _judge_prompt(content: dict[str, Any], context: dict[str, Any], sources: list[dict] | None) -> str:
    return (
        f"THÔNG TIN BÀI: lớp {context.get('grade_level', '')}, "
        f"chủ đề {context.get('unit_topic') or context.get('lesson_name') or ''}, "
        f"{context.get('num_periods', 1)} tiết.\n\n"
        "TÀI LIỆU NGUỒN (SGK đã truy hồi):\n" + _sources_block(sources) + "\n\n"
        "GIÁO ÁN CẦN THẨM ĐỊNH (JSON):\n" + _compact_draft(content) + "\n\n"
        "Chấm 3 trục, mỗi trục điểm 1-5 (5 tốt nhất) kèm lý do ngắn và tối đa 3 vấn đề cụ thể:\n"
        "- alignment: mục tiêu ↔ hoạt động ↔ sản phẩm ↔ câu hỏi đánh giá có nhất quán không.\n"
        "- subject_accuracy: kiến thức, phương trình, hiện tượng, an toàn hóa học có ĐÚNG không.\n"
        "- sgk_grounding: nội dung có bám tài liệu nguồn, KHÔNG bịa trái nguồn không.\n\n"
        "Ngoài ra, liệt kê review_flags: TỐI ĐA 5 chỗ trong giáo án mà GIÁO VIÊN NÊN KIỂM CHỨNG "
        "LẠI (phương trình, số liệu/định lượng, điều kiện phản ứng, hiện tượng, an toàn). "
        "KHÔNG phán đúng/sai — chỉ ĐỊNH VỊ chỗ đáng rà soát và nêu lý do ngắn; để rỗng nếu không "
        "có chỗ nào đáng ngờ. kind ∈ [pthh, so_lieu, an_toan, dieu_kien, kien_thuc].\n"
        'Trả DUY NHẤT JSON: {"axes":[{"id":"alignment","score":int,"rationale":str,'
        '"issues":[str]},{"id":"subject_accuracy",...},{"id":"sgk_grounding",...}],'
        '"review_flags":[{"location":str,"kind":str,"reason":str,"evidence":str}]}'
    )


def _empty_soft(used_mock: bool) -> dict[str, Any]:
    return {"overall": None, "axes": [], "used_mock": used_mock, "flags": []}


def _normalize_judge(data: dict[str, Any]) -> dict[str, Any]:
    by_id = {a.get("id"): a for a in (data.get("axes") or []) if isinstance(a, dict)}
    axes, wsum, acc = [], 0.0, 0.0
    for aid, (label, weight) in _AXES.items():
        raw = by_id.get(aid) or {}
        try:
            score = max(1.0, min(5.0, float(raw.get("score"))))
        except (TypeError, ValueError):
            continue
        issues = [str(x) for x in (raw.get("issues") or [])][:3]
        axes.append(
            {
                "id": aid,
                "label": label,
                "score": round(score, 1),
                "rationale": str(raw.get("rationale") or ""),
                "issues": issues,
            }
        )
        wsum += weight
        acc += weight * score
    overall = round(acc / wsum, 2) if wsum else None
    flags = [f for f in (data.get("review_flags") or []) if isinstance(f, dict)][:5]
    return {"overall": overall, "axes": axes, "used_mock": False, "flags": flags}


def judge(content: dict[str, Any], context: dict[str, Any], sources: list[dict] | None = None) -> dict[str, Any]:
    """Chấm điểm mềm bằng LLM. Chưa có key / LLM lỗi -> trả rỗng (used_mock=True)."""
    if not llm_available():
        logger.info("evaluator.judge: chưa có API key thật -> bỏ qua chấm mềm")
        return _empty_soft(True)
    try:
        data = call_json(
            _JUDGE_SYSTEM, _judge_prompt(content, context, sources), model=get_settings().resolved_evaluator_model
        )
    except LLMError as exc:
        logger.warning("evaluator.judge: LLM lỗi -> bỏ qua chấm mềm: %s", exc)
        return _empty_soft(True)
    return _normalize_judge(data)


# --------------------------------------------------------------------------- #
# Tầng 3 — "Cần rà soát": RỌI chỗ rủi ro cao cho GV kiểm, KHÔNG phán đúng/sai.
#
# Triết lý: model chưa đủ giỏi để VERIFY reasoning Hóa, nhưng ĐỊNH VỊ chỗ đáng rà thì
# làm được. Tầng deterministic (free) gánh phần 'high' chắc tay; LLM annotator (gập vào
# judge, 0 call mới) bù thêm 'med'. Đây là tín hiệu tư vấn — KHÔNG chặn xuất.
# --------------------------------------------------------------------------- #

# Hóa chất/thao tác rõ ràng nguy hiểm -> nâng rà soát an toàn. Cố ý HẸP (axit đặc, khí độc,
# kim loại kiềm) để không nổ trên mọi bài có "đun" — tránh nhiễu khi chưa có nhãn để hiệu chỉnh.
_DANGER_RE = re.compile(
    r"axit\s+đặc|đậm\s*đặc|pha\s*loãng\s+axit|(h₂so₄|h2so4|hno₃|hno3|hcl)\s*đặc|"
    r"khí\s+(clo|độc|cl₂|cl2)|kim\s*loại\s*kiềm",
    re.IGNORECASE,
)
# Số có đơn vị (nhiệt độ/nồng độ/khối lượng…) — dấu hiệu "claim định lượng" cần soát.
_NUM_UNIT_RE = re.compile(r"\d+([.,]\d+)?\s?(°c|mol|ml|kg|atm|kpa|kj|gam|lít|%)\b", re.IGNORECASE)
_SEVERITY_ORDER = {"high": 0, "med": 1, "low": 2}
_ALLOWED_KINDS = {"pthh", "so_lieu", "an_toan", "dieu_kien", "kien_thuc", "dap_an"}
_FLAG_CAP = 7


def _flag(
    location: str, kind: str, severity: str, reason: str, evidence: str = "", source: str = "auto"
) -> dict[str, str]:
    fid = re.sub(r"[^a-z0-9]+", "-", f"{source}-{location}-{kind}".lower()).strip("-")
    return {
        "id": fid,
        "location": location,
        "kind": kind,
        "severity": severity,
        "reason": reason,
        "evidence": evidence,
        "source": source,
    }


def _deterministic_flags(content: dict[str, Any], context: dict[str, Any]) -> list[dict[str, Any]]:
    """Flag tất định (không LLM) — phần 'high' đáng tin nhất."""
    flags: list[dict[str, Any]] = []

    # 1) Phương trình — dùng tri-state của _equation_unbalanced:
    #    True (lệch) -> high; None (không tự kiểm được) -> low; False (cân) -> bỏ qua.
    for i, raw in enumerate(content.get("chemical_equations") or []):
        eq = str(raw).strip()
        if not eq:
            continue
        verdict = _equation_unbalanced(eq)
        if verdict is True:
            flags.append(
                _flag(
                    f"chemical_equations[{i}]",
                    "pthh",
                    "high",
                    "Hai vế chưa cân bằng số nguyên tử (tự động phát hiện, có thể nhầm).",
                    _short(eq),
                )
            )
        elif verdict is None:
            flags.append(
                _flag(
                    f"chemical_equations[{i}]",
                    "pthh",
                    "low",
                    "Không tự kiểm cân bằng được — GV xác nhận lại.",
                    _short(eq),
                )
            )

    # 2) Quiz — thiếu đáp án/lựa chọn -> high; câu có số liệu/tính toán -> med (soát đáp án).
    answer_ids = {a.get("id") for a in (content.get("answer_key") or [])}
    for q in content.get("quiz") or []:
        qid = q.get("id")
        question = str(q.get("question") or "")
        if qid not in answer_ids or len(q.get("options") or []) < 2:
            flags.append(
                _flag(f"quiz#{qid}", "dap_an", "high", "Câu hỏi thiếu đáp án hoặc dưới 2 lựa chọn.", _short(question))
            )
        elif _NUM_UNIT_RE.search(question):
            flags.append(
                _flag(
                    f"quiz#{qid}", "dap_an", "med", "Câu có số liệu/tính toán — nên kiểm lại đáp án.", _short(question)
                )
            )

    # 3) An toàn — bài có hóa chất thì lưu ý an toàn là chỗ "sai-là-nguy-hiểm".
    if lesson_needs_experiment(context, content):
        safety = content.get("safety_notes") or []
        if safety:
            flags.append(
                _flag(
                    "safety_notes",
                    "an_toan",
                    "high",
                    "Lưu ý an toàn — sai sót ở đây nguy hiểm, GV xác nhận kỹ trước khi cho HS thực hành.",
                    _short("; ".join(str(s) for s in safety)),
                )
            )
        else:
            flags.append(
                _flag("safety_notes", "an_toan", "high", "Bài có thí nghiệm/hóa chất nhưng chưa có lưu ý an toàn.")
            )

    # 4) Thao tác/hóa chất nguy hiểm xuất hiện trong tiến trình.
    for i, s in enumerate(content.get("procedure") or []):
        blob = " ".join(plain(s.get(k)) for k in ("noi_dung", "to_chuc_thuc_hien", "san_pham"))
        m = _DANGER_RE.search(blob)
        if m:
            flags.append(
                _flag(
                    f"procedure[{i}]",
                    "an_toan",
                    "high",
                    "Có thao tác/hóa chất cần thận trọng — kiểm an toàn & định lượng.",
                    _short(m.group(0)),
                )
            )

    return flags


def _normalize_ai_flag(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Chuẩn hóa 1 flag do LLM annotator đề xuất. AI chỉ được 'high' cho an toàn;
    còn lại tối đa 'med' — tầng deterministic mới là nguồn 'high' đáng tin."""
    if not isinstance(raw, dict):
        return None
    reason = str(raw.get("reason") or "").strip()
    if not reason:
        return None
    kind = str(raw.get("kind") or "kien_thuc").strip().lower()
    if kind not in _ALLOWED_KINDS:
        kind = "kien_thuc"
    location = str(raw.get("location") or "").strip() or kind
    severity = "high" if kind == "an_toan" else "med"
    return _flag(location, kind, severity, reason, _short(str(raw.get("evidence") or "")), source="ai")


def _better(a: dict[str, Any], b: dict[str, Any]) -> bool:
    sa, sb = _SEVERITY_ORDER.get(a["severity"], 9), _SEVERITY_ORDER.get(b["severity"], 9)
    if sa != sb:
        return sa < sb
    return a["source"] == "auto" and b["source"] != "auto"


def review_flags(
    content: dict[str, Any], context: dict[str, Any], ai_flags: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Gộp flag tất định + flag LLM annotator -> dedupe (location,kind) -> xếp severity -> cap."""
    flags = _deterministic_flags(content, context)
    for raw in ai_flags or []:
        norm = _normalize_ai_flag(raw)
        if norm:
            flags.append(norm)
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for f in flags:
        key = (f["location"], f["kind"])
        if key not in best or _better(f, best[key]):
            best[key] = f
    ranked = sorted(
        best.values(),
        key=lambda f: (_SEVERITY_ORDER.get(f["severity"], 9), 0 if f["source"] == "auto" else 1),
    )
    return ranked[:_FLAG_CAP]


# --------------------------------------------------------------------------- #
# Gộp
# --------------------------------------------------------------------------- #


def evaluate(
    content: dict[str, Any],
    context: dict[str, Any],
    sources: list[dict] | None = None,
    *,
    run_judge: bool = True,
) -> dict[str, Any]:
    """Đánh giá đầy đủ: rule checks (chặn) + judge (điểm mềm) + review_flags (rọi chỗ rà).

    ``ready`` = không có check fail. ``flags`` là tư vấn, KHÔNG ảnh hưởng ``ready``.
    """
    checks = rule_checks(content, context)
    ready = not any(c["status"] == "fail" for c in checks)
    soft = judge(content, context, sources) if run_judge else _empty_soft(False)
    ai_flags = soft.pop("flags", [])  # tách flag annotator khỏi soft (soft chỉ giữ điểm 3 trục)
    flags = review_flags(content, context, ai_flags)
    return {"ready": ready, "checks": checks, "soft": soft, "flags": flags}
