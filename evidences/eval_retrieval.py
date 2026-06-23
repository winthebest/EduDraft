"""Eval RAG retrieval THẬT (Voyage + Chroma) — không monkeypatch.

Mục đích: đo xem retrieve 4 bucket có nổi đúng nội dung từng mục giáo án 5512 không,
và kho có cách ly theo project_id không. Test pytest đang monkeypatch retrieve_documents
nên RAG trả [] -> không đo được chất lượng thật. Script này nạp 2 bài SGK Hóa 10 đã OCR,
embed thật bằng Voyage, rồi in chunk lấy được theo bucket để CHẤM TAY (recall@k).

Chạy:  python -m evidences.eval_retrieval
Cần:   VOYAGE_API_KEY trong .env (tốn vài call Voyage nhỏ + ghi ./data/chroma).
"""
from __future__ import annotations

import time
from pathlib import Path

from src.rag.retriever import _BUCKETS, build_query, ensure_ingested, retrieve_sources

ROOT = Path(__file__).resolve().parents[1]

# Voyage free tier = 3 RPM (chưa thêm payment) -> giãn ≥21s mỗi call để không dính 429.
_RPM_GAP_S = 22.0


def _throttled(fn, *args, **kwargs):
    """Gọi fn, giãn nhịp cho Voyage 3 RPM; dính 429 thì chờ 65s rồi thử lại 1 lần."""
    time.sleep(_RPM_GAP_S)
    try:
        return fn(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001 - eval script, muốn thấy lỗi rõ
        if "RateLimit" in type(exc).__name__ or "rate" in str(exc).lower():
            print("  …dính rate-limit, chờ 65s rồi thử lại")
            time.sleep(65)
            return fn(*args, **kwargs)
        raise

# Project_id giả lập (đủ lớn để không đụng dữ liệu thật). Mỗi bài 1 project -> kiểm cách ly.
LESSONS = [
    {
        "project_id": 90101,
        "ocr_file": "Bài_2_ocr.md",
        "context": {
            "title": "Thành phần của nguyên tử",
            "unit_topic": "Cấu tạo nguyên tử",
            "key_concepts": ["proton", "neutron", "electron", "hạt nhân", "vỏ nguyên tử"],
        },
    },
    {
        "project_id": 90102,
        "ocr_file": "bai7_ocr.md",
        "context": {
            "title": "Xu hướng biến đổi tính chất của các nguyên tố trong chu kì và nhóm",
            "unit_topic": "Bảng tuần hoàn các nguyên tố hóa học",
            "key_concepts": [
                "bán kính nguyên tử",
                "độ âm điện",
                "tính kim loại",
                "tính phi kim",
                "tính acid base của oxide hydroxide",
            ],
        },
    },
]


def _load_doc(project_id: int, ocr_file: str) -> dict:
    path = ROOT / ocr_file
    return {
        "id": project_id,
        "project_id": project_id,
        "filename": ocr_file,
        "content": path.read_text(encoding="utf-8"),
        "metadata": {"source_path": str(path)},
    }


def _snippet(text: str, n: int = 160) -> str:
    flat = " ".join(text.split())
    return flat[:n] + ("…" if len(flat) > n else "")


def main() -> None:
    print("# Eval RAG retrieval (Voyage + Chroma, THẬT)\n")

    # 1) Pha INGEST: nạp từng bài dưới project_id riêng (embed thật, cache vào Chroma đĩa).
    #    Đã có trong store -> ensure_ingested bỏ qua (không tốn call).
    for lesson in LESSONS:
        doc = _load_doc(lesson["project_id"], lesson["ocr_file"])
        _throttled(ensure_ingested, [doc], project_id=lesson["project_id"])
        print(f"- Đã ingest `{lesson['ocr_file']}` -> project_id={lesson['project_id']}")
    print()

    # 2) Retrieve cho từng bài, in theo bucket để chấm tay.
    for lesson in LESSONS:
        ctx = lesson["context"]
        pid = lesson["project_id"]
        print(f"\n## project_id={pid} — {ctx['title']}")
        print(f"Query nền: `{build_query(ctx)}`\n")

        sources = _throttled(retrieve_sources, ctx, project_id=pid, top_k=3)
        # to_source_chunk() là dict PHẲNG: content_type/filename/heading ở top-level.
        ct_counts: dict[str, int] = {}
        for s in sources:
            ct_counts[s.get("content_type", "?")] = ct_counts.get(s.get("content_type", "?"), 0) + 1

        print(f"Tổng chunk lấy được (đã dedup): **{len(sources)}**")
        print(f"Phân bố content_type: {ct_counts}")
        for bucket_name, cfg in _BUCKETS.items():
            cts = ", ".join(cfg["content_types"])
            hits = [s for s in sources if s.get("content_type") in cfg["content_types"]]
            print(f"\n### bucket `{bucket_name}` (content_type: {cts}) — {len(hits)} hit")
            for s in hits:
                print(f"  - [{s.get('content_type','?')}] score={s.get('score'):.3f} "
                      f"heading={s.get('heading','-')!r}\n"
                      f"    {_snippet(s.get('text',''))}")

        # 3) Cách ly: chunk lấy được phải thuộc đúng file của project này.
        wrong = [s for s in sources if s.get("filename") not in (None, "", lesson["ocr_file"])]
        print(f"\n_Cách ly project: {len(wrong)} chunk nghi rò rỉ từ file khác "
              f"(kỳ vọng 0). File nguồn: {sorted({s.get('filename') for s in sources})}_")


if __name__ == "__main__":
    main()
