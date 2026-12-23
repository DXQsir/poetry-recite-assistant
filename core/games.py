# -*- coding: utf-8 -*-
"""小玩法题库：上下句接龙 / 飞花令 / 猜古诗文 / 猜作者。"""
import random
import re

KINDS = [
    {"kind": "chain", "name": "上下句接龙", "icon": "🔗", "desc": "给出一句，接出下一句",
     "rule": "每局 5 题，选出正确的下一句，答对越多分数越高。"},
    {"kind": "feihua", "name": "飞花令", "icon": "🌸", "desc": "看令字默写含令字的诗句",
     "rule": "每局 5 题，自己写出含令字的完整诗句（不少于 4 字，可看提示）；诗库中能匹配到即算答对。"},
    {"kind": "guess_poem", "name": "猜古诗文", "icon": "🔍", "desc": "读译文线索，猜出篇名",
     "rule": "每局 5 题，根据译文或名句线索选出对应的篇名。"},
    {"kind": "guess_author", "name": "猜作者", "icon": "🧠", "desc": "读名句，猜出自哪位诗人",
     "rule": "每局 5 题，根据名句选出作者。"},
]
KIND_MAP = {k["kind"]: k for k in KINDS}
STAGE_NAMES = ["小学", "初中", "高中"]
ROUNDS = 5
FEIHUA_CHARS = list("花月风雨山水春云江雪日天人")
HAN = re.compile(r"[\u4e00-\u9fa5]")


def norm_stage(stage):
    """玩法难度学段：空 / 全部 视为不限学段，其余只接受小学 / 初中 / 高中。"""
    s = str(stage or "").strip()
    return s if s in STAGE_NAMES else ""


def _featured(ds, stage=None):
    stage = norm_stage(stage)
    pool = [p for p in ds.poems
            if (p.get("featured") or p.get("famous")) and len(p.get("plain") or "") >= 8
            and ds.sentences(p) and (not stage or p.get("stage") == stage)]
    if stage and len(pool) < 8:
        # 该学段题量不足时退回全库，保证玩法可用
        return [p for p in ds.poems if (p.get("featured") or p.get("famous"))
                and len(p.get("plain") or "") >= 8 and ds.sentences(p)] or list(ds.poems)
    return pool or list(ds.poems)


def _sent_pool(ds, stage=None):
    """(poem, sentence_text, sent_list) 列表：只取长度适中的句子，适合做选项。"""
    out = []
    for p in _featured(ds, stage):
        sents = ds.sentences(p)
        for s in sents:
            t = str(s.get("text") or "").strip()
            han = len(HAN.findall(t))
            if 4 <= han <= 22 and len(t) <= 30:
                out.append((p, t, sents))
    return out


def _shuffle_options(rnd, correct, distractors):
    seen = {correct}
    opts = []
    for d in distractors:
        d = str(d or "").strip()
        if d and d not in seen:
            seen.add(d)
            opts.append(d)
        if len(opts) >= 3:
            break
    merged = opts + [correct]
    rnd.shuffle(merged)
    return merged, merged.index(correct)


def _q_chain(ds, rnd, sent_pool, used_poems, used_prompts, stage=None):
    cands = []
    for p in _featured(ds, stage):
        if p["id"] in used_poems:
            continue
        sents = ds.sentences(p)
        if len(sents) < 2:
            continue
        for k in range(len(sents) - 1):
            a = str(sents[k]["text"]).strip()
            b = str(sents[k + 1]["text"]).strip()
            if 4 <= len(HAN.findall(a)) <= 22 and 4 <= len(HAN.findall(b)) <= 22:
                cands.append((p, a, b))
    if not cands:
        return None
    cands = [c for c in cands if c[2] not in used_prompts] or cands
    p, a, b = rnd.choice(cands)
    used_poems.add(p["id"])
    used_prompts.add(b)
    distractors = [s[1] for s in sent_pool if s[0]["id"] != p["id"] and s[1] != b]
    rnd.shuffle(distractors)
    opts, ans = _shuffle_options(rnd, b, distractors)
    return {
        "kind": "chain",
        "prompt": "上句：「%s」" % a,
        "ask": "下一句是什么？",
        "options": opts, "answer": ans,
        "explain": "出自《%s》（%s）\n%s，%s" % (
            p["title"], p["author"], a.rstrip("，。！？；、,.!?;"), b),
        "source": {"poem_id": p["id"], "title": p["title"], "author": p["author"]},
    }


def _q_feihua(ds, rnd, sent_pool, used_chars, used_prompts):
    """飞花令升级版：给令字默写完整诗句，按诗库校验，不再做四选一。"""
    chars = FEIHUA_CHARS[:]
    rnd.shuffle(chars)
    for ch in chars:
        if ch in used_chars:
            continue
        good = [s for s in sent_pool if ch in s[1] and s[1] not in used_prompts]
        # 至少要有若干可选诗句，避免生僻令字让人完全想不起来
        if len(good) < 4:
            continue
        p, sent, _ = rnd.choice(good)
        used_chars.add(ch)
        used_prompts.add(sent)
        han_len = len(HAN.findall(sent))
        han_text = "".join(HAN.findall(sent))
        return {
            "kind": "feihua", "type": "text", "char": ch,
            "prompt": "飞花令 · 令字「%s」" % ch,
            "ask": "请写出一句含「%s」字的古诗文（不少于 4 字，可点提示）" % ch,
            "options": [], "answer": -1,
            "reference": sent,
            "reference_source": "《%s》· %s" % (p["title"], p["author"]),
            "hint1": "提示①：出自《%s》· %s" % (p["title"], p["author"]),
            "hint2": "提示②：首字「%s」，共 %d 字" % (han_text[:1], han_len),
            "explain": "参考答案：《%s》%s「%s」。只要写出的诗句含「%s」字且在诗库中能匹配到，就算答对。" % (
                p["title"], p["author"], sent, ch),
            "source": {"poem_id": p["id"], "title": p["title"], "author": p["author"]},
        }
    return None


def feihua_match(ds, ch, text):
    """校验飞花令输入：去标点后不少于 4 个汉字、含令字，并匹配诗库中的完整诗句。

    返回 (match, reason)。match 为 {"poem": p, "sentence": sent} 或 None。
    """
    norm = "".join(HAN.findall(str(text or "")))
    if len(norm) < 4:
        return None, "诗句太短了，至少写 4 个汉字"
    if ch not in norm:
        return None, "这句里没有令字「%s」" % ch
    for p in ds.poems:
        for s in ds.sentences(p):
            sent = str(s.get("text") or "").strip()
            sn = "".join(HAN.findall(sent))
            if len(sn) < 4 or ch not in sn:
                continue
            # 完全一致，或用户在诗句外多写了题目/作者也认可
            if norm == sn or (len(norm) > len(sn) and sn in norm):
                return {"poem": p, "sentence": sent}, ""
    return None, "诗库中没有匹配到这句，检查一下错别字，或换一句试试"


def _q_guess_poem(ds, rnd, used_poems, used_prompts, stage=None):
    pool = []
    for p in _featured(ds, stage):
        if p["id"] in used_poems:
            continue
        trans = str(p.get("translation") or "").strip()
        first = ""
        sents = ds.sentences(p)
        if sents:
            first = str(sents[0]["text"]).strip()
        clue = trans if len(trans) >= 12 and p["title"] not in trans else ""
        if not clue and first:
            # 用名句做线索：把同篇标题从提示里剥离
            clue = "名句：「%s」" % first
        if not clue or clue in used_prompts:
            continue
        pool.append((p, clue))
    if not pool:
        return None
    p, clue = rnd.choice(pool)
    if len(clue) > 56:
        clue = clue[:55] + "…"
    used_poems.add(p["id"])
    used_prompts.add(clue)
    opts = ["《%s》· %s" % (p["title"], p["author"])]
    others = [x for x in _featured(ds, stage) if x["id"] != p["id"] and x["title"]]
    rnd.shuffle(others)
    # 优先同朝代或同体裁的干扰项，更有区分度
    others.sort(key=lambda x: (x["dynasty"] != p["dynasty"], x["genre"] != p["genre"]))
    for o in others:
        label = "《%s》· %s" % (o["title"], o["author"])
        if label not in opts:
            opts.append(label)
        if len(opts) >= 4:
            break
    if len(opts) < 4:
        return None
    correct = opts[0]
    rnd.shuffle(opts)
    return {
        "kind": "guess_poem",
        "prompt": clue,
        "ask": "这则线索说的是哪一篇？",
        "options": opts, "answer": opts.index(correct),
        "explain": "《%s》· %s（%s）\n%s" % (p["title"], p["author"], p["dynasty"], clue),
        "source": {"poem_id": p["id"], "title": p["title"], "author": p["author"]},
    }


def _q_guess_author(ds, rnd, used_poems, used_prompts, stage=None):
    pool = []
    for p in _featured(ds, stage):
        if p["id"] in used_poems:
            continue
        sents = ds.sentences(p)
        if not sents:
            continue
        line = str(sents[0]["text"]).strip()
        if not (4 <= len(HAN.findall(line)) <= 24) or line in used_prompts:
            continue
        pool.append((p, line))
    if not pool:
        return None
    p, line = rnd.choice(pool)
    used_poems.add(p["id"])
    used_prompts.add(line)
    author = p["author"]
    opts = [author]
    others = [x["author"] for x in _featured(ds, stage) if x["author"] != author]
    rnd.shuffle(others)
    for a in others:
        if a and a not in opts:
            opts.append(a)
        if len(opts) >= 4:
            break
    if len(opts) < 4:
        return None
    correct = author
    rnd.shuffle(opts)
    return {
        "kind": "guess_author",
        "prompt": "「%s」" % line,
        "ask": "这句出自哪位作者？",
        "options": opts, "answer": opts.index(correct),
        "explain": "出自《%s》，作者是%s（%s）。" % (p["title"], author, p["dynasty"]),
        "source": {"poem_id": p["id"], "title": p["title"], "author": p["author"]},
    }


def build_round(ds, kind, seed=None, stage=None):
    """生成一局 5 道题（含答案，仅服务端保存）。stage 为小学 / 初中 / 高中时按学段难度出题。"""
    stage = norm_stage(stage)
    rnd = random.Random(seed if seed is not None else random.randrange(1 << 30))
    sent_pool = _sent_pool(ds, stage)
    used_poems, used_prompts, used_chars = set(), set(), set()
    questions = []
    for _ in range(ROUNDS * 4):
        if len(questions) >= ROUNDS:
            break
        q = None
        if kind == "chain":
            q = _q_chain(ds, rnd, sent_pool, used_poems, used_prompts, stage)
        elif kind == "feihua":
            q = _q_feihua(ds, rnd, sent_pool, used_chars, used_prompts)
        elif kind == "guess_poem":
            q = _q_guess_poem(ds, rnd, used_poems, used_prompts, stage)
        elif kind == "guess_author":
            q = _q_guess_author(ds, rnd, used_poems, used_prompts, stage)
        if q:
            questions.append(q)
    return questions