"""RAG-lite: chunk theo heading/đoạn + truy xuất bằng keyword matching (ADR-003).

Không embedding, không vector DB — đủ để demo grounding cho MVP. Đường nâng cấp:
thay hàm `retrieve` bằng semantic search mà không đổi phần còn lại.
"""
from __future__ import annotations

import re
from typing import Any

_WORD_RE = re.compile(r"\w+", re.UNICODE)
# Stopword tiếng Việt tối thiểu để keyword match bớt nhiễu
_STOP = {
    "và", "là", "của", "các", "có", "cho", "trong", "với", "được", "một",
    "những", "này", "đó", "khi", "để", "theo", "về", "thì", "ở", "đến",
}


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _WORD_RE.findall(text)]


def chunk_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chia mỗi document thành chunk theo heading markdown; không có thì theo đoạn."""
    chunks: list[dict[str, Any]] = []
    for doc in documents:
        filename = doc.get("filename", "")
        doc_id = doc.get("id")
        content = doc.get("content", "") or ""
        heading = ""
        buf: list[str] = []

        def flush() -> None:
            text = "\n".join(buf).strip()
            if text:
                chunks.append(
                    {"doc_id": doc_id, "filename": filename, "heading": heading, "text": text}
                )

        for line in content.splitlines():
            if line.lstrip().startswith("#"):
                flush()
                buf = []
                heading = line.lstrip("#").strip()
            elif line.strip() == "" and buf:
                flush()
                buf = []
            else:
                buf.append(line)
        flush()
    return chunks


def build_query(context: dict[str, Any]) -> str:
    """Ghép các trường ngữ cảnh thành truy vấn keyword."""
    parts = [
        context.get("title", ""),
        context.get("unit_topic", ""),
        " ".join(context.get("key_concepts", []) or []),
        " ".join(context.get("objectives", []) or []),
    ]
    return " ".join(p for p in parts if p)


def retrieve(
    chunks: list[dict[str, Any]], query: str, top_k: int = 4
) -> list[dict[str, Any]]:
    """Chấm điểm chunk theo số lần xuất hiện token truy vấn, trả top_k."""
    q_terms = {t for t in _tokens(query) if t not in _STOP and len(t) > 1}
    if not q_terms or not chunks:
        return []

    scored: list[dict[str, Any]] = []
    for chunk in chunks:
        c_tokens = _tokens(chunk["text"] + " " + chunk.get("heading", ""))
        if not c_tokens:
            continue
        hits = sum(1 for t in c_tokens if t in q_terms)
        if hits == 0:
            continue
        score = hits / (len(c_tokens) ** 0.5)  # chuẩn hóa nhẹ theo độ dài
        scored.append({**chunk, "score": round(score, 4)})

    scored.sort(key=lambda c: c["score"], reverse=True)
    return scored[:top_k]
