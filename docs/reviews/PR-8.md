# PR Reviewer Guide — PR #8: refactor(draft): simplify upsert commit flow

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/8  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-12T16:42:37Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/8#issuecomment-4693290642)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 2 🔵🔵⚪⚪⚪</td></tr>
<tr><td>🧪&nbsp;<strong>No relevant tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>No security concerns identified</strong></td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/8/files#diff-11c6960a5068cd77ce68df35280203c5a2994ab73fdd91adbdea1e569071ebdaR110-R141'><strong>Missing Commit</strong></a>

The refactored `upsert_draft` function removes the `db.commit()` call that was present in the original code. While `db.flush()` persists changes to the database buffers, without a final commit, the changes to the `Draft` object (especially in the `else` block or after the `IntegrityError` recovery) may not be persisted to the database if the caller expects this function to handle the transaction lifecycle.
</summary>

```python
if draft is None:
    draft = _apply_draft_payload(
        Draft(project_id=project_id),
        content_json,
        checklist_json,
        source_chunks_json,
    )

    try:
        with db.begin_nested():
            db.add(draft)
            db.flush()
    except IntegrityError:
        draft = get_draft(db, project_id)

        if draft is None:
            raise

        _apply_draft_payload(
            draft,
            content_json,
            checklist_json,
            source_chunks_json,
        )
else:
    _apply_draft_payload(
        draft,
        content_json,
        checklist_json,
        source_chunks_json,
    )

```

</details>

</td></tr>
</table>

---
