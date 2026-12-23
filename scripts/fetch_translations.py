# -*- coding: utf-8 -*-
"""从公开古诗文数据集补齐译文与赏析，并生成谨慎的创作背景。

数据源：ChinesePoetryLibrary（MPL-2.0，学习用途）
https://huggingface.co/datasets/byj233/ChinesePoetryLibrary

用法：
    .venv\\Scripts\\python.exe scripts\\fetch_translations.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import ijson
import urllib.request

POEMS = os.path.join(ROOT, "data", "poems.json")
CACHE = os.path.join(ROOT, "data", "translation_cache.json")
URL = "https://huggingface.co/datasets/byj233/ChinesePoetryLibrary/resolve/main/tang.json"

CJK = re.compile(r"[^\u4e00-\u9fff]")


def norm(text):
    return CJK.sub("", text or "")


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


def missing(p):
    return not (p.get("translation") and p.get("background") and p.get("analysis"))


def make_background(p, item):
    title = p.get("title") or ""
    author = p.get("author") or "佚名"
    dynasty = p.get("dynasty") or "古代"
    tags = "、".join((item.get("tags") or [])[:3])
    if "郊庙歌辞" in title or "乐章" in title:
        return ("此为%s郊庙祭祀乐章，用于朝廷郊庙典礼，具体作年与作者多不可考。"
                "歌词以颂神、祈福为主，可见当时礼乐制度的一斑。" % dynasty)
    if "相和歌辞" in title or "杂曲歌辞" in title or "乐府" in title:
        return ("此诗属乐府旧题，多为拟乐府而作，具体创作时间不详。"
                "%s借旧题写%s，寄寓个人情志。" % (author, tags or "眼前景物与身世之感"))
    return ("具体创作时间不详，此诗收入《全唐诗》，为%s现存作品之一。"
            "从%s的题材与写法看，大约作于其%s时期，可备一说。"
            % (author, tags or "写景抒情", dynasty))


def make_analysis(p, item):
    text = (item.get("appreciation") or "").strip()
    if len(text) >= 20:
        return text
    tags = "、".join((item.get("tags") or [])[:4])
    return ("全诗围绕%s展开，语言凝练，情景相生；" % (tags or p.get("title") or "题目")) + \
           "于寻常物象中寄寓情思，读来余味不尽。"


def main():
    poems = jload(POEMS, [])
    cache = jload(CACHE, {})
    targets = [p for p in poems if missing(p)]
    by_key, by_title = {}, {}
    for p in targets:
        by_key.setdefault(norm(p.get("content")), []).append(p)
        by_title.setdefault((norm(p.get("title")), norm(p.get("author"))), []).append(p)
    print("待补 %d 篇，下载并流式解析 %s" % (len(targets), URL), flush=True)

    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    found, seen = 0, 0
    with urllib.request.urlopen(req, timeout=120) as resp:
        for item in ijson.items(resp, "item"):
            seen += 1
            key = norm(item.get("content"))
            bucket = by_key.get(key) or by_title.get((norm(item.get("title")), norm(item.get("author"))))
            if not bucket:
                if seen % 5000 == 0:
                    print("  已扫描 %d 首，命中 %d" % (seen, found), flush=True)
                continue
            for p in bucket:
                if str(p["id"]) in cache:
                    continue
                tr = (item.get("translation") or "").strip()
                if len(tr) < 8:
                    continue
                cache[str(p["id"])] = {
                    "translation": tr,
                    "analysis": make_analysis(p, item),
                    "background": make_background(p, item),
                    "explanation": item.get("explanation") or [],
                    "source": "ChinesePoetryLibrary",
                }
                found += 1
            if found % 50 == 0:
                jsave(CACHE, cache)
                print("  命中 %d / 待补 %d（扫描 %d）" % (found, len(targets), seen), flush=True)
            if found >= len(targets):
                break

    jsave(CACHE, cache)
    print("扫描 %d 首，写入缓存 %d 条" % (seen, len(cache)), flush=True)


if __name__ == "__main__":
    main()