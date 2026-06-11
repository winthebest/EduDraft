"""Kiem tra tu dong sample_data theo checklist Day 12.

Chay:  python validate_data.py
Thoat ma 0 neu moi kiem tra dat, ma 1 neu co loi.

Kiem tra: JSON/JSONL hop le, truong bat buoc va enum trong input.json,
can bang nguyen tu tung phuong trinh trong chemical_equations, tong thoi
luong procedure, do phu quiz/answer key, chuan hoa NFC, va duong dan
input_file trong eval_cases.jsonl.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECTS = {
    "bai_phan_ung_hoa_hoc": {"duration": 45, "full_answer_key": True},
    "bai_tinh_theo_pthh": {"duration": 45, "full_answer_key": True},
    "bai_axit_bazo": {"duration": 45, "full_answer_key": True},
    "bai_on_tap_chuong": {"duration": 45, "full_answer_key": True},
    # Negative case co y: 38 phut va thieu 1 dap an (test checklist warn + answer key coverage)
    "bai_input_mong": {"duration": 38, "full_answer_key": False},
}
LESSON_TYPES = {"ly_thuyet", "luyen_tap", "thuc_hanh", "on_tap"}
STUDENT_LEVELS = {"basic", "mixed", "advanced"}
SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")

errors = []


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        errors.append(msg)


def count_atoms(formula):
    """Dem nguyen tu cua mot cong thuc (ho tro ngoac don): '2Fe(OH)3' -> {Fe:2, O:6, H:6}."""
    s = formula.translate(SUBSCRIPTS).replace("↑", "").replace("↓", "").strip()
    m = re.match(r"^(\d+)(.*)$", s)
    coef, body = (int(m.group(1)), m.group(2).strip()) if m else (1, s)

    def parse(s, i):
        counts = {}
        while i < len(s):
            if s[i] == "(":
                inner, i = parse(s, i + 1)
                m2 = re.match(r"\d+", s[i:])
                mult = int(m2.group()) if m2 else 1
                i += m2.end() if m2 else 0
                for el, n in inner.items():
                    counts[el] = counts.get(el, 0) + n * mult
            elif s[i] == ")":
                return counts, i + 1
            else:
                m2 = re.match(r"([A-Z][a-z]?)(\d*)", s[i:])
                if not m2 or not m2.group(1):
                    raise ValueError(f"Khong doc duoc cong thuc {formula!r} tai vi tri {i}")
                counts[m2.group(1)] = counts.get(m2.group(1), 0) + int(m2.group(2) or 1)
                i += m2.end()
        return counts, i

    counts, _ = parse(body, 0)
    return {el: n * coef for el, n in counts.items()}


def equation_balanced(eq):
    left, right = eq.split("→")

    def side_atoms(side):
        total = {}
        for part in side.split(" + "):
            for el, n in count_atoms(part).items():
                total[el] = total.get(el, 0) + n
        return total

    return side_atoms(left) == side_atoms(right)


def main():
    # 1) Chuan hoa NFC tren moi file text
    for p in sorted(ROOT.rglob("*")):
        if p.suffix in {".md", ".json", ".jsonl"}:
            text = p.read_text(encoding="utf-8")
            check(text == unicodedata.normalize("NFC", text), f"NFC chuan: {p.relative_to(ROOT)}")

    for name, exp in PROJECTS.items():
        pdir = ROOT / "projects" / name

        # 2) input.json: truong bat buoc + enum
        inp = json.loads((pdir / "input.json").read_text(encoding="utf-8"))
        required = ["title", "subject", "grade_level", "duration_minutes", "unit_topic",
                    "lesson_type", "student_level", "objectives", "key_concepts",
                    "classroom_context", "output_options"]
        missing = [k for k in required if k not in inp]
        check(not missing, f"{name}/input.json du truong bat buoc" + (f" (thieu: {missing})" if missing else ""))
        check(inp.get("subject") == "chemistry" and inp.get("lesson_type") in LESSON_TYPES
              and inp.get("student_level") in STUDENT_LEVELS and inp.get("grade_level") in (8, 9),
              f"{name}/input.json enum hop le")

        # 3) Nguon .md: 2-3 file, co heading chuan chunk
        mds = sorted((pdir / "sources").glob("*.md"))
        check(2 <= len(mds) <= 3, f"{name}/sources co 2-3 file .md (thay {len(mds)})")
        for md in mds:
            text = md.read_text(encoding="utf-8")
            check(text.lstrip().startswith("#") and "\n## " in text,
                  f"{name}/sources/{md.name} co heading chuan chunk")

        # 4) Mock outputs: 3 file/call
        call1 = json.loads((pdir / "mock_outputs" / "call1_lesson_core.json").read_text(encoding="utf-8"))
        json.loads((pdir / "mock_outputs" / "call2_hoc_lieu.json").read_text(encoding="utf-8"))
        call3 = json.loads((pdir / "mock_outputs" / "call3_quiz_answer.json").read_text(encoding="utf-8"))

        for eq in call1.get("chemical_equations", []):
            check(equation_balanced(eq), f"{name}: can bang '{eq}'")

        total = sum(ph["duration_minutes"] for ph in call1["procedure"])
        check(total == exp["duration"], f"{name}: tong procedure = {total} phut (ky vong {exp['duration']})")

        quiz_ids = [q["id"] for q in call3["quiz"]]
        ans_ids = {a["id"] for a in call3["answer_key"]}
        missing_ans = [i for i in quiz_ids if i not in ans_ids]
        if exp["full_answer_key"]:
            check(not missing_ans, f"{name}: answer_key phu du quiz" + (f" (thieu {missing_ans})" if missing_ans else ""))
        else:
            check(len(missing_ans) == 1, f"{name}: co y thieu dung 1 dap an (thieu {missing_ans})")

    # 5) eval_cases.jsonl: 5 dong, input_file ton tai
    lines = (ROOT / "eval" / "eval_cases.jsonl").read_text(encoding="utf-8").strip().splitlines()
    check(len(lines) == 5, f"eval_cases.jsonl co 5 dong (thay {len(lines)})")
    for line in lines:
        case = json.loads(line)
        check((ROOT / case["input_file"]).exists(),
              f"eval case {case['case_id']}: input_file ton tai ({case['input_file']})")

    print()
    if errors:
        print(f"=> {len(errors)} loi.")
        return 1
    print("=> Tat ca kiem tra DAT.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
