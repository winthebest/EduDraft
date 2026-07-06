"""Citation cho KHUNG giáo án (Method B — truy hồi ngược).

Sau khi sinh khung, với MỖI hoạt động ta lấy nội dung đã sinh (b) nội dung + a) mục tiêu +
c) sản phẩm) làm *query*, tìm ngược trong kho vector CỦA CHÍNH PROJECT ĐÓ những đoạn SGK gần
nhất về ngữ nghĩa -> đó là "các đoạn góp phần" (grounding). Gắn vào ``step['sources']`` để FE
hiện chip "Nguồn". Đây là tín hiệu grounding (gần nghĩa), KHÔNG phải bằng chứng nhân quả tuyệt đối.

Chi phí: gộp embed tất cả hoạt động vào 1 call (embed_queries) rồi query pgvector đã nạp sẵn —
KHÔNG re-embed tài liệu. Rất rẻ với text-embedding-v4 (free 1M token). RAG là phụ trợ: mọi lỗi
đều nuốt (best-effort) để không làm gãy lượt sinh khung.
"""

from __future__ import annotations

import json
import logging
import re

from src.config import get_settings
from src.rag import vector_store as rag_vector_store
from src.rag.embeddings import embed_queries
from src.rag.schemas import SearchResult
from src.services.llm import LLMError, call_json, llm_available
from src.services.rich_text import plain_if_rich

logger = logging.getLogger(__name__)

# Tô đậm câu KHỚP: đối chiếu từ khoá giữa nội dung đã sinh và từng câu của đoạn nguồn (lexical,
# KHÔNG tốn thêm embedding). Bôi đậm tối đa 2 câu có nhiều từ khoá chung nhất (ngưỡng ≥2 từ).
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_MAX_HIGHLIGHT_SENTENCES = 2
_MIN_TOKEN_OVERLAP = 2
# Hư từ tiếng Việt (bỏ khi so khớp để không "khớp" nhờ từ nối vô nghĩa).
_STOPWORDS = {
    "và",
    "của",
    "các",
    "là",
    "một",
    "cho",
    "với",
    "trong",
    "được",
    "có",
    "những",
    "để",
    "khi",
    "này",
    "đó",
    "thì",
    "mà",
    "ở",
    "ra",
    "vào",
    "lên",
    "hay",
    "hoặc",
    "như",
    "về",
    "theo",
    "trên",
    "dưới",
    "sau",
    "trước",
    "cũng",
    "đã",
    "sẽ",
    "bị",
    "làm",
    "gì",
    "nào",
    "thế",
    "rất",
    "không",
    "chưa",
    "còn",
    "nếu",
    "vì",
    "do",
    "bởi",
    "tại",
    "nên",
    "hơn",
    "đến",
    "từ",
    "bằng",
    "qua",
    "thành",
    "sự",
    "việc",
    "học",
    "sinh",
    "hs",
    "gv",
}
# Tách câu: giữ ranh giới liền mạch (union các span = đúng text gốc) để dựng lại không lệch.
_SENT_BOUNDARY_RE = re.compile(r"[.!?…]+\s+|\n+")


def _content_tokens(text: str) -> set[str]:
    """Tập từ khoá (bỏ hư từ, bỏ từ 1 ký tự) để đối chiếu lexical."""
    return {t for t in _TOKEN_RE.findall((text or "").lower()) if len(t) >= 2 and t not in _STOPWORDS}


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """Chia text thành các span câu LIỀN MẠCH (nối lại = text gốc), theo dấu . ! ? … / xuống dòng."""
    spans: list[tuple[int, int]] = []
    start = 0
    for m in _SENT_BOUNDARY_RE.finditer(text):
        spans.append((start, m.end()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _build_parts(text: str, query_tokens: set[str]) -> list[dict]:
    """Chia đoạn thành các mảnh {text, hit}: hit=True cho các câu khớp nhất với nội dung.

    Chọn tối đa 2 câu có nhiều từ khoá chung nhất (≥ _MIN_TOKEN_OVERLAP). Không câu nào đạt
    -> trả 1 mảnh không tô đậm (vẫn hiện nguyên đoạn dài). Các mảnh liền kề cùng loại được gộp.
    """
    if not text:
        return []
    spans = _sentence_spans(text)
    if not query_tokens or not spans:
        return [{"text": text, "hit": False}]

    scored = []
    for i, (a, b) in enumerate(spans):
        overlap = len(_content_tokens(text[a:b]) & query_tokens)
        scored.append((overlap, i))
    # Top câu theo số từ khoá chung, chỉ giữ câu đạt ngưỡng.
    hits = {
        i for overlap, i in sorted(scored, reverse=True)[:_MAX_HIGHLIGHT_SENTENCES] if overlap >= _MIN_TOKEN_OVERLAP
    }
    if not hits:
        return [{"text": text, "hit": False}]

    parts: list[dict] = []
    for i, (a, b) in enumerate(spans):
        hit = i in hits
        seg = text[a:b]
        if parts and parts[-1]["hit"] == hit:
            parts[-1]["text"] += seg
        else:
            parts.append({"text": seg, "hit": hit})
    return parts


# Các ô (object) của 1 hoạt động được trích dẫn RIÊNG -> mỗi ô có nguồn + tô đậm của riêng nó.
_CITE_FIELDS = ("muc_tieu", "noi_dung", "san_pham")


def _field_query(step: dict, field: str) -> str:
    """Text thuần của MỘT ô (a/b/c) để làm câu truy vấn riêng cho ô đó."""
    v = plain_if_rich(step.get(field) or "")
    return v.strip() if isinstance(v, str) else ""


def _to_citation(result: SearchResult, query_tokens: set[str]) -> dict:
    """SearchResult -> dict citation cho FE. Gửi ĐOẠN ĐẦY ĐỦ + ``parts`` (mảnh tô đậm câu khớp)
    + vị trí (trang / thứ tự đoạn) để hiển thị 'Nguồn N · file · Trang X · Đoạn Y'."""
    text = (result.text or "").strip()
    meta = result.metadata or {}
    chunk_index = meta.get("chunk_index")
    return {
        "doc_id": result.doc_id,
        "filename": result.filename,
        "heading": result.heading,
        "page": meta.get("page"),
        # "Đoạn N" cho người dùng (1-based); None nếu chunk cũ chưa có metadata.
        "doan": (chunk_index + 1) if isinstance(chunk_index, int) else None,
        "text": text,
        "parts": _build_parts(text, query_tokens),
        "score": result.score,
    }


def attach_activity_sources(procedure: list[dict], *, project_id: int) -> None:
    """Gắn nguồn RIÊNG cho TỪNG Ô (a/b/c) của mỗi hoạt động vào ``step['sources_by_field']``.

    ``sources_by_field = {"muc_tieu": [...], "noi_dung": [...], "san_pham": [...]}`` — mỗi ô
    truy hồi ngược độc lập nên nguồn + phần tô đậm bám đúng ô đó (không gộp chung cả hoạt động).
    Best-effort: kho rỗng / embedding lỗi / project không tài liệu -> không gắn, KHÔNG raise.
    """
    if not procedure:
        return
    s = get_settings()
    top_k = s.rag_citation_top_k
    if top_k <= 0:
        return

    # (chỉ số hoạt động, tên ô, câu truy vấn) cho MỌI ô a/b/c có nội dung.
    targets = [
        (i, field, q) for i, step in enumerate(procedure) for field in _CITE_FIELDS if (q := _field_query(step, field))
    ]
    if not targets:
        return

    try:
        embeddings = embed_queries([q for *_, q in targets])  # gộp 1 call cho mọi ô
    except Exception as exc:  # noqa: BLE001 - RAG phụ trợ, lỗi -> không gắn nguồn
        logger.warning("citation: embed ô lỗi, bỏ qua trích dẫn: %s", exc, exc_info=True)
        return

    min_score = s.rag_citation_min_score
    for (idx, field, query), emb in zip(targets, embeddings):
        try:
            results = rag_vector_store.query_chunks(query, top_k=top_k, project_id=project_id, query_embedding=emb)
        except Exception as exc:  # noqa: BLE001 - 1 ô lỗi không kéo cả khung
            logger.warning("citation: query ô %s#%d lỗi: %s", field, idx, exc, exc_info=True)
            continue
        # Từ khoá của ĐÚNG ô -> tô đậm đúng câu trong đoạn nguồn được dùng cho ô đó.
        q_tokens = _content_tokens(query)
        cites = [_to_citation(r, q_tokens) for r in results if (r.score or 0.0) >= min_score]
        if cites:
            procedure[idx].setdefault("sources_by_field", {})[field] = cites


# --------------------------------------------------------------------------- #
# Chấm CĂN CỨ (faithfulness) — đoạn trích có HỖ TRỢ nội dung ô không (LLM-judge, batched)
# --------------------------------------------------------------------------- #
_VERDICTS = {"supported", "partial", "unrelated"}
_JUDGE_MAX_PASSAGE = 700  # cắt đoạn nguồn khi đưa vào judge để chặn phình token
_JUDGE_BATCH = 12  # số cặp (nội dung, nguồn) mỗi call judge
_JUDGE_SYSTEM = (
    "Bạn là trợ lý kiểm chứng CĂN CỨ cho giáo án. Với mỗi mục gồm 'noi_dung' (câu trong "
    "giáo án) và 'nguon' (đoạn trích SGK), hãy xác định đoạn trích có LÀM CĂN CỨ cho nội "
    "dung không. Chỉ trả về JSON, không giải thích ngoài JSON."
)


def _judge_batch(payload: list[dict]) -> dict[int, str]:
    """Gọi model đánh giá cho 1 lô cặp (id, noi_dung, nguon) -> {id: verdict}. Lỗi -> {}."""
    prompt = (
        "Với MỖI mục dưới đây, chấm 'verdict':\n"
        '- "supported": đoạn trích nêu đúng ý/thông tin của noi_dung.\n'
        '- "partial": có liên quan nhưng chỉ hỗ trợ một phần / thiếu ý chính.\n'
        '- "unrelated": không hỗ trợ / lạc đề.\n'
        'Trả JSON: {"results": [{"id": <số>, "verdict": "supported|partial|unrelated"}]}\n\n'
        + json.dumps(payload, ensure_ascii=False)
    )
    try:
        data = call_json(_JUDGE_SYSTEM, prompt, model=get_settings().resolved_evaluator_model)
    except LLMError as exc:
        logger.warning("citation-judge: model lỗi, bỏ qua chấm căn cứ: %s", exc)
        return {}
    out: dict[int, str] = {}
    for r in data.get("results") or []:
        try:
            vid = int(r.get("id"))
        except (TypeError, ValueError):
            continue
        verdict = str(r.get("verdict", "")).strip().lower()
        if verdict in _VERDICTS:
            out[vid] = verdict
    return out


def judge_citation_faithfulness(procedure: list[dict]) -> None:
    """Gắn ``source['verdict']`` (supported/partial/unrelated) cho từng nguồn của mỗi ô.

    Batched: gộp nhiều cặp (nội dung ô, đoạn nguồn) vào ít call model đánh giá (rẻ). Best-effort:
    tắt cờ / không key / LLM lỗi -> bỏ qua (FE ẩn badge). Blocking (LLM) -> gọi trong threadpool.
    """
    if not procedure or not get_settings().rag_citation_judge or not llm_available():
        return
    # Thu thập tham chiếu tới từng dict nguồn kèm (nội dung ô, đoạn nguồn đã cắt).
    refs: list[dict] = []
    payload: list[dict] = []
    for step in procedure:
        sbf = step.get("sources_by_field") or {}
        for field, cites in sbf.items():
            claim = plain_if_rich(step.get(field) or "")
            claim = claim.strip() if isinstance(claim, str) else ""
            if not claim:
                continue
            for src in cites or []:
                payload.append(
                    {"id": len(refs), "noi_dung": claim, "nguon": (src.get("text") or "")[:_JUDGE_MAX_PASSAGE]}
                )
                refs.append(src)
    if not refs:
        return
    for start in range(0, len(payload), _JUDGE_BATCH):
        verdicts = _judge_batch(payload[start : start + _JUDGE_BATCH])
        for vid, verdict in verdicts.items():
            if 0 <= vid < len(refs):
                refs[vid]["verdict"] = verdict


def summarize_khung_sources(sources: list[dict]) -> list[dict]:
    """Method C (degrade) — danh sách nguồn RAG đã đưa vào sinh khung, để FE hiện panel
    'Nguồn của khung' khi từng hoạt động không có trích dẫn riêng. Dedup theo đoạn, giữ
    text đầy đủ (FE gộp theo tài liệu + rút gọn)."""
    out: list[dict] = []
    seen: set[tuple] = set()
    for src in sources or []:
        text = (src.get("text") or "").strip()
        key = (src.get("filename", ""), src.get("heading", ""), text[:80])
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "doc_id": src.get("doc_id"),
                "filename": src.get("filename", ""),
                "heading": src.get("heading", ""),
                "text": text,
                "score": src.get("score", 0.0),
            }
        )
    return out
