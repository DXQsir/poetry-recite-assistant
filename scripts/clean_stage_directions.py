"""清理诗文正文/译文里的角色与舞台提示括号（如（生）（旦唱）（正末云）（下））。

说明：
- 只清理正文、plain、lines、translation，不动标题里的「（其一）（第二本）」等篇目编号。
- py_chars 是「按正文逐字对齐」的拼音数组（含换行占位 None），删除括号时同步删除对应位置，
  保证逐字注音与正文仍然严格等长。
- 原本的空行（诗节分隔）保留；整行只有舞台提示、清理后没有汉字的行才整行去掉。
- 可重复执行（幂等）。
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POEMS = os.path.join(ROOT, "data", "poems.json")

ROUND_RE = re.compile(r"[（(][^（()）]{1,60}[）)]")
CURVE_RE = re.compile(r"[【〔][^】〕]{1,20}[】〕]")
SQUARE_RE = re.compile(r"\[([^\[\]]{1,12})\]")
BRACKET_RE = re.compile(r"[（(][^（()）]{1,60}[）)]|[【〔][^】〕]{1,20}[】〕]|\[[^\[\]]{1,12}\]")
CJK_RE = re.compile(r"[\u4e00-\u9fa5]")
PUNCT = "，。！？；、："
LEAD_STRIP = "，、；：。"


def clean_line_with_py(line, py):
    """按相同下标同时删除括号与多余标点，返回 (新文本, 新拼音列表 或 None)。"""
    py_ok = isinstance(py, list) and len(py) == len(line)
    n = len(line)
    drop = [False] * n
    # 方括号 [字] 是校勘里补的字，只去掉括号、保留里面字；圆括号/曲牌括号整段去掉
    for m in SQUARE_RE.finditer(line):
        drop[m.start()] = True
        drop[m.end() - 1] = True
    for m in ROUND_RE.finditer(line):
        for i in range(m.start(), m.end()):
            drop[i] = True
    for m in CURVE_RE.finditer(line):
        for i in range(m.start(), m.end()):
            drop[i] = True
    for i, ch in enumerate(line):
        if ch.isspace():
            drop[i] = True
    # 合并连续标点
    punct_idx = [i for i, ch in enumerate(line) if not drop[i] and ch in PUNCT]
    for a, b in zip(punct_idx, punct_idx[1:]):
        if all(drop[i] or line[i] in PUNCT for i in range(a + 1, b)):
            if line[b] == "。" or line[a] not in "。！？":
                drop[a] = True
            else:
                drop[b] = True
    # 去掉行首、行尾悬空标点
    vis = [i for i in range(n) if not drop[i]]
    k = 0
    while k < len(vis) and line[vis[k]] in LEAD_STRIP:
        drop[vis[k]] = True
        k += 1
    k = len(vis) - 1
    while k >= 0 and line[vis[k]] in "，、；：":
        drop[vis[k]] = True
        k -= 1
    text = "".join(line[i] for i in range(n) if not drop[i])
    if py_ok:
        out_py = [py[i] for i in range(n) if not drop[i]]
        return text, out_py
    return text, None


def split_py_lines(content, py):
    if not isinstance(py, list) or len(py) != len(content):
        return None
    segs, cur = [], []
    for ch, p in zip(content, py):
        if ch == "\n":
            segs.append(cur)
            cur = []
        else:
            cur.append(p)
    segs.append(cur)
    return segs


def clean_content(content, py_chars):
    lines = content.split("\n")
    py_lines = split_py_lines(content, py_chars)
    kept_lines, kept_py = [], []
    for i, ln in enumerate(lines):
        if ln.strip() == "":
            # 原本的诗节空行保留
            kept_lines.append("")
            if py_lines is not None:
                kept_py.append([])
            continue
        pl = py_lines[i] if py_lines is not None else None
        t, p = clean_line_with_py(ln, pl)
        if not CJK_RE.search(t):
            continue
        kept_lines.append(t)
        if py_lines is not None:
            kept_py.append(p if p is not None else [])
    new_content = "\n".join(kept_lines)
    # 去掉首尾空行
    new_content = re.sub(r"^\n+|\n+$", "", new_content)
    if py_lines is not None and kept_py:
        # 对应去掉首尾空行
        while kept_lines and kept_lines[0] == "":
            kept_lines.pop(0)
            kept_py.pop(0)
        while kept_lines and kept_lines[-1] == "":
            kept_lines.pop()
            kept_py.pop()
        out_py = []
        for idx, pl in enumerate(kept_py):
            if idx:
                out_py.append(None)  # 换行占位
            out_py.extend(pl)
        if len(out_py) != len(new_content):
            new_py = None
        else:
            new_py = out_py
    else:
        new_py = py_chars
    return new_content, new_py


def unwrap_square(t):
    return SQUARE_RE.sub(lambda m: m.group(1), t)


def clean_text_only(t, stage=True):
    if not t:
        return t
    t = unwrap_square(t)
    if stage:
        t = ROUND_RE.sub("", t)
        t = CURVE_RE.sub("", t)
    t = re.sub(r"\s+", "", t)
    t = re.sub(r"[，。！？；、：]{2,}", lambda m: "。" if "。" in m.group(0) else m.group(0)[0], t)
    t = re.sub(r"^[，、；：。]+", "", t)
    t = re.sub(r"[，、；：]+([。！？])", r"\1", t)
    t = re.sub(r"[，、；：]+$", "", t)
    return t


def main():
    data = json.load(open(POEMS, encoding="utf-8"))
    poems = data.get("poems") if isinstance(data, dict) else data
    changed = 0
    for p in poems:
        old_content = p.get("content") or ""
        if not BRACKET_RE.search(old_content):
            continue
        had_stage = bool(ROUND_RE.search(old_content) or CURVE_RE.search(old_content))
        old_py = p.get("py_chars")
        new_content, new_py = clean_content(old_content, old_py)
        if not new_content or not CJK_RE.search(new_content):
            print("skip (empty):", p["id"], p["title"])
            continue
        p["content"] = new_content
        p["plain"] = new_content.replace("\n", "")
        if new_py is not None:
            p["py_chars"] = new_py
        # lines 独立清洗（有的篇目 lines 按句/按段分组，与 content 的换行并不一一对应）
        new_lines = []
        for l in (p.get("lines") or []):
            lt = clean_text_only((l or {}).get("text", "") or "", stage=had_stage)
            if not CJK_RE.search(lt):
                continue
            row = dict(l)
            row["text"] = lt
            new_lines.append(row)
        if new_lines:
            p["lines"] = new_lines
        p["translation"] = clean_text_only(p.get("translation") or "", stage=had_stage)
        for k in ("background", "analysis", "summary"):
            if p.get(k):
                p[k] = clean_text_only(p[k], stage=False)
        for k in ("key_lines", "hard_lines"):
            if p.get(k):
                vals = [clean_text_only(x, stage=False) for x in p[k]]
                p[k] = [x for x in vals if x and CJK_RE.search(x)]
        changed += 1
    json.dump(data, open(POEMS, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("cleaned poems:", changed)


if __name__ == "__main__":
    main()