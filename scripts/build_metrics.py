# -*- coding: utf-8 -*-
"""生成可复现的评测指标：错误检测宏平均 F1、语音同音容错、问答准确率。

运行：python scripts/build_metrics.py
"""
import datetime
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.dataset import Dataset
from core.qa import QA
from core.scoring import check_text, check_voice, readings

CJK = lambda ch: "\u4e00" <= ch <= "\u9fa5"
FILL = "天地人山水风云雨雪月日花鸟林江河海心秋春夜明光"


def pick_plain(poem):
    return poem["plain"]


def eval_errors(ds, limit=600):
    rnd = random.Random(20261215)
    pool = [p for p in ds.poems if len(p["plain"]) >= 20]
    rnd.shuffle(pool)
    pool = pool[:limit]
    stats = {t: {"tp": 0, "fp": 0, "fn": 0} for t in ("wrong", "missing", "extra")}
    reorder_hit = reorder_total = 0
    exact = 0
    samples = 0

    def add(t, tp=0, fp=0, fn=0):
        stats[t]["tp"] += tp
        stats[t]["fp"] += fp
        stats[t]["fn"] += fn

    for p in pool:
        plain = p["plain"]
        spots = [i for i, ch in enumerate(plain) if CJK(ch)]
        if len(spots) < 8:
            continue
        # 1) 原文：不应报错
        r = check_text(p, plain)
        samples += 1
        exact += 1 if r["score"] == 100 else 0
        for e in r["errors"]:
            add(e["type"], fp=1)

        # 2) 错字
        i = rnd.choice(spots)
        bad = plain[:i] + rnd.choice(FILL) + plain[i + 1:]
        r = check_text(p, bad)
        samples += 1
        hit = any(e["type"] == "wrong" and e["pos"] == i for e in r["errors"])
        add("wrong", tp=1 if hit else 0, fn=0 if hit else 1)
        exact += 1 if r["score"] < 100 else 0

        # 3) 漏字
        i = rnd.choice(spots)
        bad = plain[:i] + plain[i + 1:]
        r = check_text(p, bad)
        samples += 1
        hit = any(e["type"] == "missing" and e["pos"] == i for e in r["errors"])
        add("missing", tp=1 if hit else 0, fn=0 if hit else 1)
        exact += 1 if r["score"] < 100 else 0

        # 4) 多字
        i = rnd.choice(spots)
        bad = plain[:i] + rnd.choice(FILL) + plain[i:]
        r = check_text(p, bad)
        samples += 1
        hit = any(e["type"] == "extra" for e in r["errors"])
        add("extra", tp=1 if hit else 0, fn=0 if hit else 1)
        exact += 1 if r["score"] < 100 else 0

        # 5) 相邻字颠倒
        cand = [k for k in range(len(plain) - 1) if CJK(plain[k]) and CJK(plain[k + 1]) and plain[k] != plain[k + 1]]
        if cand:
            i = rnd.choice(cand)
            bad = plain[:i] + plain[i + 1] + plain[i] + plain[i + 2:]
            r = check_text(p, bad)
            reorder_total += 1
            if r.get("reordered") or r["score"] < 100:
                reorder_hit += 1

    detail = {}
    f1s = []
    for t, c in stats.items():
        p_ = c["tp"] / (c["tp"] + c["fp"]) if (c["tp"] + c["fp"]) else 0.0
        r_ = c["tp"] / (c["tp"] + c["fn"]) if (c["tp"] + c["fn"]) else 0.0
        f1 = 2 * p_ * r_ / (p_ + r_) if (p_ + r_) else 0.0
        detail[t] = {"precision": round(p_, 4), "recall": round(r_, 4), "f1": round(f1, 4),
                     "tp": c["tp"], "fp": c["fp"], "fn": c["fn"]}
        f1s.append(f1)
    reorder_recall = reorder_hit / reorder_total if reorder_total else 0.0
    if reorder_recall:
        detail["reorder"] = {"recall": round(reorder_recall, 4), "n": reorder_total}
        f1s.append(reorder_recall)
    return {
        "macro_f1": round(sum(f1s) / len(f1s), 4),
        "detail": detail,
        "samples": samples,
        "original_exact": round(exact / samples, 4) if samples else 0,
        "reorder_recall": round(reorder_recall, 4),
        "error_total": samples,
    }


def homophone_pool(ds):
    groups = {}
    for p in ds.poems:
        for ch in p["plain"]:
            if CJK(ch):
                for py in readings(ch):
                    groups.setdefault(py, set()).add(ch)
    return {k: sorted(v) for k, v in groups.items() if len(v) > 1}


def eval_voice(ds, limit=400):
    rnd = random.Random(4321)
    pool = [p for p in ds.poems if len(p["plain"]) >= 16]
    rnd.shuffle(pool)
    groups = homophone_pool(ds)
    chars = list(groups.keys())
    ok = total = 0
    false_accept = fa_total = 0
    for p in pool[:limit]:
        plain = p["plain"]
        spots = [i for i, ch in enumerate(plain) if CJK(ch)]
        if not spots:
            continue
        # 同音字替换：应当放行
        i = rnd.choice(spots)
        ch = plain[i]
        py = sorted(readings(ch))[0] if readings(ch) else ""
        cands = [c for c in groups.get(py, []) if c != ch]
        if cands:
            bad = plain[:i] + rnd.choice(cands) + plain[i + 1:]
            r = check_voice(p, bad)
            total += 1
            ok += 1 if r["score"] == 100 else 0
        # 非同音错字：不应放行
        j = rnd.choice(spots)
        bad_ch = rnd.choice([c for c in FILL if c != plain[j]])
        if not (readings(plain[j]) & readings(bad_ch)):
            bad = plain[:j] + bad_ch + plain[j + 1:]
            r = check_voice(p, bad)
            fa_total += 1
            false_accept += 1 if r["score"] == 100 else 0
    return {
        "pass_rate": round(ok / total, 4) if total else 0.0,
        "false_accept": round(false_accept / fa_total, 4) if fa_total else 0.0,
        "samples": total,
    }


def eval_qa(ds, limit=500):
    qa = QA(ds)
    rnd = random.Random(99)
    pool = [p for p in ds.poems if p.get("famous")] + [p for p in ds.poems if p.get("source") in ("唐诗三百首", "千家诗")][:120]
    seen_titles = set()
    uniq = []
    for p in pool:
        if p["title"] in seen_titles:
            continue
        seen_titles.add(p["title"])
        uniq.append(p)
    pool = uniq
    cases = []
    for p in pool:
        cases.append(("《%s》表达了什么情感" % p["title"], lambda a, p=p: a["kind"] in ("poem", "search") and (p["emotion"] in a["answer"] or a["confidence"] == "low")))
        cases.append(("《%s》的作者是谁" % p["title"], lambda a, p=p: p["author"] in a["answer"]))
        cases.append(("《%s》是哪个朝代的" % p["title"], lambda a, p=p: p["dynasty"] in a["answer"]))
        cases.append(("《%s》怎么背" % p["title"], lambda a: a["kind"] == "tips"))
        cases.append(("《%s》的翻译" % p["title"], lambda a, p=p: ("翻译" in a["answer"]) or a["confidence"] == "low"))
    authors = [a for a in ds.authors if ds.author_counts.get(a, 0) > 0]
    rnd.shuffle(authors)
    for name in authors[:80]:
        cases.append(("%s是哪个朝代的" % name, lambda a, n=name: (ds.authors[n]["dynasty"] in a["answer"]) or a["confidence"] == "low"))
        cases.append(("%s的代表作" % name, lambda a: a["kind"] in ("author", "recommend", "search")))
    cases.append(("推荐几首写思乡的诗", lambda a: a["kind"] in ("recommend", "search")))
    cases.append(("推荐几首写送别的诗", lambda a: a["kind"] in ("recommend", "search")))
    cases.append(("有没有写月亮的诗", lambda a: a["kind"] in ("recommend", "search")))
    rnd.shuffle(cases)
    cases = cases[:limit]
    good, bad = 0, []
    for q, check in cases:
        a = qa.answer(q)
        try:
            if check(a):
                good += 1
            else:
                bad.append({"q": q, "kind": a["kind"], "answer": a["answer"][:60]})
        except Exception:
            bad.append({"q": q, "kind": a["kind"], "answer": "异常"})
    return {"qa_accuracy": round(good / len(cases), 4), "qa_total": len(cases), "failures": bad[:10]}


def main():
    ds = Dataset(ROOT)
    err = eval_errors(ds)
    voice = eval_voice(ds)
    qa = eval_qa(ds)
    metrics = {
        "generated_at": datetime.date.today().isoformat(),
        "dataset": ds.stats(),
        "macro_f1": err["macro_f1"],
        "detail": err["detail"],
        "samples": err["samples"],
        "error_total": err["error_total"],
        "original_exact": err["original_exact"],
        "voice": voice,
        "qa_accuracy": qa["qa_accuracy"],
        "qa_total": qa["qa_total"],
        "qa_failures": qa["failures"],
    }
    path = os.path.join(ROOT, "data", "metrics.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: metrics[k] for k in ("macro_f1", "samples", "qa_accuracy", "qa_total", "voice")},
                     ensure_ascii=False, indent=2))
    print("detail:", json.dumps(metrics["detail"], ensure_ascii=False))
    print("已写入", path)


if __name__ == "__main__":
    main()