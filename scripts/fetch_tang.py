# -*- coding: utf-8 -*-
"""并行下载 ChinesePoetryLibrary 唐诗分片，匹配缺失篇目并写缓存。"""
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scripts.fetch_translations import (POEMS, CACHE, jload, jsave, missing,
                                         norm, make_analysis, make_background)

BASE = "https://raw.githubusercontent.com/byj233/ChinesePoetryLibrary/main/%E5%94%90/tang_{i}.json"


def fetch(i):
    req = urllib.request.Request(BASE.replace("{i}", str(i)), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return i, json.loads(resp.read().decode("utf-8"))


def main():
    poems = jload(POEMS, [])
    cache = jload(CACHE, {})
    targets = [p for p in poems if missing(p) and str(p["id"]) not in cache]
    by_key, by_title = {}, {}
    for p in targets:
        by_key.setdefault(norm(p.get("content")), []).append(p)
        by_title.setdefault((norm(p.get("title")), norm(p.get("author"))), []).append(p)
    print("待补 %d 篇，分片 0-54" % len(targets), flush=True)

    done_files = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch, i): i for i in range(55)}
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
            done_files += 1
            jsave(CACHE, cache)
            print("分片 %d 完成：+%d，累计 %d/%d，文件 %d/55" % (
                i, got, len(cache), len(targets), done_files), flush=True)
            if len(cache) >= len(targets):
                break
    print("结束：缓存 %d 条" % len(cache), flush=True)


if __name__ == "__main__":
    main()