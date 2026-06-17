#!/usr/bin/env python3
"""Lưu lại "PR Reviewer Guide" do bot Phoenix Mentor đăng trên các PR vào repo.

Bot đăng guide dưới dạng comment trên GitHub — comment có thể bị trôi/sửa/mất.
Script này kéo các comment đó qua GitHub API (dùng `gh` CLI) rồi lưu thành file
markdown trong `docs/reviews/` để giữ lại làm hồ sơ (deliverable / journal).

Yêu cầu: đã cài `gh` và `gh auth login` (script dựa vào auth của gh).

Cách dùng:
    python scripts/save_reviews.py            # quét TẤT CẢ PR (backfill toàn bộ)
    python scripts/save_reviews.py 19          # chỉ PR #19
    python scripts/save_reviews.py 18 19 20    # vài PR cụ thể
    PHOENIX_BOT=phoenix-mentor python scripts/save_reviews.py   # chỉ định tên bot

Lọc comment được coi là "guide" nếu:
  - tác giả chứa chuỗi bot (mặc định "phoenix", chỉnh qua --bot / env PHOENIX_BOT), HOẶC
  - nội dung chứa một trong các mốc nhận diện (mặc định "reviewer guide").
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "reviews"
DEFAULT_BOT = os.environ.get("PHOENIX_BOT", "phoenix")
# Mốc nhận diện guide trong nội dung comment (lower-case, khớp 1 trong số này là đủ).
GUIDE_MARKERS = ("reviewer guide", "pr reviewer guide", "pr review guide")


def gh(*args: str) -> str:
    """Gọi `gh` CLI, trả về stdout. Thoát chương trình nếu gh lỗi/không có."""
    try:
        res = subprocess.run(
            ["gh", *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError:
        sys.exit("✗ Không tìm thấy `gh`. Cài GitHub CLI rồi chạy `gh auth login`.")
    except subprocess.CalledProcessError as e:
        sys.exit(f"✗ Lệnh gh lỗi: gh {' '.join(args)}\n{e.stderr.strip()}")
    return res.stdout


def repo_slug() -> str:
    """Lấy 'owner/repo' của repo hiện tại."""
    return gh("repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner").strip()


def list_pr_numbers() -> list[int]:
    """Tất cả PR (mọi trạng thái), mới nhất trước."""
    out = gh("pr", "list", "--state", "all", "--limit", "500", "--json", "number")
    return [pr["number"] for pr in json.loads(out)]


def pr_meta(slug: str, number: int) -> dict:
    out = gh("api", f"repos/{slug}/pulls/{number}")
    return json.loads(out)


def issue_comments(slug: str, number: int) -> list[dict]:
    """Comment dạng hội thoại trên PR (bot thường đăng guide ở đây)."""
    out = gh("api", "--paginate", f"repos/{slug}/issues/{number}/comments")
    return json.loads(out)


def is_guide(comment: dict, bot: str) -> bool:
    author = (comment.get("user") or {}).get("login", "").lower()
    body = (comment.get("body") or "").lower()
    by_bot = bot.lower() in author
    by_content = any(m in body for m in GUIDE_MARKERS)
    # Nếu chỉ định đúng tên bot: chỉ cần đúng tác giả. Nếu không, dựa vào nội dung.
    return by_bot or by_content


def save_pr(slug: str, number: int, bot: str) -> bool:
    """Lưu guide của 1 PR. Trả về True nếu tìm thấy & lưu được."""
    comments = issue_comments(slug, number)
    guides = [c for c in comments if is_guide(c, bot)]
    if not guides:
        return False

    meta = pr_meta(slug, number)
    title = meta.get("title", "")
    pr_url = meta.get("html_url", "")
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")

    lines = [
        f"# PR Reviewer Guide — PR #{number}: {title}",
        "",
        f"> PR: {pr_url}  ",
        f"> Lưu lúc: {now} bằng `scripts/save_reviews.py`  ",
        f"> Số guide tìm thấy: {len(guides)}",
        "",
    ]
    for i, c in enumerate(guides, 1):
        author = (c.get("user") or {}).get("login", "?")
        created = c.get("created_at", "")
        url = c.get("html_url", "")
        if len(guides) > 1:
            lines.append(f"## Guide {i} — {author} ({created})")
            lines.append("")
        else:
            lines.append(f"*Tác giả: {author} · {created} · [comment gốc]({url})*")
            lines.append("")
        lines.append((c.get("body") or "").strip())
        lines.append("")
        lines.append("---")
        lines.append("")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"PR-{number}.md").write_text("\n".join(lines), encoding="utf-8")
    return True


def write_index(saved: list[int], slug: str) -> None:
    lines = [
        "# PR Reviewer Guides (lưu từ Phoenix Mentor)",
        "",
        f"Repo: `{slug}` · Cập nhật: "
        f"{datetime.now(timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M')}",
        "",
        "| PR | File |",
        "|----|------|",
    ]
    for n in sorted(saved, reverse=True):
        lines.append(f"| #{n} | [PR-{n}.md](PR-{n}.md) |")
    lines.append("")
    (OUT_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Lưu PR Reviewer Guide của Phoenix Mentor.")
    ap.add_argument("prs", nargs="*", type=int, help="Số PR cần lưu (bỏ trống = tất cả).")
    ap.add_argument("--bot", default=DEFAULT_BOT, help="Chuỗi khớp tên bot (mặc định 'phoenix').")
    args = ap.parse_args()

    slug = repo_slug()
    targets = args.prs or list_pr_numbers()
    if not targets:
        sys.exit("Không có PR nào để xử lý.")

    print(f"Repo: {slug} · Bot filter: '{args.bot}' · {len(targets)} PR cần quét")
    saved, existing = [], _existing_saved()
    for n in targets:
        try:
            ok = save_pr(slug, n, args.bot)
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001 - báo lỗi từng PR, không dừng cả batch
            print(f"  PR #{n}: lỗi — {e}")
            continue
        if ok:
            saved.append(n)
            print(f"  PR #{n}: ✓ đã lưu docs/reviews/PR-{n}.md")
        else:
            print(f"  PR #{n}: — không có guide")

    all_saved = sorted(set(saved) | existing)
    if all_saved:
        write_index(all_saved, slug)
    print(f"\nXong. Lần này lưu {len(saved)} guide · tổng cộng {len(all_saved)} file trong docs/reviews/")


def _existing_saved() -> set[int]:
    """Các PR đã có file lưu từ trước (để mục lục không mất khi chạy lẻ 1 PR)."""
    if not OUT_DIR.exists():
        return set()
    found = set()
    for p in OUT_DIR.glob("PR-*.md"):
        m = re.match(r"PR-(\d+)\.md$", p.name)
        if m:
            found.add(int(m.group(1)))
    return found


if __name__ == "__main__":
    main()
