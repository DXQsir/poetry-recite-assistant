# -*- coding: utf-8 -*-
"""并行下载 ChinesePoetryLibrary 宋词分片，匹配剩余宋词。"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scripts.fetch_translations import (POEMS, CACHE, jload, jsave, missing,
                                         norm, make_analysis, make_background)

BASE = "https://raw.githubusercontent.com/byj233/ChinesePoetryLibrary/main/%E5%AE%8B/%E8%AF%8D/songci_{i}.json"


def fetch(i):
    req = urllib.request.Request(BASE.replace("{i}", str(i)), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return i, json.loads(resp.read().decode("utf-8"))


def main():
    poems = jload(POEMS, [])
    cache = jload(CACHE, {})
    targets = [p for p in poems if missing(p) and str(p["id"]) not in cache and p.get("dynasty") == "宋"]
    by_key, by_title = {}, {}
    for p in targets:
        by_key.setdefault(norm(p.get("content")), []).append(p)
        by_title.setdefault((norm(p.get("title")), norm(p.get("author"))), []).append(p)
    print("待补宋词 %d 篇" % len(targets), flush=True)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch, i): i for i in range(20)}
        for fut in as_completed(futures):
            i = futures[fut]
            try:
                _, items = fut.result()
            except Exception as e:
                print("分片 %d 失败：%s" % (i, str(e)[:80]), flush=True)
                continue
            got = 0
            for item in items:
                bucket = by_key.get(norm(item.get("content"))) or \
                    by_title.get((norm(item.get("title")), norm(item.get("author"))))
                if not bucket:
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
                    got += 1
            jsave(CACHE, cache)
            print("分片 %d 完成：+%d，累计 %d/%d" % (i, got, len(cache), len(targets)), flush=True)
    print("结束：缓存 %d 条" % len(cache), flush=True)


if __name__ == "__main__":
    main()