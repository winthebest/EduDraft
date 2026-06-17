# PR Reviewer Guide — PR #7: fix(rag): address chunk indexing and draft upsert

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/7  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-12T16:37:12Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/7#issuecomment-4693250888)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 2 🔵🔵⚪⚪⚪</td></tr>
<tr><td>🧪&nbsp;<strong>No relevant tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>No security concerns identified</strong></td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/7/files#diff-11c6960a5068cd77ce68df35280203c5a2994ab73fdd91adbdea1e569071ebdaR110-R119'><strong>Redundant Commit</strong></a>

In `upsert_draft`, if an existing draft is found, the function performs a `db.commit()` and returns immediately. However, the logic below also handles the creation and a final `db.commit()`. While not a bug, the early return makes the function flow harder to follow and results in duplicate commit/refresh logic.
</summary>

```python
if draft is not None:
    _apply_draft_payload(
        draft,
        content_json,
        checklist_json,
        source_chunks_json,
    )
    db.commit()
    db.refresh(draft)
    return draft
```

</details>

</td></tr>
</table>

---
