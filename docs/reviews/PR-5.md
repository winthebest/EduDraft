# PR Reviewer Guide — PR #5: Feature/rag chunking clean v2

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/5  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-12T16:15:09Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/5#issuecomment-4693054454)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 3 🔵🔵🔵⚪⚪</td></tr>
<tr><td>🧪&nbsp;<strong>PR contains tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>Security concerns</strong><br><br>

No. The PR introduces vector database integration and chunking logic. It uses standard libraries and does not appear to expose secrets or introduce common injection vulnerabilities. The file reading in `load_source_documents` is restricted to `.md` files within a specified directory.</td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/5/files#diff-a0846167df793d2ad25f76bdaa7b542fbba020d9402e71c3707fc2d0bba2abf0R42-R67'><strong>Logic Error</strong></a>

The `chunk_documents` function contains a nested `flush` function that creates a `RagChunk` and then immediately creates another `RagChunk` using the first one as input. This results in the `chunk_index` being incremented incorrectly because `len(chunks)` is evaluated before the second append, but the logic is redundant and confusing.
</summary>

```python
def flush() -> None:
    text = "\n".join(buf).strip()
    if not text:
        return
    chunk = RagChunk(
        id="",
        project_id=doc.project_id,
        doc_id=doc.id,
        filename=doc.filename,
        heading=heading,
        text=text,
        chunk_index=len(chunks),
        metadata=doc.metadata,
    )
    chunks.append(
        RagChunk(
            id=stable_chunk_id(chunk),
            project_id=chunk.project_id,
            doc_id=chunk.doc_id,
            filename=chunk.filename,
            heading=chunk.heading,
            text=chunk.text,
            chunk_index=chunk.chunk_index,
            metadata=chunk.metadata,
        )
    )
```

</details>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/5/files#diff-a0846167df793d2ad25f76bdaa7b542fbba020d9402e71c3707fc2d0bba2abf0R53-R53'><strong>Potential Bug</strong></a>

The `chunk_documents` function uses `len(chunks)` to assign `chunk_index`. However, if multiple documents are passed to the function, the `chunk_index` will be global across all documents rather than resetting per document, which might break logic expecting per-document indexing.
</summary>

```python
chunk_index=len(chunks),
```

</details>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/5/files#diff-11c6960a5068cd77ce68df35280203c5a2994ab73fdd91adbdea1e569071ebdaR95-R105'><strong>Concurrency Issue</strong></a>

In `upsert_draft`, the code attempts to handle an `IntegrityError` by rolling back and retrying. However, it does not use a sub-transaction (savepoint). In some DB backends like PostgreSQL, once an exception occurs, the entire transaction is aborted, and subsequent operations in the same session will fail unless a proper savepoint or fresh transaction is used.
</summary>

```python
try:
    db.commit()
except IntegrityError:
    db.rollback()
    draft = get_draft(db, project_id)
    if draft is None:
        raise
    draft.content_json = content_json
    draft.checklist_json = checklist_json
    draft.source_chunks_json = source_chunks_json
    db.commit()
```

</details>

</td></tr>
</table>

---
