# -*- coding: utf-8 -*-
"""背诵判分：逐字对齐、错漏多字、挖空评分、语音同音容错、重点难点易错点加权。"""
import difflib
import re

from pypinyin import Style, pinyin

from core.difficulty import GROUP_LABELS, analyze, summarize

CJK = re.compile(r"[\u4e00-\u9fa5]")
_READING_CACHE = {}


def norm_chars(text):
    """只保留汉字和字母数字，返回 (字符列表, 原文字符下标)。"""
    chars, pos = [], []
    for i, ch in enumerate(text or ""):
        if "\u4e00" <= ch <= "\u9fa5":
            chars.append(ch)
            pos.append(i)
        elif ch.isalnum():
            chars.append(ch.lower())
            pos.append(i)
    return chars, pos


def readings(ch):
    """单字的全部读音（不带声调），用于语音同音容错。"""
    hit = _READING_CACHE.get(ch)
    if hit is None:
        try:
            hit = set(pinyin(ch, style=Style.NORMAL, heteronym=True)[0])
        except Exception:
            hit = set()
        _READING_CACHE[ch] = hit
    return hit


def homophone(a, b):
    return bool(readings(a) & readings(b))


def comment_for(score, has_text, groups=None):
    """结合重点 / 难点 / 易错点给出鼓励式评语。"""
    if not has_text:
        return "还没有输入内容。先试着背一句，再慢慢往下接，你一定可以！"
    weak = []
    missed_words = []
    if groups:
        for key, label in GROUP_LABELS:
            g = groups.get(label) or {}
            if g.get("total") and g.get("ok", 0) < g["total"]:
                weak.append(label)
                missed_words.extend((g.get("missed") or [])[:3])
    weak_txt = "、".join(weak)
    if score >= 100:
        return "满分！重点、难点、易错点全都拿下，一字不差，太厉害了！"
    if score >= 95:
        base = "太棒了！只差一点点小细节，再顺一遍就完美啦！"
        if weak_txt:
            base += "（%s还有小失误）" % weak_txt
        return base
    if score >= 85:
        if weak_txt:
            return "背得不错！%s还有小失误，把标出的字再巩固一下就更棒了。" % weak_txt
        return "背得不错！把标出的个别字再巩固一下就更好啦。"
    if score >= 70:
        if weak_txt:
            return "大体记住啦！%s是这首诗的失分点，多练两遍就能拿下。" % weak_txt
        return "大体记住啦，细节还需要多练两遍。"
    if score >= 50:
        return "已经记住一部分啦！建议先抓重点句，分段背诵，再连起来。"
    return "别着急，先读熟原文，从最短的一段开始，慢慢来一定可以！"


def _err(pos, orig, got, typ):
    return {"pos": int(pos) if pos is not None else None, "orig": orig, "got": got, "type": typ}


def _empty_result(mode, ref_len=0, metas=None):
    groups = {}
    for key, label in GROUP_LABELS:
        rows = [m for m in (metas or []) if m[key]]
        groups[label] = {"total": len(rows), "ok": 0, "passed": 0.0 if rows else 1.0,
                         "missed": [m["ch"] for m in rows][:8]}
    total_w = sum(m["weight"] for m in (metas or []))
    return {
        "ok": True, "score": 0, "accuracy": 0.0, "errors": [], "ref_len": ref_len, "got_len": 0,
        "missing": 0, "extra": 0, "wrong": 0, "mode": mode,
        "weights": {"total": round(total_w, 2), "got": 0.0, "groups": groups},
        "comment": comment_for(0, False), "tips": ["空着不填是 0 分，先写下你记得的内容吧。"],
    }


def _group_tips(groups):
    out = []
    for key, label in GROUP_LABELS:
        g = groups.get(label) or {}
        missed = g.get("missed") or []
        if g.get("total") and missed:
            out.append("%s失分：%s（权重更高，优先巩固）" % (label, "、".join(missed[:6])))
    return out


def check_text(poem, text):
    ref_text = poem["plain"]
    ref, ref_pos = norm_chars(ref_text)
    metas = analyze(poem)["metas"]
    if len(metas) != len(ref):  # 理论上不会发生，兜底为等权
        metas = [{"ch": ch, "weight": 1.0, "key": False, "hard": False, "error": False} for ch in ref]
    got, _ = norm_chars(text)
    if not got:
        res = _empty_result("text", len(ref), metas)
        res["comment"] = "还没有写下内容。先试着默写一句，再慢慢往下接，你一定可以！"
        return res
    # 先处理“字都对、顺序颠倒”的情况，避免被对齐算法误判成多字/漏字
    if len(ref) == len(got) and sorted(ref) == sorted(got):
        diffs = [i for i in range(len(ref)) if ref[i] != got[i]]
        if diffs:
            flags = [ref[i] == got[i] for i in range(len(ref))]
            errors = [_err(ref_pos[i], ref[i], got[i], "wrong") for i in diffs]
            summary = summarize(metas, flags, extra=0)
            score = int(round(summary["accuracy"] * 100))
            groups = summary["weights"]["groups"]
            return {
                "ok": True, "score": score, "accuracy": round(summary["accuracy"], 4), "errors": errors[:120],
                "ref_len": len(ref), "got_len": len(got), "missing": 0, "extra": 0, "wrong": len(diffs),
                "weights": summary["weights"],
                "comment": ("字都写对了，但有几处顺序颠倒了，理清句序再写一遍吧。"
                            if score >= 60 else comment_for(score, True, groups)),
                "tips": ["语序颠倒：" + "、".join(dict.fromkeys(e["orig"] for e in errors))[:80]] + _group_tips(groups),
                "mode": "text", "reordered": True,
            }
    sm = difflib.SequenceMatcher(None, ref, got, autojunk=False)
    errors = []
    flags = [False] * len(ref)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i1, i2):
                flags[k] = True
            continue
        if tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                errors.append(_err(ref_pos[i1 + k], ref[i1 + k], got[j1 + k], "wrong"))
            for k in range(n, i2 - i1):
                errors.append(_err(ref_pos[i1 + k], ref[i1 + k], "", "missing"))
            for k in range(n, j2 - j1):
                at = ref_pos[i1 + n] if i1 + n < len(ref_pos) else len(ref_text)
                errors.append(_err(at, "", got[j1 + k], "extra"))
        elif tag == "delete":
            for k in range(i1, i2):
                errors.append(_err(ref_pos[k], ref[k], "", "missing"))
        elif tag == "insert":
            at = ref_pos[i1] if i1 < len(ref_pos) else len(ref_text)
            for k in range(j1, j2):
                errors.append(_err(at, "", got[k], "extra"))
    errors.sort(key=lambda e: (e["pos"] if e["pos"] is not None else 10 ** 9))
    wrong = sum(1 for e in errors if e["type"] == "wrong")
    missing = sum(1 for e in errors if e["type"] == "missing")
    extra = sum(1 for e in errors if e["type"] == "extra")
    summary = summarize(metas, flags, extra=extra)
    accuracy = summary["accuracy"]
    groups = summary["weights"]["groups"]
    score = int(round(accuracy * 100))
    tips = _group_tips(groups)
    if wrong:
        tips.append("错字：" + "、".join(dict.fromkeys(e["orig"] for e in errors if e["type"] == "wrong" and e["orig"]))[:80])
    if missing:
        tips.append("漏字：" + "、".join(dict.fromkeys(e["orig"] for e in errors if e["type"] == "missing" and e["orig"]))[:80])
    if extra:
        tips.append("多写了 " + str(extra) + " 个字，注意不要顺手加字。")
    if not tips:
        tips.append("可以试试挖空默写，检查是否真的记住了。")
    return {
        "ok": True, "score": score, "accuracy": round(accuracy, 4), "errors": errors[:120],
        "ref_len": len(ref), "got_len": len(got), "missing": missing, "extra": extra, "wrong": wrong,
        "weights": summary["weights"],
        "comment": comment_for(score, True, groups), "tips": tips[:8], "mode": "text",
    }


def check_voice(poem, text):
    """语音背诵判分：识别文本与原文逐字对齐，同音字/多音字自动放行，重点难点易错点加权。"""
    ref_text = poem["plain"]
    ref, ref_pos = norm_chars(ref_text)
    metas = analyze(poem)["metas"]
    if len(metas) != len(ref):
        metas = [{"ch": ch, "weight": 1.0, "key": False, "hard": False, "error": False} for ch in ref]
    got, _ = norm_chars(text)
    if not got:
        res = _empty_result("voice", len(ref), metas)
        res["tips"] = ["没有听到内容。靠近麦克风，读慢一点再试一次。"]
        return res
    sm = difflib.SequenceMatcher(None, ref, got, autojunk=False)
    errors, homophones = [], []
    flags = [False] * len(ref)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i1, i2):
                flags[k] = True
            continue
        if tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                a, b = ref[i1 + k], got[j1 + k]
                if a == b:
                    flags[i1 + k] = True
                elif homophone(a, b):
                    flags[i1 + k] = True
                    homophones.append({"pos": ref_pos[i1 + k], "orig": a, "got": b, "type": "homophone"})
                else:
                    errors.append(_err(ref_pos[i1 + k], a, b, "wrong"))
            for k in range(n, i2 - i1):
                errors.append(_err(ref_pos[i1 + k], ref[i1 + k], "", "missing"))
            for k in range(n, j2 - j1):
                at = ref_pos[i1 + n] if i1 + n < len(ref_pos) else len(ref_text)
                errors.append(_err(at, "", got[j1 + k], "extra"))
        elif tag == "delete":
            for k in range(i1, i2):
                errors.append(_err(ref_pos[k], ref[k], "", "missing"))
        elif tag == "insert":
            at = ref_pos[i1] if i1 < len(ref_pos) else len(ref_text)
            for k in range(j1, j2):
                errors.append(_err(at, "", got[k], "extra"))
    errors.sort(key=lambda e: (e["pos"] if e["pos"] is not None else 10 ** 9))
    wrong = sum(1 for e in errors if e["type"] == "wrong")
    missing = sum(1 for e in errors if e["type"] == "missing")
    extra = sum(1 for e in errors if e["type"] == "extra")
    summary = summarize(metas, flags, extra=extra)
    accuracy = summary["accuracy"]
    groups = summary["weights"]["groups"]
    score = int(round(accuracy * 100))
    tips = _group_tips(groups)
    if homophones:
        uniq = list(dict.fromkeys(h["orig"] for h in homophones))
        tips.append("同音字已按正确计分：" + "、".join(uniq)[:60])
    if wrong:
        tips.append("听错或读错：" + "、".join(dict.fromkeys(e["orig"] for e in errors if e["type"] == "wrong" and e["orig"]))[:60])
    if missing:
        tips.append("漏读：" + "、".join(dict.fromkeys(e["orig"] for e in errors if e["type"] == "missing" and e["orig"]))[:60])
    if extra:
        tips.append("多读了 " + str(extra) + " 个字。")
    if not tips:
        tips.append("整篇读得很稳，可以试试关掉原文再背一次。")
    return {
        "ok": True, "score": score, "accuracy": round(accuracy, 4), "errors": errors[:120],
        "homophones": homophones[:60], "ref_len": len(ref), "got_len": len(got),
        "missing": missing, "extra": extra, "wrong": wrong,
        "weights": summary["weights"],
        "comment": comment_for(score, True, groups), "tips": tips[:8], "mode": "voice",
    }


def check_blank(poem, positions, answers):
    plain = poem["plain"]
    diff = analyze(poem)
    metas = diff["metas"]
    plain_meta = diff.get("plain_meta") or []
    answers = answers or {}
    rows, correct = [], 0
    total_w, correct_w = 0.0, 0.0
    group_rows = {key: [] for key, _ in GROUP_LABELS}
    for raw in positions:
        try:
            pos = int(raw)
        except (TypeError, ValueError):
            continue
        if pos < 0 or pos >= len(plain):
            continue
        orig = plain[pos]
        meta = (plain_meta[pos] if pos < len(plain_meta) else None) or {"weight": 1.0}
        val = answers.get(str(pos), answers.get(pos, ""))
        val_chars, _ = norm_chars(str(val))
        got = "".join(val_chars)
        if not got:
            typ = "missing"
        elif got == orig:
            typ = "ok"
            correct += 1
        elif homophone(orig, got):
            typ = "homophone"
            correct += 1
        else:
            typ = "wrong"
        ok = typ in ("ok", "homophone")
        w = float(meta.get("weight", 1.0))
        total_w += w
        if ok:
            correct_w += w
        for key, _label in GROUP_LABELS:
            if meta.get(key):
                group_rows[key].append((meta, ok))
        rows.append({"pos": pos, "orig": orig, "got": got, "type": typ, "ok": ok, "weight": w})
    total = len(rows)
    accuracy = (correct_w / total_w) if total_w else 0.0
    score = int(round(accuracy * 100)) if total else 0
    groups = {}
    for key, label in GROUP_LABELS:
        gr = group_rows[key]
        ok_n = sum(1 for _, ok in gr if ok)
        groups[label] = {"total": len(gr), "ok": ok_n,
                         "passed": round(ok_n / len(gr), 4) if gr else 1.0,
                         "missed": [m["ch"] for m, ok in gr if not ok][:8]}
    errors = [{"pos": r["pos"], "orig": r["orig"], "got": r["got"],
               "type": "missing" if r["type"] == "missing" else "wrong"} for r in rows if not r["ok"]]
    tips = _group_tips(groups)
    if any(r["type"] == "missing" for r in rows):
        tips.append("空着不填按 0 分计，先把空补上再提交。")
    if any(r["type"] == "wrong" for r in rows):
        tips.append("写错的字：" + "、".join(r["orig"] for r in rows if r["type"] == "wrong"))
    if not tips:
        tips.append("全部正确。可以增加挖空数量再挑战一次。")
    return {
        "ok": True, "score": score, "accuracy": round(accuracy, 4),
        "errors": errors, "blanks": rows, "correct": correct, "total": total,
        "weights": {"total": round(total_w, 2), "got": round(correct_w, 2), "groups": groups},
        "comment": comment_for(score, total > 0, groups), "tips": tips[:8], "mode": "blank",
    }


def check_blank_sentences(poem, sentences, indices, answers):
    """挖句判分：按句比对，标点不参与，句内按汉字相似度给部分分。"""
    sentences = sentences or []
    answers = answers or {}
    rows, correct = [], 0
    got_w, total_w = 0.0, 0.0
    for raw in indices:
        try:
            sidx = int(raw)
        except (TypeError, ValueError):
            continue
        if sidx < 0 or sidx >= len(sentences):
            continue
        item = sentences[sidx]
        orig_text = str(item.get("text") or "").strip()
        orig_chars, _ = norm_chars(orig_text)
        if not orig_chars:
            continue
        orig = "".join(orig_chars)
        val = answers.get(str(sidx), answers.get("s%d" % sidx, answers.get("sentence:%d" % sidx, "")))
        got_chars, _ = norm_chars(str(val))
        got = "".join(got_chars)
        if not got:
            ratio, typ = 0.0, "missing"
        elif got == orig:
            ratio, typ = 1.0, "ok"
            correct += 1
        elif len(got) == len(orig) and all(a == b or homophone(a, b) for a, b in zip(orig, got)):
            ratio, typ = 1.0, "homophone"
            correct += 1
        else:
            ratio = difflib.SequenceMatcher(None, orig, got, autojunk=False).ratio()
            typ = "ok" if ratio >= 0.99 else "wrong"
            if typ == "ok":
                correct += 1
        w = float(len(orig))
        total_w += w
        got_w += w * ratio
        rows.append({"sidx": sidx, "text": orig_text, "orig": orig_text, "got": str(val or "").strip()[:80],
                     "type": typ, "ok": typ in ("ok", "homophone"), "ratio": round(ratio, 3), "weight": w})
    total = len(rows)
    accuracy = (got_w / total_w) if total_w else 0.0
    score = int(round(accuracy * 100)) if total else 0
    errors = [{"pos": r["sidx"], "orig": r["text"][:40], "got": (r["got"] or "")[:40],
               "type": "missing" if r["type"] == "missing" else "wrong"} for r in rows if not r["ok"]]
    tips = []
    if any(r["type"] == "missing" for r in rows):
        tips.append("空着的句子按 0 分计，先把整句补上再提交。")
    if any(r["type"] == "wrong" for r in rows):
        tips.append("有句子没写完整或写错字，对照原文再顺一遍。")
    if any(r["type"] == "homophone" for r in rows):
        tips.append("同音字已按正确计分。")
    if not tips:
        tips.append("整句全部写对，可以试试增加挖句数量。")
    return {
        "ok": True, "score": score, "accuracy": round(accuracy, 4),
        "errors": errors, "blanks": rows, "correct": correct, "total": total,
        "unit": "sentence",
        "weights": {"total": round(total_w, 2), "got": round(got_w, 2), "groups": {}},
        "comment": comment_for(score, total > 0), "tips": tips[:8], "mode": "blank",
    }