#!/usr/bin/env python
"""RAGAS-style eval TỰ VIẾT cho EduDraft AI — 4 chỉ số chất lượng RAG bằng LLM-judge.

Không cài thư viện `ragas` (nặng, kéo datasets/torch). Thay vào đó dùng chính LLM của dự án
(`call_json`, Qwen, temperature=0) làm giám khảo — cùng vai trò như eval_retrieval.py.

4 chỉ số (thang 0..1):
  • Faithfulness      — câu trả lời chỉ dựa vào ngữ cảnh, không "bịa".
  • Answer Relevance  — câu trả lời có trúng trọng tâm câu hỏi.
  • Context Precision — ngữ cảnh truy hồi có đúng/ưu tiên đúng thứ tự (rank-aware).
  • Context Recall    — ngữ cảnh có đủ để suy ra đáp án chuẩn.

Luồng mỗi item: sinh câu trả lời CHỈ từ ngữ cảnh -> 3 lượt chấm (faithfulness / relevance /
context). Ghi results.json + report.md. Chạy: `python -m eval.ragas_eval`.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from src.services.llm import call_json

OUT_DIR = Path("eval/ragas/results")

BENCHMARKS = {
    "faithfulness": 0.70,
    "answer_relevance": 0.70,
    "context_precision": 0.60,
    "context_recall": 0.60,
}

# --- Gold set: câu hỏi + đáp án chuẩn + ngữ cảnh truy hồi (có chèn distractor để precision
#     có ý nghĩa). Bám chương trình Hóa 10 — đúng miền RAG của EduDraft. ---
GOLD: list[dict] = [
    {
        "id": "atom_structure",
        "question": "Nguyên tử được cấu tạo từ những loại hạt nào và điện tích của chúng?",
        "ground_truth": "Nguyên tử gồm proton (điện tích dương +1) và neutron (không mang điện) "
        "trong hạt nhân, và electron (điện tích âm -1) ở lớp vỏ.",
        "contexts": [
            "Nguyên tử gồm hạt nhân mang điện tích dương ở trung tâm và lớp vỏ electron mang điện "
            "tích âm. Hạt nhân chứa proton mang điện tích +1 và neutron không mang điện.",
            "Electron mang điện tích -1, có khối lượng rất nhỏ so với proton và neutron.",
            "Bảng tuần hoàn sắp xếp các nguyên tố theo chiều tăng dần điện tích hạt nhân.",
        ],
    },
    {
        "id": "atomic_radius_period",
        "question": "Trong một chu kì, bán kính nguyên tử biến đổi thế nào theo chiều tăng điện tích hạt nhân?",
        "ground_truth": "Trong một chu kì, bán kính nguyên tử giảm dần theo chiều tăng điện tích hạt nhân.",
        "contexts": [
            "Trong một chu kì, theo chiều tăng dần điện tích hạt nhân, bán kính nguyên tử giảm dần "
            "do lực hút giữa hạt nhân và electron lớp ngoài cùng tăng.",
            "Trong một nhóm A, theo chiều tăng điện tích hạt nhân, bán kính nguyên tử tăng dần.",
            "Độ âm điện đặc trưng cho khả năng hút electron của nguyên tử trong liên kết.",
        ],
    },
    {
        "id": "ionic_bond",
        "question": "Liên kết ion được hình thành như thế nào?",
        "ground_truth": "Liên kết ion hình thành bởi lực hút tĩnh điện giữa cation (kim loại nhường "
        "electron) và anion (phi kim nhận electron).",
        "contexts": [
            "Liên kết ion hình thành do lực hút tĩnh điện giữa các ion mang điện tích trái dấu, "
            "thường giữa kim loại điển hình và phi kim điển hình.",
            "Nguyên tử kim loại nhường electron tạo thành cation; nguyên tử phi kim nhận electron "
            "tạo thành anion.",
        ],
    },
    {
        "id": "redox",
        "question": "Phản ứng oxi hóa - khử là gì?",
        "ground_truth": "Phản ứng oxi hóa - khử là phản ứng có sự chuyển electron (thay đổi số oxi "
        "hóa), gồm chất khử nhường electron và chất oxi hóa nhận electron.",
        "contexts": [
            "Phản ứng oxi hóa - khử là phản ứng hóa học trong đó có sự thay đổi số oxi hóa của một "
            "số nguyên tố, hay có sự chuyển electron giữa các chất phản ứng.",
            "Chất khử là chất nhường electron; chất oxi hóa là chất nhận electron.",
        ],
    },
    {
        "id": "electronegativity_group",
        "question": "Độ âm điện là gì và nó biến đổi ra sao trong một nhóm A?",
        "ground_truth": "Độ âm điện đặc trưng cho khả năng hút electron; trong một nhóm A, độ âm "
        "điện giảm dần theo chiều tăng điện tích hạt nhân.",
        "contexts": [
            "Độ âm điện của một nguyên tử đặc trưng cho khả năng hút electron của nguyên tử đó khi "
            "hình thành liên kết hóa học.",
            "Trong một nhóm A, theo chiều tăng điện tích hạt nhân, độ âm điện giảm dần.",
            "Trong một chu kì, độ âm điện tăng dần theo chiều tăng điện tích hạt nhân.",
        ],
    },
    {
        "id": "isotope",
        "question": "Đồng vị là gì?",
        "ground_truth": "Đồng vị là các nguyên tử có cùng số proton nhưng khác số neutron (khác số khối).",
        "contexts": [
            "Các đồng vị là những nguyên tử có cùng số proton nhưng khác nhau về số neutron, do đó "
            "có số khối khác nhau.",
            "Ví dụ, nguyên tố carbon có các đồng vị như C-12, C-13 và C-14.",
        ],
    },
    # --- 4 ca KHÓ (adversarial): ép các chỉ số phân biệt được, không phẳng 1.00 ---
    {
        "id": "hard_incomplete_recall",
        "question": "Cấu hình electron của nguyên tử natri (Z=11) là gì?",
        "ground_truth": "Cấu hình electron của natri là 1s² 2s² 2p⁶ 3s¹; natri có 11 electron, "
        "thuộc nhóm IA chu kì 3.",
        "contexts": [
            "Nguyên tử natri có số hiệu nguyên tử Z = 11, tức có 11 proton và 11 electron.",
            "Natri là kim loại kiềm thuộc nhóm IA, chu kì 3 của bảng tuần hoàn.",
        ],  # NGỮ CẢNH KHÔNG chứa chuỗi cấu hình 1s²... -> context recall phải < 1
    },
    {
        "id": "hard_distractor_first",
        "question": "Phản ứng oxi hóa - khử đặc trưng bởi điều gì?",
        "ground_truth": "Phản ứng oxi hóa - khử đặc trưng bởi sự chuyển electron (thay đổi số oxi hóa) giữa các chất.",
        "contexts": [
            "Bảng tuần hoàn gồm các chu kì và nhóm, sắp xếp theo điện tích hạt nhân tăng dần.",  # distractor ĐỨNG ĐẦU
            "Phản ứng oxi hóa - khử là phản ứng có sự thay đổi số oxi hóa, tức có sự chuyển electron giữa các chất.",
            "Chất khử nhường electron, chất oxi hóa nhận electron.",
        ],  # distractor rank 0 -> context precision (rank-aware) phải < 1
    },
    {
        "id": "hard_cross_inference",
        "question": "So sánh tính kim loại của Na và Mg trong cùng chu kì 3?",
        "ground_truth": "Na có tính kim loại mạnh hơn Mg, vì trong chu kì 3 tính kim loại giảm dần "
        "từ trái sang phải và Na đứng trước Mg.",
        "contexts": [
            "Trong một chu kì, theo chiều tăng điện tích hạt nhân, tính kim loại của các nguyên tố giảm dần.",
        ],  # thiếu vị trí Na/Mg -> hoặc bịa (faithfulness giảm) hoặc không kết luận (relevance/recall giảm)
    },
    {
        "id": "hard_out_of_scope",
        "question": "Nêu các ứng dụng của phản ứng oxi hóa - khử trong đời sống?",
        "ground_truth": "Phản ứng oxi hóa - khử được ứng dụng trong pin và ắc quy, luyện kim, "
        "đốt cháy nhiên liệu, chống ăn mòn kim loại.",
        "contexts": [
            "Phản ứng oxi hóa - khử là phản ứng có sự chuyển electron, làm thay đổi số oxi hóa của các nguyên tố.",
        ],  # NGỮ CẢNH không có ứng dụng -> ép hoặc bịa (faithfulness↓) hoặc thiếu (recall↓)
    },
]


def _ctx_block(contexts: list[str]) -> str:
    return "\n".join(f"[{i}] {c}" for i, c in enumerate(contexts))


def generate_answer(item: dict) -> str:
    """Sinh câu trả lời CHỈ từ ngữ cảnh (mô phỏng bước generation của RAG)."""
    data = call_json(
        "Bạn là trợ lý Hóa học. CHỈ dùng thông tin trong NGỮ CẢNH để trả lời; tuyệt đối không "
        'thêm kiến thức ngoài ngữ cảnh. Trả JSON {"answer": "..."} — 2 đến 4 câu.',
        f"NGỮ CẢNH:\n{_ctx_block(item['contexts'])}\n\nCÂU HỎI: {item['question']}",
        temperature=0.0,
    )
    return str(data.get("answer", "")).strip()


def judge_faithfulness(answer: str, contexts: list[str]) -> dict:
    """Tách đáp án thành mệnh đề, mỗi mệnh đề có được suy ra từ ngữ cảnh không."""
    data = call_json(
        "Bạn chấm ĐỘ TRUNG THỰC. Tách CÂU TRẢ LỜI thành các mệnh đề đơn. Với mỗi mệnh đề, "
        "supported=true nếu suy ra TRỰC TIẾP được từ NGỮ CẢNH, ngược lại false. "
        'Trả JSON {"claims":[{"text":"...","supported":true}]}.',
        f"NGỮ CẢNH:\n{_ctx_block(contexts)}\n\nCÂU TRẢ LỜI:\n{answer}",
        temperature=0.0,
    )
    claims = data.get("claims") or []
    n = len(claims)
    sup = sum(1 for c in claims if c.get("supported"))
    return {"score": (sup / n) if n else 0.0, "claims": claims}


def judge_answer_relevance(question: str, answer: str) -> dict:
    """Chấm mức độ câu trả lời trực tiếp giải quyết câu hỏi (0..1)."""
    data = call_json(
        "Bạn chấm ĐỘ LIÊN QUAN của câu trả lời với câu hỏi trên thang 0..1 (1 = trúng trọng tâm, "
        'trọn vẹn; 0 = lạc đề). Trả JSON {"relevance": 0.0, "reason": "..."}.',
        f"CÂU HỎI: {question}\n\nCÂU TRẢ LỜI: {answer}",
        temperature=0.0,
    )
    try:
        score = float(data.get("relevance", 0.0))
    except (TypeError, ValueError):
        score = 0.0
    return {"score": max(0.0, min(1.0, score)), "reason": data.get("reason", "")}


def judge_context(question: str, ground_truth: str, contexts: list[str]) -> dict:
    """Chấm CONTEXT: relevant từng chunk (precision) + ý đáp án chuẩn có được ngữ cảnh phủ (recall)."""
    data = call_json(
        "Cho CÂU HỎI, ĐÁP ÁN CHUẨN và danh sách NGỮ CẢNH đánh số. "
        "(1) Với mỗi ngữ cảnh, relevant=true nếu HỮU ÍCH để trả lời câu hỏi. "
        "(2) Tách ĐÁP ÁN CHUẨN thành các ý, mỗi ý supported=true nếu suy ra được từ TẬP ngữ cảnh. "
        'Trả JSON {"contexts":[{"idx":0,"relevant":true}],"gt_points":[{"text":"...","supported":true}]}.',
        f"CÂU HỎI: {question}\n\nĐÁP ÁN CHUẨN: {ground_truth}\n\nNGỮ CẢNH:\n{_ctx_block(contexts)}",
        temperature=0.0,
    )
    ctxs = data.get("contexts") or []
    # relevance theo đúng thứ tự rank
    rels = [1 if c.get("relevant") else 0 for c in sorted(ctxs, key=lambda x: x.get("idx", 0))]
    while len(rels) < len(contexts):
        rels.append(0)
    precision = _average_precision(rels)

    pts = data.get("gt_points") or []
    npts = len(pts)
    recall = (sum(1 for p in pts if p.get("supported")) / npts) if npts else 0.0
    return {"precision": precision, "recall": recall, "rels": rels, "gt_points": pts}


def _average_precision(rels: list[int]) -> float:
    """Context precision rank-aware (giống RAGAS): trung bình precision@k tại các vị trí relevant."""
    total_rel = sum(rels)
    if total_rel == 0:
        return 0.0
    acc = 0.0
    hits = 0
    for k, r in enumerate(rels, start=1):
        if r:
            hits += 1
            acc += hits / k
    return acc / total_rel


def evaluate() -> dict:
    items_out: list[dict] = []
    for item in GOLD:
        answer = generate_answer(item)
        faith = judge_faithfulness(answer, item["contexts"])
        rel = judge_answer_relevance(item["question"], answer)
        ctx = judge_context(item["question"], item["ground_truth"], item["contexts"])
        items_out.append(
            {
                "id": item["id"],
                "question": item["question"],
                "answer": answer,
                "faithfulness": faith["score"],
                "answer_relevance": rel["score"],
                "context_precision": ctx["precision"],
                "context_recall": ctx["recall"],
                "detail": {"claims": faith["claims"], "rels": ctx["rels"],
                           "gt_points": ctx["gt_points"], "relevance_reason": rel["reason"]},
            }
        )
        print(f"  [{item['id']:22}] faith={faith['score']:.2f} rel={rel['score']:.2f} "
              f"cp={ctx['precision']:.2f} cr={ctx['recall']:.2f}")

    def _mean(key: str) -> float:
        return round(statistics.mean(i[key] for i in items_out), 3)

    agg = {k: _mean(k) for k in BENCHMARKS}
    return {"aggregate": agg, "benchmarks": BENCHMARKS, "items": items_out, "model": "qwen3-max (judge, temp=0)"}


def _report_md(payload: dict) -> str:
    agg = payload["aggregate"]
    b = payload["benchmarks"]
    labels = {
        "faithfulness": "Faithfulness (độ trung thực)",
        "answer_relevance": "Answer Relevance (độ liên quan)",
        "context_precision": "Context Precision (ưu tiên đúng)",
        "context_recall": "Context Recall (đủ ngữ cảnh)",
    }
    lines = [
        "# RAGAS Quality Metrics — EduDraft AI\n",
        f"> {len(payload['items'])} câu hỏi Hóa 10 (6 câu chuẩn + 4 ca khó: ngữ cảnh thiếu · "
        "distractor đứng đầu · buộc suy luận ngoài ngữ cảnh) · giám khảo **{model}** · tự viết "
        "(không dùng thư viện ragas). Tái lập: `python -m eval.ragas_eval`.\n".replace(
            "{model}", payload["model"]
        ),
        "| Metric | Score | Benchmark | Đạt |",
        "|---|---:|---:|:--:|",
    ]
    for k in b:
        ok = "✅" if agg[k] >= b[k] else "⚠️"
        lines.append(f"| {labels[k]} | **{agg[k]:.2f}** | > {b[k]:.2f} | {ok} |")
    lines.append("\n## Chi tiết từng câu\n")
    lines.append("| Câu hỏi | Faith | Rel | CtxP | CtxR |")
    lines.append("|---|---:|---:|---:|---:|")
    for it in payload["items"]:
        lines.append(f"| {it['question'][:48]}… | {it['faithfulness']:.2f} | {it['answer_relevance']:.2f} "
                     f"| {it['context_precision']:.2f} | {it['context_recall']:.2f} |")
    return "\n".join(lines)


def main() -> None:
    print(f"Chấm RAGAS {len(GOLD)} câu (LLM judge, temp=0)…")
    payload = evaluate()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "report.md").write_text(_report_md(payload), encoding="utf-8")
    print("\nAggregate:", {k: f"{v:.2f}" for k, v in payload["aggregate"].items()})
    print(f"→ {OUT_DIR/'results.json'}\n→ {OUT_DIR/'report.md'}")


if __name__ == "__main__":
    main()
