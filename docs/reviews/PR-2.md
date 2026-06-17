# PR Reviewer Guide — PR #2: Develop

> PR: https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/2  
> Lưu lúc: 2026-06-17 14:13 bằng `scripts/save_reviews.py`  
> Số guide tìm thấy: 1

*Tác giả: phoenix-mentor[bot] · 2026-06-12T08:31:46Z · [comment gốc](https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/2#issuecomment-4689148057)*

## PR Reviewer Guide 🔍

Here are some key observations to aid the review process:

<table>
<tr><td>⏱️&nbsp;<strong>Estimated effort to review</strong>: 5 🔵🔵🔵🔵🔵</td></tr>
<tr><td>🧪&nbsp;<strong>PR contains tests</strong></td></tr>
<tr><td>🔒&nbsp;<strong>Security concerns</strong><br><br>

No. The PR primarily introduces scaffolding for a lesson planning tool. While it includes authentication routes and database models, the provided diff segments do not show immediate vulnerabilities like hardcoded secrets or SQL injection (SQLAlchemy ORM is used). However, the `_search_csv` function in `core.py` reads local CSV files based on a configuration map; ensure that the `domain` input in the `search` function is strictly validated against `CSV_CONFIG` keys to prevent potential path traversal if `domain` were ever derived directly from user input.</td></tr>
<tr><td>⚡&nbsp;<strong>Recommended focus areas for review</strong><br><br>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/2/files#diff-fc0ef64b2a35e8cedcc2c44b78bfd854990c31c4d72e56ccd97b73d89dcf9021R61-R65'><strong>Potential Division by Zero</strong></a>

In the `total_duration` function, if the `procedure` list contains items where `duration_minutes` is not a valid integer string or is missing, the `int()` conversion might fail. More importantly, in `run_checklist`, if `total` is 0, `d_status` is set to 'fail', but there is no check if `context.get("duration_minutes")` is zero or None before performing calculations, which could lead to logic errors in duration validation.
</summary>

```python

def total_duration(draft: dict[str, Any]) -> int:
    return sum(int(s.get("duration_minutes") or 0) for s in draft.get("procedure", []))



```

</details>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/2/files#diff-597bdebd2bfb8f03d7ab9678b99c1cffbf21d9c61db188b3f422662f7e578988R182-R188'><strong>Search Result Scoring</strong></a>

The `_search_csv` function filters results with `score > 0`. In BM25, depending on the corpus size and query terms, valid results might occasionally have very low scores. Additionally, if the CSV files are missing or empty, the `fit` method of `BM25` returns early, but `score` will still attempt to iterate over an empty corpus, which is safe but might return unexpected empty lists to the UI generator without clear error handling.
</summary>

```python
for idx, score in ranked[:max_results]:
    if score > 0:
        row = data[idx]
        results.append({col: row.get(col, "") for col in output_cols if col in row})

return results

```

</details>

<details><summary><a href='https://github.com/AI20K-Build-Cohort-2/C2-App-019/pull/2/files#diff-7f969287e1f979f3c9f08100fb551da740f694e18b69a5c10089fb7c8f8bb70cR128-R156'><strong>Blocking API Call</strong></a>

The `/generate` endpoint is a synchronous (blocking) call that executes a LangGraph generator. Since LLM operations and graph traversals can take significant time (often exceeding standard gateway timeouts of 30-60s), this should ideally be an asynchronous task (using BackgroundTasks or a task queue) to prevent hanging connections and 504 Gateway Timeout errors.
</summary>

```python
documents = [
    {"id": d.id, "filename": d.filename, "content": d.content}
    for d in repositories.list_documents(db, project_id)
]

started = time.perf_counter()
result = run_generator(_build_context(project), documents)
elapsed = round(time.perf_counter() - started, 2)

repositories.upsert_draft(
    db,
    project_id,
    content_json=result["draft"],
    checklist_json=result["checklist"],
    source_chunks_json=result["source_chunks"],
)
if project.status == "exported":
    repositories.update_project(db, project, {"status": "draft"})

return GenerateResponse(
    project_id=project_id,
    draft=result["draft"],
    checklist=result["checklist"],
    source_chunks=result["source_chunks"],
    warnings=result["warnings"],
    used_mock=result["used_mock"],
    elapsed_seconds=elapsed,
)


```

</details>

</td></tr>
</table>

---
