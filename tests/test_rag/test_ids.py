from src.rag.ids import stable_chunk_id


def test_stable_chunk_id_is_deterministic():
    chunk = {"doc_id": 1, "filename": "a.md", "heading": "A", "chunk_index": 0, "text": "hello"}

    assert stable_chunk_id(chunk) == stable_chunk_id(chunk)

