from src.rag.chunking import chunk_documents


def test_chunk_documents_splits_markdown_headings():
    chunks = chunk_documents(
        [
            {
                "id": 1,
                "filename": "sgk.md",
                "content": "# Axit\nAxit lam quy tim hoa do.\n\n# Bazo\nBazo lam quy tim hoa xanh.",
            }
        ]
    )

    assert len(chunks) == 2
    assert chunks[0].heading == "Axit"
    assert chunks[0].id

