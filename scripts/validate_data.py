# -*- coding: utf-8 -*-
"""校验当前 data/ 下的完整性与字段绑定，并写回 validation.json。"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from build_corpus import validate

DATA = os.path.join(ROOT, "data")


def load(name, default):
    with open(os.path.join(DATA, name), "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    poems = load("poems.json", [])
    authors = load("authors.json", {})
    quotes = load("quotes.json", [])
    friends = load("friends.json", {"posts": []})
    report = validate(poems, authors, quotes, friends)

    extra = []
    # 同一首诗文（正文去标点空白后一致）不允许重复收录
    seen_content = {}
    for p in poems:
        key = re.sub(r"[^\u4e00-\u9fa5]", "", p.get("content") or "")
        if not key:
            continue
        if key in seen_content:
            extra.append({"id": p["id"], "title": p.get("title"), "type": "duplicate_content",
                          "detail": "与 %s《%s》正文相同" % (seen_content[key].get("id"), seen_content[key].get("title"))})
        else:
            seen_content[key] = p
    for p in poems:
        for k in ("title", "dynasty", "author", "stage", "genre", "emotion",
                  "translation", "background", "analysis"):
            if not (p.get(k) or "").strip():
                extra.append({"id": p["id"], "title": p.get("title"), "type": "missing_" + k})
        bio = (authors.get(p["author"]) or {}).get("bio") or ""
        if len(bio.strip()) < 10:
            extra.append({"id": p["id"], "title": p.get("title"), "type": "missing_author_bio",
                          "detail": p["author"]})
    names = set(authors)
    posts = friends["posts"]
    if len(posts) != 2026:
        extra.append({"id": "", "title": "全局", "type": "posts_count",
                      "detail": "期望 2026 条，实际 %d 条" % len(posts)})
    seen_ids = set()
    modern_count = 0
    for post in posts:
        pid = str(post.get("id"))
        if pid in seen_ids:
            extra.append({"id": pid, "title": post.get("author"), "type": "post_duplicate_id"})
        seen_ids.add(pid)
        is_modern = post.get("author_type") == "modern"
        if is_modern:
            modern_count += 1
            if post.get("kind") != "modern" or not (post.get("text") or "").strip():
                extra.append({"id": pid, "title": post.get("author"), "type": "modern_post_content"})
            if post.get("dynasty") != "当代":
                extra.append({"id": pid, "title": post.get("author"), "type": "modern_post_dynasty"})
        else:
            if post.get("author") not in names:
                extra.append({"id": pid, "title": post.get("author"), "type": "post_author"})
            if post.get("author_type") != "ancient":
                extra.append({"id": pid, "title": post.get("author"), "type": "post_author_type"})
        if not post.get("likes"):
            extra.append({"id": pid, "title": post.get("author"), "type": "post_likes"})
        replies = post.get("replies") or []
        if not replies:
            extra.append({"id": pid, "title": post.get("author"), "type": "post_replies"})
            continue
        author_name = post.get("author")
        others = {r.get("who") for r in replies if r.get("who") and r.get("who") != author_name}
        author_replies = sum(1 for r in replies if r.get("who") == author_name)
        if not (2 <= len(others) <= 10):
            extra.append({"id": pid, "title": author_name, "type": "post_commenters",
                          "detail": "读者 %d 人" % len(others)})
        if author_replies < 1:
            extra.append({"id": pid, "title": author_name, "type": "post_author_reply"})
        for r in replies:
            if not (r.get("text") or "").strip():
                extra.append({"id": pid, "title": author_name, "type": "reply_text"})
    if modern_count != 40:
        extra.append({"id": "", "title": "全局", "type": "modern_posts_count",
                      "detail": "当代网友动态 %d 条" % modern_count})

    report["errors"] = (report.get("errors") or []) + extra
    report["ok"] = len(report["errors"]) == 0
    report["summary"]["errors"] = len(report["errors"])
    report["summary"]["posts"] = len(friends["posts"])
    report["summary"]["translated"] = sum(1 for p in poems if (p.get("translation") or "").strip())
    report["summary"]["with_background"] = sum(1 for p in poems if (p.get("background") or "").strip())
    report["summary"]["with_analysis"] = sum(1 for p in poems if (p.get("analysis") or "").strip())
    with open(os.path.join(DATA, "validation.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("校验：", "通过" if report["ok"] else "存在 %d 个问题" % len(report["errors"]))
    for e in report["errors"][:10]:
        print(" -", e)


if __name__ == "__main__":
    main()