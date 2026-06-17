# PR Reviewer Guide — PR #9: fix chromaDB

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/9  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-13T02:32:06Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/9#issuecomment-4697175641)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 2 🔵🔵⚪⚪⚪</td></tr>
<tr><td>🧪&nbsp;<strong>PR contains tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>No security concerns identified</strong></td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/9/files#diff-46a674a6e86771e51b52ce2081597850d6274c4898e6ae437d065cdceeffd6a7R64-R68'><strong>Potential Performance Issue</strong></a>

The code sets `n_results` to the maximum of `top_k` and the number of `allowed_ids` (which could be the entire document set). If the document set is large, Chroma will perform a high-K nearest neighbor search and return a large amount of data over the network/memory, only for the code to manually filter it down to `top_k` in Python. This defeats the purpose of efficient vector indexing.
</summary>

```python
if allowed_ids:
    try:
        n_results = min(max(top_k, len(allowed_ids)), collection.count())
    except Exception:
        n_results = max(top_k, len(allowed_ids))
```

</details>

</td></tr>
</table>

---
