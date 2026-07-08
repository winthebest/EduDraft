"""Citation khung (Method B) — gắn nguồn theo hoạt động, lọc ngưỡng, degrade khi rỗng."""
from src.rag.schemas import SearchResult
from src.services import citations


def _res(text, score, filename="sgk.md", heading="Bài 1"):
    return SearchResult(text=text, score=score, filename=filename, heading=heading)


def test_attach_filters_by_threshold_and_attaches_per_field(monkeypatch):
    proc = [
        {"phase_id": "hd1", "muc_tieu": "Hiểu axit", "noi_dung": "Định nghĩa axit-bazơ", "san_pham": "Bảng"},
        {"phase_id": "hd2", "noi_dung": ""},  # không ô nào có nội dung -> bỏ qua
    ]
    monkeypatch.setattr(citations, "embed_queries", lambda qs: [[0.0] * 4 for _ in qs])
    # 1 trên ngưỡng (0.8), 1 dưới ngưỡng (0.3) -> chỉ giữ cái trên, cho MỖI ô.
    monkeypatch.setattr(
        citations.rag_vector_store,
        "query_chunks",
        lambda *a, **k: [_res("Axit là chất...", 0.8), _res("Ngoài lề", 0.3)],
    )

    citations.attach_activity_sources(proc, project_id=1)

    sbf = proc[0]["sources_by_field"]
    assert set(sbf.keys()) == {"muc_tieu", "noi_dung", "san_pham"}  # 3 ô đều có nguồn riêng
    assert len(sbf["noi_dung"]) == 1
    assert sbf["noi_dung"][0]["score"] == 0.8
    assert sbf["noi_dung"][0]["filename"] == "sgk.md"
    assert "sources_by_field" not in proc[1]  # hoạt động trống -> không gắn


def test_build_parts_bolds_matching_sentence_and_preserves_text():
    text = "Nguyên tử gồm hạt nhân và vỏ. Trời hôm nay đẹp. Vỏ chứa electron mang điện âm."
    q = citations._content_tokens("vỏ nguyên tử chứa electron hạt nhân")
    parts = citations._build_parts(text, q)
    # Ghép lại đúng text gốc (không lệch ký tự).
    assert "".join(p["text"] for p in parts) == text
    # Có tô đậm, và câu lạc đề ("Trời hôm nay đẹp") KHÔNG nằm trong phần hit.
    hit_text = "".join(p["text"] for p in parts if p["hit"])
    assert hit_text  # có ít nhất 1 câu được tô
    assert "Trời hôm nay đẹp" not in hit_text
    assert "electron" in hit_text or "hạt nhân" in hit_text


def test_build_parts_no_match_returns_single_plain_part():
    parts = citations._build_parts("Một đoạn không liên quan gì.", {"xyz", "abc"})
    assert parts == [{"text": "Một đoạn không liên quan gì.", "hit": False}]


def test_judge_attaches_verdict_per_source(monkeypatch):
    proc = [
        {
            "muc_tieu": "Hiểu khái niệm axit",
            "sources_by_field": {
                "muc_tieu": [{"text": "Axit là chất cho proton."}, {"text": "Trời hôm nay đẹp."}],
            },
        }
    ]
    monkeypatch.setattr(citations, "llm_available", lambda: True)
    monkeypatch.setattr(
        citations,
        "call_json",
        lambda system, prompt, model=None: {
            "results": [{"id": 0, "verdict": "supported"}, {"id": 1, "verdict": "unrelated"}]
        },
    )
    citations.judge_citation_faithfulness(proc)
    srcs = proc[0]["sources_by_field"]["muc_tieu"]
    assert srcs[0]["verdict"] == "supported"
    assert srcs[1]["verdict"] == "unrelated"


def test_judge_best_effort_on_llm_error(monkeypatch):
    proc = [{"muc_tieu": "x", "sources_by_field": {"muc_tieu": [{"text": "y"}]}}]
    monkeypatch.setattr(citations, "llm_available", lambda: True)

    def _boom(*a, **k):
        raise citations.LLMError("judge down")

    monkeypatch.setattr(citations, "call_json", _boom)
    citations.judge_citation_faithfulness(proc)  # không raise
    assert "verdict" not in proc[0]["sources_by_field"]["muc_tieu"][0]


def test_attach_is_best_effort_on_embed_error(monkeypatch):
    proc = [{"phase_id": "hd1", "noi_dung": "abc"}]

    def _boom(_qs):
        raise RuntimeError("embed down")

    monkeypatch.setattr(citations, "embed_queries", _boom)
    # Không raise, không gắn nguồn.
    citations.attach_activity_sources(proc, project_id=1)
    assert "sources" not in proc[0]


def test_summarize_khung_sources_dedupes_and_keeps_full_text():
    long_text = "x" * 400
    srcs = [
        {"filename": "a.md", "heading": "H", "text": long_text, "score": 0.7},
        {"filename": "a.md", "heading": "H", "text": long_text, "score": 0.7},  # trùng -> bỏ
        {"filename": "b.md", "heading": "K", "text": "ngắn", "score": 0.6},
    ]
    out = citations.summarize_khung_sources(srcs)
    assert len(out) == 2
    assert out[0]["text"] == long_text  # giữ đầy đủ (FE tự rút gọn + "Xem thêm")
