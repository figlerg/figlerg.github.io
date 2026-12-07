#!/usr/bin/env python3
"""Publish a Markdown file as a blog post on figlerg.github.io.

Usage (from anywhere):
    python bin/publish_post.py path/to/my-post.md

What it does, and nothing more:
  1. Reads your file. The first line starting with "# " is the title.
  2. Puts the rest of the file, unchanged, into _posts/YYYY-MM-DD-<slug>.md
     with a small header (title, date) that Jekyll needs. The file can live
     anywhere; if it is already in _posts/ with a date in its name, it is
     converted in place.
  3. Shows you what it will do and asks for confirmation.
  4. git add, git commit, git push to main. GitHub Actions then rebuilds
     the site; the post is live a few minutes later.

The text of your post is never modified. Only the Python standard library
and git are used.
"""

import datetime
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
POSTS = REPO / "_posts"
BRANCH = "main"


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "post"


def git(*args):
    print("$ git", " ".join(args))
    subprocess.run(["git", *args], cwd=REPO, check=True)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python bin/publish_post.py path/to/post.md")

    source = Path(sys.argv[1]).expanduser().resolve()
    if not source.is_file():
        sys.exit(f"File not found: {source}")

    lines = source.read_text(encoding="utf-8").splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        sys.exit("This file already starts with a '---' header, so it looks published already.")

    # Find the title: first line that starts with "# ".
    title = None
    for i, line in enumerate(lines):
        if line.startswith("# "):
            title = line[2:].strip()
            body = "".join(lines[:i] + lines[i + 1:]).lstrip("\n")
            break
    if not title:
        sys.exit('No title found. The file needs a line like "# My title".')

    now = datetime.datetime.now().astimezone()
    in_posts = source.parent == POSTS.resolve()
    if in_posts and re.match(r"\d{4}-\d{2}-\d{2}-", source.name):
        # The file already sits in _posts/ with a date in its name: convert it in place.
        target = source
    else:
        # Anywhere else (or undated in _posts/): write a new, dated file in _posts/.
        target = POSTS / f"{now:%Y-%m-%d}-{slugify(title)}.md"
        if target.exists():
            sys.exit(f"A post with this name already exists: {target.relative_to(REPO)}")

    header = (
        "---\n"
        "layout: post\n"
        f"title: {json.dumps(title, ensure_ascii=False)}\n"
        f"date: {now:%Y-%m-%d %H:%M:%S %z}\n"
        "render_with_liquid: false\n"  # text like {{ ... }} is shown as-is
        "---\n\n"
    )

    print(f"Title: {title}")
    print(f"File:  {target.relative_to(REPO)}")
    if input(f"Publish and push to '{BRANCH}'? [y/N] ").strip().lower() != "y":
        sys.exit("Cancelled, nothing changed.")

    POSTS.mkdir(exist_ok=True)
    target.write_text(header + body, encoding="utf-8")
    if in_posts and target != source:
        source.unlink()  # undated file in _posts/ was renamed to the dated one

    git("pull", "--ff-only", "origin", BRANCH)
    git("add", str(target.relative_to(REPO)))
    git("commit", "-m", f"Blog: {title}")
    git("push", "origin", f"HEAD:{BRANCH}")
    print("\nDone. The post will be live in a few minutes at https://figlerg.github.io/blog/")


if __name__ == "__main__":
    main()
