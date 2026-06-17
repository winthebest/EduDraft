# PR Reviewer Guide — PR #3: feat(rag): rag-pipeline

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/3  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-12T15:37:59Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/3#issuecomment-4692751670)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 2 🔵🔵⚪⚪⚪</td></tr>
<tr><td>🧪&nbsp;<strong>No relevant tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>No security concerns identified</strong></td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/3/files#diff-a0846167df793d2ad25f76bdaa7b542fbba020d9402e71c3707fc2d0bba2abf0R53-R53'><strong>Incorrect Chunk Indexing</strong></a>

The `chunk_index` is calculated using `len(chunks)`, which represents the total number of chunks across all documents processed in the loop, rather than the index of the chunk within its specific parent document. This makes it impossible to reconstruct or order chunks correctly for a single document if multiple documents are passed to `chunk_documents`.
</summary>

```python
chunk_index=len(chunks),
```

</details>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/3/files#diff-a0846167df793d2ad25f76bdaa7b542fbba020d9402e71c3707fc2d0bba2abf0R46-R67'><strong>Redundant Object Creation</strong></a>

The code creates a `RagChunk` object, then immediately creates a second identical `RagChunk` object using the first one's attributes just to set the `id`. This is inefficient. The ID should be calculated and assigned to the first object directly or via a `replace` call.
</summary>

```python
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

</td></tr>
</table>

---
