# -*- coding: utf-8 -*-
"""清理诗文库中的重复篇目（同一首诗文被教材版与拓展版 / 全唐诗卷名版重复收录）。

去重规则：正文去掉标点空白后完全一致即视为同一篇；
优先保留教材学段（小学 / 初中 / 高中）的版本，其次保留 famous / featured，最后取 id 较小者。
被删篇目的 id 会同步重映射到保留篇目：quotes.json、friends.json、data/app.db 中的收藏 / 记录 / 计划等引用。
脚本可重复执行（无重复时不做任何修改）。
"""
import collections
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
HAN = re.compile(r"[^\u4e00-\u9fa5]")

# 个别需要人工指定的保留项：键为正文前 12 个汉字，值为保留的篇目 id
# 《相思令·苹满溪》实际为张先所作（id 852），拓展库中误署欧阳修《长相思》（id 956），保留张先版并标记精选
OVERRIDES = {"苹满溪柳绕堤相送行人": 852}
POST_OVERRIDES = {852: {"featured": True}}


def norm(p):
    return HAN.sub("", p.get("content") or "")


def pick_keep(lst):
    key = norm(lst[0])[:12]
    if key in OVERRIDES:
        want = OVERRIDES[key]
        for p in lst:
            if int(p["id"]) == want:
                return p
    tb = [p for p in lst if p.get("stage") in ("小学", "初中", "高中")]
    cand = tb or [p for p in lst if p.get("famous")] or [p for p in lst if p.get("featured")] or lst
    return min(cand, key=lambda p: int(p["id"]))


def load(name, default):
    fp = os.path.join(DATA, name)
    if not os.path.exists(fp):
        return default
    with open(fp, "r", encoding="utf-8") as f:
        return json.load(f)


def dump(name, obj):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def remap_db(remap):
    db = os.path.join(DATA, "app.db")
    if not os.path.exists(db) or not remap:
        return 0
    con = sqlite3.connect(db)
    cur = con.cursor()
    changed = 0
    tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for old, new in remap.items():
        # 简单表：直接 update
        for table in ("records", "user_posts", "quote_favorites"):
            if table in tables:
                cur.execute("UPDATE %s SET poem_id=? WHERE poem_id=?" % table, (new, old))
                changed += cur.rowcount
        # 有唯一约束的表：冲突行直接删掉旧记录
        for table, cols in (("favorites", ("openid", "poem_id")),
                            ("plan_poems", ("plan_id", "poem_id")),
                            ("review_plan", ("openid", "poem_id"))):
            if table in tables:
                try:
                    cur.execute("DELETE FROM %s WHERE poem_id=? AND %s IN (SELECT %s FROM %s WHERE poem_id=?)"
                                % (table, cols[0], cols[0], table), (old, new))
                except sqlite3.Error:
                    pass
                cur.execute("UPDATE OR IGNORE %s SET poem_id=? WHERE poem_id=?" % table, (new, old))
                cur.execute("DELETE FROM %s WHERE poem_id=?" % table, (old,))
        if "line_favorites" in tables:
            cur.execute("DELETE FROM line_favorites WHERE poem_id=? AND EXISTS (SELECT 1 FROM line_favorites f WHERE f.poem_id=? AND f.openid=line_favorites.openid AND f.line_index=line_favorites.line_index)", (old, new))
            cur.execute("UPDATE OR IGNORE line_favorites SET poem_id=? WHERE poem_id=?", (new, old))
            cur.execute("DELETE FROM line_favorites WHERE poem_id=?", (old,))
    con.commit()
    con.close()
    return changed


def main():
    poems = load("poems.json", [])
    groups = collections.defaultdict(list)
    for p in poems:
        groups[norm(p)].append(p)
    dup_groups = [lst for lst in groups.values() if len(lst) > 1]
    if not dup_groups:
        print("没有重复篇目，无需清理")
        return
    remap = {}
    keep_of = {}
    for lst in dup_groups:
        keep = pick_keep(lst)
        keep_of[int(keep["id"])] = keep
        for p in lst:
            if p is keep:
                continue
            remap[int(p["id"])] = int(keep["id"])
            print("合并 %4d %s（%s/%s） -> %4d %s（%s）" % (
                int(p["id"]), p.get("title"), p.get("author"), p.get("stage"),
                int(keep["id"]), keep.get("title"), keep.get("author")))
        extra = POST_OVERRIDES.get(int(keep["id"]))
        if extra:
            keep.update(extra)
    drop = set(remap)
    poems2 = [p for p in poems if int(p["id"]) not in drop]
    dump("poems.json", poems2)

    quotes = load("quotes.json", [])
    qn = 0
    for q in quotes:
        pid = int(q.get("poem_id") or 0)
        if pid in remap:
            k = keep_of[remap[pid]]
            q["poem_id"] = remap[pid]
            q["title"] = k.get("title", q.get("title", ""))
            q["author"] = k.get("author", q.get("author", ""))
            qn += 1
    dump("quotes.json", quotes)

    friends = load("friends.json", {"posts": []})
    fn = 0
    for post in friends.get("posts", []):
        pid = int(post.get("poem_id") or 0)
        if pid in remap:
            k = keep_of[remap[pid]]
            post["poem_id"] = remap[pid]
            if "poem_title" in post:
                post["poem_title"] = k.get("title", post.get("poem_title", ""))
            fn += 1
    dump("friends.json", friends)

    dn = remap_db(remap)
    print("共清理 %d 组重复、删除 %d 条冗余篇目，剩余 %d 篇；重映射 quotes %d 条、friends %d 条、db %d 行"
          % (len(dup_groups), len(drop), len(poems2), qn, fn, dn))


if __name__ == "__main__":
    main()