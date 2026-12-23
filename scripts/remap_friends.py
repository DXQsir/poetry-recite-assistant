# -*- coding: utf-8 -*-
"""把旧诗友圈动态挂到真实作者与真实诗句上。

旧数据里的作者名是随机网名，头像无法点进作者主页。这里统一改为诗库中的
真实作者，并摘取该作者本人作品中的一句，保证“点头像看作品与动态”闭环。
"""
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POEMS = os.path.join(ROOT, "data", "poems.json")
FRIENDS = os.path.join(ROOT, "data", "friends.json")


def main():
    poems = json.load(open(POEMS, "r", encoding="utf-8"))
    data = json.load(open(FRIENDS, "r", encoding="utf-8"))
    by_author = {}
    for p in poems:
        by_author.setdefault(p["author"], []).append(p)
    authors = list(by_author)
    rnd = random.Random(20261217)
    changed = 0
    for post in data.get("posts", []):
        if str(post.get("id", "")).startswith("p"):
            continue
        name = rnd.choice(authors)
        poem = rnd.choice(by_author[name])
        lines = [x.strip() for x in (poem.get("content") or "").split("\n") if x.strip()]
        if len(lines) > 1 and lines[0].replace(" ", "") == poem["title"].replace(" ", ""):
            lines = lines[1:]
        line = rnd.choice(lines) if lines else ""
        post["author"] = name
        post["dynasty"] = poem.get("dynasty") or "古代"
        post["era"] = post["dynasty"]
        post["poem_id"] = poem.get("id") or 0
        post["poem_title"] = poem.get("title") or ""
        post["quote"] = line[:30]
        post["kind"] = "excerpt"
        changed += 1
    with open(FRIENDS, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print("已重挂动态：%d 条，覆盖作者 %d 位" % (changed, len(authors)))


if __name__ == "__main__":
    main()