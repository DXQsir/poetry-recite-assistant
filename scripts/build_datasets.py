# -*- coding: utf-8 -*-
"""生成任务书要求的两份数据集：错误样本集 error_samples.json（≥500）、问答对话集 qa_kb.json（≥500）。

运行：python scripts/build_datasets.py
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.dataset import Dataset

CJK = lambda ch: "\u4e00" <= ch <= "\u9fa5"
FILL = "天地人山水风云雨雪月日花鸟林江河海心秋春夜明光"
TYPES = ("wrong", "missing", "extra", "disorder")


def build_error_samples(ds, n_poems=140, per_poem=4, seed=20261228):
    """每篇诗文生成 4 条样本（错字 / 漏字 / 多字 / 换序各一条），错误位置为 plain 下标。"""
    rnd = random.Random(seed)
    pool = [p for p in ds.poems if len(p["plain"]) >= 20]
    rnd.shuffle(pool)
    samples = []
    sid = 0
    for p in pool:
        if len(samples) >= n_poems * per_poem:
            break
        plain = p["plain"]
        spots = [i for i, ch in enumerate(plain) if CJK(ch)]
        if len(spots) < 10:
            continue
        made = 0
        # 错字
        i = rnd.choice(spots)
        bad_ch = rnd.choice([c for c in FILL if c != plain[i]])
        samples.append(dict(id=len(samples) + 1, poem_id=p["id"], title=p["title"],
                            author=p["author"], standard=p["content"],
                            wrong_text=plain[:i] + bad_ch + plain[i + 1:],
                            error_type="wrong", error_pos=i,
                            detail="第 %d 字「%s」被写成「%s」" % (i + 1, plain[i], bad_ch)))
        # 漏字
        i = rnd.choice(spots)
        samples.append(dict(id=len(samples) + 1, poem_id=p["id"], title=p["title"],
                            author=p["author"], standard=p["content"],
                            wrong_text=plain[:i] + plain[i + 1:],
                            error_type="missing", error_pos=i,
                            detail="漏掉第 %d 字「%s」" % (i + 1, plain[i])))
        # 多字
        i = rnd.choice(spots)
        extra_ch = rnd.choice(FILL)
        samples.append(dict(id=len(samples) + 1, poem_id=p["id"], title=p["title"],
                            author=p["author"], standard=p["content"],
                            wrong_text=plain[:i] + extra_ch + plain[i:],
                            error_type="extra", error_pos=i,
                            detail="第 %d 字前多出「%s」" % (i + 1, extra_ch)))
        # 换序
        cand = [k for k in range(len(plain) - 1) if CJK(plain[k]) and CJK(plain[k + 1]) and plain[k] != plain[k + 1]]
        if cand:
            i = rnd.choice(cand)
            samples.append(dict(id=len(samples) + 1, poem_id=p["id"], title=p["title"],
                                author=p["author"], standard=p["content"],
                                wrong_text=plain[:i] + plain[i + 1] + plain[i] + plain[i + 2:],
                                error_type="disorder", error_pos=i,
                                detail="第 %d、%d 字「%s%s」顺序颠倒" % (i + 1, i + 2, plain[i], plain[i + 1])))
        made = 1
        if not made:
            continue
    return samples


def first_sentence(text, limit=60):
    text = (text or "").strip().replace("\n", "")
    for sep in ("。", "！", "；", "？"):
        k = text.find(sep)
        if 0 < k < limit:
            return text[:k + 1]
    return text[:limit]


def build_qa_kb(ds, n_poems=100, seed=20261228):
    """每篇 5 条问答（作者 / 朝代 / 情感 / 背景 / 赏析），共 500 条，字段含溯源原文片段。"""
    rnd = random.Random(seed)
    famous = [p for p in ds.poems if p.get("famous")]
    rest = [p for p in ds.poems if not p.get("famous") and len(p.get("content", "")) >= 16]
    rnd.shuffle(famous)
    rnd.shuffle(rest)
    pool = famous + rest
    kb = []
    for p in pool:
        if len(kb) >= n_poems * 5:
            break
        snippet = first_sentence(p.get("content", ""), 40)
        base = dict(poem_id=p["id"], title=p["title"], author=p["author"], dynasty=p["dynasty"])
        rows = [
            ("《%s》的作者是谁？" % p["title"],
             "《%s》的作者是%s（%s）。%s" % (p["title"], p["author"], p["dynasty"], first_sentence(p.get("author_bio") or ds.authors.get(p["author"], {}).get("bio", ""), 50)),
             snippet, "author"),
            ("《%s》是哪个朝代的？" % p["title"],
             "《%s》属于%s，作者%s。" % (p["title"], p["dynasty"], p["author"]),
             snippet, "dynasty"),
            ("《%s》表达了什么情感？" % p["title"],
             "《%s》的情感标签是「%s」。%s" % (p["title"], p.get("emotion") or "未标注", first_sentence(p.get("analysis", ""), 60)),
             snippet, "emotion"),
            ("《%s》的创作背景是什么？" % p["title"],
             first_sentence(p.get("background", ""), 80) or "该篇创作背景资料较少。",
             snippet, "background"),
            ("《%s》的名句赏析怎么说？" % p["title"],
             first_sentence(p.get("analysis", ""), 80) or "暂无赏析。",
             snippet, "analysis"),
        ]
        for q, a, s, kind in rows:
            kb.append(dict(id=len(kb) + 1, **base, question=q, answer=a,
                           source_snippet=s, kind=kind))
    return kb


def main():
    ds = Dataset(ROOT)
    errs = build_error_samples(ds)
    qa = build_qa_kb(ds)
    p1 = os.path.join(ROOT, "data", "error_samples.json")
    p2 = os.path.join(ROOT, "data", "qa_kb.json")
    with open(p1, "w", encoding="utf-8") as f:
        json.dump({"version": "1.0", "generated_at": "2026-12-28",
                   "rule": "脚本自动扰动 + 随机种子 20261228；错误位置为去掉标点后的汉字下标",
                   "count": len(errs), "samples": errs}, f, ensure_ascii=False, indent=1)
    with open(p2, "w", encoding="utf-8") as f:
        json.dump({"version": "1.0", "generated_at": "2026-12-28",
                   "rule": "按篇目字段生成五类问答（作者 / 朝代 / 情感 / 背景 / 赏析），答案取自诗库字段并附溯源原文",
                   "count": len(qa), "pairs": qa}, f, ensure_ascii=False, indent=1)
    from collections import Counter
    print("error_samples:", len(errs), dict(Counter(s["error_type"] for s in errs)))
    print("qa_kb:", len(qa), dict(Counter(s["kind"] for s in qa)))
    print("->", p1, p2)


if __name__ == "__main__":
    main()
