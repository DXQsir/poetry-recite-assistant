# -*- coding: utf-8 -*-
"""用 ERNIE 补齐拓展篇目的翻译、赏析、创作背景，以及作者小传。

特点：
- 断点续跑：结果实时写入 data/enrich_cache.json，中断后重跑不会重复花钱。
- 批量请求：默认 10 首/批，长诗自动减少批量。
- 严格 JSON 解析，失败的批次自动拆成单首重试。

用法：
    .venv\\Scripts\\python.exe scripts\\enrich_poems.py            # 补齐诗文
    .venv\\Scripts\\python.exe scripts\\enrich_poems.py authors    # 补齐作者小传
"""
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.llm import Ernie

POEMS = os.path.join(ROOT, "data", "poems.json")
AUTHORS = os.path.join(ROOT, "data", "authors.json")
CACHE = os.path.join(ROOT, "data", "enrich_cache.json")
ACACHE = os.path.join(ROOT, "data", "author_bio_cache.json")

SYSTEM = "你是古籍整理与语文教学助手。只输出 JSON，不要 markdown，不要解释。"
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
    if not text:
        raise ValueError("空响应")
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("没有 JSON 对象")
    return json.loads(text[i:j + 1])


def poem_batches(poems, size=10, max_chars=1600):
    batch, chars = [], 0
    for p in poems:
        n = len(p.get("content") or "")
        if batch and (len(batch) >= size or chars + n > max_chars):
            yield batch
            batch, chars = [], 0
        batch.append(p)
        chars += n
    if batch:
        yield batch


def prompt_for(batch):
    rows = []
    for p in batch:
        rows.append("id=%d｜《%s》｜%s·%s\n%s" % (
            p["id"], p["title"], p["dynasty"], p["author"], p["content"]))
    body = "\n\n".join(rows)
    return (
        "下面是 %d 首中国古代诗文。请为每一首生成：\n"
        "1) translation：逐句翻译成现代汉语，不要英文，忠实原意，不加情节，60-120 字，长诗可相应加长；\n"
        "2) analysis：赏析，60-90 字，点出手法、意象与情感；\n"
        "3) background：创作背景，40-70 字；无法确证时写“具体创作时间不详”，"
        "再从题材与作者经历作谨慎推测，禁止编造年份和事件。\n"
        '只输出：{"items":[{"id":1,"translation":"","analysis":"","background":""}]}\n\n'
        "诗文：\n" + body
    ) % len(batch)


def ask_batch(ernie, batch, tries=2):
    last = None
    for attempt in range(tries):
        text, err = ernie.chat(
            [{"role": "system", "content": SYSTEM},
             {"role": "user", "content": prompt_for(batch)}],
            max_tokens=12000, temperature=0.4, json_mode=False, timeout=180)
        if err:
            last = err
            time.sleep(2 + attempt * 3)
            continue
        try:
            data = parse_json(text)
            items = data.get("items") or []
            out = {}
            for it in items:
                try:
                    pid = int(it.get("id"))
                except (TypeError, ValueError):
                    continue
                tr = (it.get("translation") or "").strip()
                an = (it.get("analysis") or "").strip()
                bg = (it.get("background") or "").strip()
                if len(tr) >= 8 and len(an) >= 8 and len(bg) >= 6:
                    out[pid] = {"translation": tr, "analysis": an, "background": bg}
            if out:
                return out, None
            last = "返回条目为空"
        except Exception as e:
            last = "解析失败：%s" % str(e)[:60]
        time.sleep(1)
    return {}, last


def need_enrich(p):
    return not (p.get("translation") and p.get("analysis") and p.get("background"))


def enrich_poems(workers=6):
    poems = jload(POEMS, [])
    cache = jload(CACHE, {})
    todo = [p for p in poems if need_enrich(p) and str(p["id"]) not in cache]
    print("待补全诗文：%d，已缓存：%d" % (len(todo), len(cache)), flush=True)
    if not todo:
        return
    batches = list(poem_batches(todo))
    print("批次：%d，并发：%d" % (len(batches), workers), flush=True)
    ernie = Ernie(ROOT)
    print("模型：%s" % ernie.model, flush=True)
    started = time.time()
    done = 0
    failed = 0

    def work(batch):
        got, err = ask_batch(ernie, batch)
        if not got:
            # 拆成单首重试，避免一首拖累整批
            for p in batch:
                one, e1 = ask_batch(ernie, [p])
                if one:
                    got.update(one)
                else:
                    print("  失败 id=%s %s：%s" % (p["id"], p["title"], e1), flush=True)
        return got

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(work, b): b for b in batches}
        for fut in as_completed(futures):
            batch = futures[fut]
            try:
                got = fut.result()
            except Exception as e:
                got = {}
                print("  批次异常：%s" % str(e)[:80], flush=True)
            with LOCK:
                for pid, val in got.items():
                    cache[str(pid)] = val
                done += len(batch)
                failed += len(batch) - len(got)
                if done % 100 < len(batch) or done == len(todo):
                    jsave(CACHE, cache)
                    print("[%d/%d] 已补 %d，失败 %d，用时 %.0fs" % (
                        done, len(todo), len(cache), failed, time.time() - started), flush=True)
    jsave(CACHE, cache)
    merge_poems(poems, cache)


def merge_poems(poems, cache):
    backup = POEMS + ".bak"
    if not os.path.exists(backup):
        jsave(backup, poems)
    changed = 0
    for p in poems:
        if not need_enrich(p):
            continue
        val = cache.get(str(p["id"]))
        if not val:
            continue
        for k in ("translation", "analysis", "background"):
            if val.get(k):
                p[k] = val[k]
                changed += 1
        p["ai_assisted"] = True
    jsave(POEMS, poems)
    print("写回 %d 个字段，诗文字段已更新" % changed, flush=True)


def author_batches(authors, size=15):
    batch = []
    for a in authors:
        batch.append(a)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def prompt_authors(batch):
    rows = "\n".join("%s（%s）" % (a["name"], a.get("dynasty") or "不详") for a in batch)
    return (
        "下面是 %d 位中国古代作者。请为每位写一段 50-90 字的小传，交代时代、身份、"
        "创作风格与可确认的经历。若资料不足，只写“生平资料较少，仅存作品若干”，"
        "禁止编造生卒年、官职和事件。\n"
        '只输出：{"items":[{"name":"","bio":""}]}\n\n作者：\n%s'
    ) % (len(batch), rows)


def ask_authors(ernie, batch):
    text, err = ernie.chat(
        [{"role": "system", "content": SYSTEM},
         {"role": "user", "content": prompt_authors(batch)}],
        max_tokens=4000, temperature=0.3, json_mode=True, timeout=120)
    if err:
        return {}, err
    try:
        data = parse_json(text)
        out = {}
        for it in data.get("items") or []:
            name = (it.get("name") or "").strip()
            bio = (it.get("bio") or "").strip()
            if name and len(bio) >= 8:
                out[name] = bio
        return out, None
    except Exception as e:
        return {}, "解析失败：%s" % str(e)[:60]


def enrich_authors(workers=3):
    authors = jload(AUTHORS, {})
    cache = jload(ACACHE, {})
    todo = [a for a in authors.values()
            if len(a.get("bio") or "") < 10 and a["name"] not in cache]
    print("待补作者：%d，已缓存：%d" % (len(todo), len(cache)), flush=True)
    batches = list(author_batches(todo))
    ernie = Ernie(ROOT)

    def work(batch):
        got, err = ask_authors(ernie, batch)
        if not got:
            for a in batch:
                one, e1 = ask_authors(ernie, [a])
                if one:
                    got.update(one)
                else:
                    print("  失败 %s：%s" % (a["name"], e1), flush=True)
        return got

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, b) for b in batches]
        for fut in as_completed(futures):
            got = fut.result()
            with LOCK:
                cache.update(got)
                done += len(got)
                jsave(ACACHE, cache)
                print("作者小传 +%d，累计 %d" % (len(got), len(cache)), flush=True)
    for name, bio in cache.items():
        if name in authors and len(authors[name].get("bio") or "") < 10:
            authors[name]["bio"] = bio
    jsave(AUTHORS, authors)
    print("作者小传已写回", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "poems"
    if mode == "authors":
        enrich_authors()
    else:
        enrich_poems()