# -*- coding: utf-8 -*-
"""生成“诗人本人”的诗友圈动态，并合并进 data/friends.json。

每位作者 3 条，长短不一，内容结合小传、性格与经历；每条带 1-3 条网友评论。
结果缓存到 data/persona_cache.json，可断点续跑。
"""
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.llm import Ernie

AUTHORS = os.path.join(ROOT, "data", "authors.json")
POEMS = os.path.join(ROOT, "data", "poems.json")
FRIENDS = os.path.join(ROOT, "data", "friends.json")
CACHE = os.path.join(ROOT, "data", "persona_cache.json")

SYSTEM = "你是一个中国古代诗人朋友圈模拟器。只输出 JSON，不要 markdown，不要解释。"
LOCK = threading.Lock()


def jload(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jsave(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def parse_json(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("没有 JSON")
    return json.loads(text[i:j + 1])


def pick_authors():
    authors = jload(AUTHORS, {})
    counts = {}
    for p in jload(POEMS, []):
        counts[p.get("author")] = counts.get(p.get("author"), 0) + 1
    candidates = []
    for name, a in authors.items():
        bio = (a.get("bio") or "").strip()
        if len(bio) >= 24 and counts.get(name, 0) >= 1:
            candidates.append((counts.get(name, 0), name, a))
    candidates.sort(key=lambda x: -x[0])
    picked = [c for c in candidates[:140]]
    famous = ["李白", "杜甫", "苏轼", "辛弃疾", "李清照", "陶渊明", "王维", "白居易",
              "李商隐", "杜牧", "陆游", "柳永", "欧阳修", "曹操", "屈原", "关汉卿"]
    names = {c[1] for c in picked}
    for n in famous:
        if n in authors and n not in names:
            picked.append((counts.get(n, 0), n, authors[n]))
    return picked


def batches(items, size=4):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def prompt_for(batch):
    rows = []
    for _, name, a in batch:
        bio = (a.get("bio") or "").strip()[:130]
        rows.append("%s（%s）｜%s" % (name, a.get("dynasty") or "不详", bio))
    body = "\n".join(rows)
    return (
        "请为下面 %d 位古代诗人，各写 3 条他们本人会发在“诗友圈”的动态。\n"
        "要求：\n"
        "1. 第一人称，像本人随手记下：可记游历、饮酒、贬谪、读书、与友人往来、自嘲或感慨；\n"
        "2. 必须贴合其生平、性格与时代，不要现代词汇，不要写成解说；\n"
        "3. 三条长短不一：一条 15-40 字，一条 40-80 字，一条 80-130 字；\n"
        "4. 每条配 1-3 条网友评论，评论者可用同代或后世文人、也可以是无名网友，口吻要像真的评论区；\n"
        "5. 不要编造精确年份和官职，不确定就写得朦胧。\n"
        '只输出：{"items":[{"name":"","posts":[{"text":"","comments":[{"who":"","text":""}]}]}]}\n\n'
        "作者：\n" + body
    ) % len(batch)


def ask(ernie, batch):
    text, err = ernie.chat(
        [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt_for(batch)}],
        max_tokens=6000, temperature=0.9, json_mode=True, timeout=150)
    if err:
        return {}, err
    try:
        data = parse_json(text)
        out = {}
        for it in data.get("items") or []:
            name = (it.get("name") or "").strip()
            posts = []
            for p in it.get("posts") or []:
                t = (p.get("text") or "").strip()
                if len(t) < 10:
                    continue
                comments = []
                for c in p.get("comments") or []:
                    who = (c.get("who") or "网友").strip()[:12]
                    ct = (c.get("text") or "").strip()
                    if ct:
                        comments.append({"who": who, "text": ct[:60], "mine": False})
                posts.append({"text": t[:260], "comments": comments[:3]})
            if name and posts:
                out[name] = posts[:3]
        return out, None
    except Exception as e:
        return {}, str(e)[:120]


def main():
    ernie = Ernie(ROOT)
    cache = jload(CACHE, {})
    picked = [x for x in pick_authors() if x[1] not in cache]
    print("待生成作者：%d，已缓存：%d" % (len(picked), len(cache)), flush=True)
    if picked:
        jobs = list(batches(picked))
        done = 0

        def work(b):
            got, err = ask(ernie, b)
            if not got:
                for one in b:
                    g2, e2 = ask(ernie, [one])
                    if g2:
                        got.update(g2)
                    else:
                        print("  失败 %s：%s" % (one[1], e2), flush=True)
            return got

        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = [pool.submit(work, b) for b in jobs]
            for fut in as_completed(futs):
                got = fut.result()
                with LOCK:
                    cache.update(got)
                    done += len(got)
                    jsave(CACHE, cache)
                    print("动态 +%d，累计 %d" % (len(got), len(cache)), flush=True)

    # 合并
    authors = jload(AUTHORS, {})
    data = jload(FRIENDS, {"posts": []})
    posts = [p for p in data.get("posts", []) if not str(p.get("id", "")).startswith("p")]
    rnd = random.Random(20261216)
    added = 0
    for name, plist in cache.items():
        a = authors.get(name) or {}
        for i, p in enumerate(plist):
            likes = rnd.randint(5, 2800)
            posts.append({
                "id": "p%s_%d" % (abs(hash(name)) % 100000, i),
                "author": name,
                "dynasty": a.get("dynasty") or "古代",
                "era": a.get("dynasty") or "古代",
                "poem_id": 0,
                "poem_title": "",
                "quote": "",
                "text": p["text"],
                "likes": likes,
                "kind": "persona",
                "days_ago": rnd.randint(0, 26),
                "self": False,
                "replies": p.get("comments") or [],
            })
            added += 1
    rnd.shuffle(posts)
    data["posts"] = posts
    jsave(FRIENDS, data)
    print("已合并作者动态 %d 条，诗友圈总计 %d 条" % (added, len(posts)), flush=True)


if __name__ == "__main__":
    main()