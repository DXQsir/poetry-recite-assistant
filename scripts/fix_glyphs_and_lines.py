# -*- coding: utf-8 -*-
"""2026-12-18 数据修复：
1. 处理正文里的缺字占位符 □（《定风波令》补“乍见”，其余 16 篇残缺严重的词作移出诗库）。
2. 移除正文里混入的“一作/通：”校勘夹注（51 篇）。
3. 将 53 个非 BMP 生僻字替换为可正常显示、读音一致的 BMP 通用/繁体字，并补齐逐字拼音。
4. 调整词作分段：短句按语气并入相邻句，避免“相并。”“向道。”这类 2 字孤行。
5. 同步重建 plain / lines / py_chars。
"""
import difflib
import json
import os
import re
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "poems.json")
BACKUP = os.path.join(ROOT, "data", "poems.json.bak_glyphfix_20261218")
UNIHAN = os.path.join(os.environ.get("TEMP", ""), "Unihan.zip")

REMOVE_IDS = {790, 822, 827, 861, 892, 1026, 1040, 1058, 1063, 1064,
              1258, 1287, 1348, 1573, 1705, 1711}
FIX_881 = ("□见。", "乍见。")

MANUAL_MAP = {
    "𡋯": ("薄", "bó"),
    "𥳇": ("蕧", "fù"),
    "𦋺": ("罽", "jì"),
    "𦶟": ("爇", "ruò"),
    "𧞔": ("解", "jiě"),
    "𨠨": ("酒", "jiǔ"),
    "𫗇": ("飏", "yáng"),
}

NOTE_RE = re.compile(r"[（(][^（）()]*?(?:一作|亦作|通[：:])[^（）()]*?[）)]", re.S)


def load_unihan(chars):
    variants, reading = {}, {}
    if not os.path.exists(UNIHAN):
        return variants, reading
    z = zipfile.ZipFile(UNIHAN)
    for line in z.read("Unihan_Variants.txt").decode("utf-8").splitlines():
        if line.startswith("#") or "\t" not in line:
            continue
        cp, field, val = line.split("\t")[:3]
        ch = chr(int(cp[2:], 16))
        if ch not in chars:
            continue
        for part in val.split():
            tok = part.split("<")[0]
            if tok.startswith("U+"):
                cc = chr(int(tok[2:], 16))
                if ord(cc) <= 0xFFFF:
                    variants.setdefault(ch, []).append(cc)
    for line in z.read("Unihan_Readings.txt").decode("utf-8").splitlines():
        if line.startswith("#") or "\t" not in line:
            continue
        cp, field, val = line.split("\t")[:3]
        ch = chr(int(cp[2:], 16))
        if ch in chars and field == "kMandarin":
            reading[ch] = val.strip()
    return variants, reading


def align_py(old, new, old_py, filled):
    """按 SequenceMatcher 对齐新旧正文的 py_chars，删除夹注/换行、补新增字。"""
    out = [None] * len(new)
    sm = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(j2 - j1):
                out[j1 + k] = old_py[i1 + k] if i1 + k < len(old_py) else None
        elif tag == "replace":
            for k in range(j2 - j1):
                oi = i1 + k if i1 + k < i2 else i2 - 1
                py = old_py[oi] if 0 <= oi < len(old_py) else None
                if not py:
                    py = filled.get(new[j1 + k])
                out[j1 + k] = py
        elif tag == "insert":
            for k in range(j2 - j1):
                out[j1 + k] = filled.get(new[j1 + k])
    return out


def clean_notes(content):
    new = NOTE_RE.sub("", content)
    # 去掉夹注跨行移除后可能残留的行首尾空白
    new = "\n".join(ln.strip() for ln in new.split("\n"))
    new = re.sub(r"\n{3,}", "\n\n", new)
    return new


def han_count(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def merge_ci_lines(content, old_lines):
    """把词中的 2-4 字短句按语气并入相邻句。"""
    parts = content.split("\n")
    items = []
    for i, txt in enumerate(parts):
        trans = ""
        if i < len(old_lines) and isinstance(old_lines[i], dict):
            trans = (old_lines[i].get("trans") or "").strip()
        items.append({"text": txt, "trans": trans})
    changed = False
    i = 0
    guard = 0
    while i < len(items) and guard < 800:
        guard += 1
        cur = items[i]["text"]
        h = han_count(cur)
        if not cur.strip() or h == 0 or h > 4:
            i += 1
            continue
        ends_join_next = cur.rstrip().endswith(("，", ",", "、", "：", ":", "？", "?", "！", "!"))
        if ends_join_next:
            # 并入下一非空句
            j = i + 1
            while j < len(items) and not items[j]["text"].strip():
                j += 1
            if j < len(items):
                items[i]["text"] = cur + items[j]["text"]
                items[i]["trans"] = " ".join(x for x in [items[i]["trans"], items[j]["trans"]] if x)
                del items[j]
                changed = True
                continue
        # 句号等收尾的短句并入上一句
        if i > 0 and items[i - 1]["text"].strip():
            items[i - 1]["text"] = items[i - 1]["text"] + cur
            items[i - 1]["trans"] = " ".join(x for x in [items[i - 1]["trans"], items[i]["trans"]] if x)
            del items[i]
            changed = True
            i = max(0, i - 1)
            continue
        # 段首短句则并入下一句
        j = i + 1
        while j < len(items) and not items[j]["text"].strip():
            j += 1
        if j < len(items):
            items[i]["text"] = cur + items[j]["text"]
            items[i]["trans"] = " ".join(x for x in [items[i]["trans"], items[j]["trans"]] if x)
            del items[j]
            changed = True
            continue
        i += 1
    return "\n".join(x["text"] for x in items), items, changed


def main():
    if not os.path.exists(BACKUP):
        shutil.copy2(DATA, BACKUP)
    poems = json.load(open(DATA, encoding="utf-8"))
    print("before", len(poems), "featured", sum(1 for p in poems if p.get("featured")))

    # 找到全部非 BMP 字并生成替换表
    nonbmp = sorted({c for p in poems for c in p["content"] if ord(c) > 0xFFFF})
    variants, reading = load_unihan(set(nonbmp))
    glyph_map = {}
    glyph_py = {}
    for ch in nonbmp:
        if ch in MANUAL_MAP:
            to, py = MANUAL_MAP[ch]
        elif ch in variants and variants[ch]:
            to = variants[ch][0]
            # 䫻 在扩展 A 区，部分手机字体仍不稳，改用常见“飏”
            if ch == "𫗇":
                to, py = "飏", "yáng"
            else:
                py = reading.get(ch, "")
        else:
            to, py = "□", reading.get(ch, "")
        glyph_map[ch] = to
        glyph_py[ch] = py
    assert all(ord(v) <= 0xFFFF for v in glyph_map.values() if v != "□"), glyph_map
    print("nonbmp", len(nonbmp), "unmapped", [k for k, v in glyph_map.items() if v == "□"])

    kept = []
    fixed_881 = False
    note_cleaned = 0
    ci_merged = 0
    glyph_poems = 0
    for p in poems:
        if p["id"] in REMOVE_IDS:
            continue
        align_old = p["content"]
        old_lines_orig = p.get("lines") or []
        old_py = list(p.get("py_chars") or [])
        filled = {}

        # 881 补字
        if p["id"] == 881:
            assert FIX_881[0] in align_old, align_old
            p["content"] = align_old.replace(*FIX_881)
            filled["乍"] = "zhà"
            fixed_881 = True

        # 夹注清理
        before_notes = p["content"]
        p["content"] = clean_notes(p["content"])
        if p["content"] != before_notes:
            note_cleaned += 1

        # 非 BMP 字替换
        if any(ord(c) > 0xFFFF for c in p["content"]):
            glyph_poems += 1
            new_chars = []
            for c in p["content"]:
                if ord(c) > 0xFFFF:
                    rep = glyph_map.get(c, "□")
                    if rep == "□":
                        raise SystemExit("unmapped glyph %r in %s" % (c, p["title"]))
                    new_chars.append(rep)
                    py = glyph_py.get(c) or reading.get(c) or ""
                    if py:
                        filled[rep] = py
                else:
                    new_chars.append(c)
            p["content"] = "".join(new_chars)

        # py_chars 对齐（若后面还会合并词句，先对齐当前版本）
        p["py_chars"] = align_py(align_old, p["content"], old_py, filled)
        old_content = p["content"]

        # 词作短句合并
        rebuilt_lines = None
        if p.get("genre") == "词":
            old_lines = old_lines_orig
            # 先将现有 lines 对应到清理夹注后的行（词作极少夹注）
            if len(old_lines) == len(old_content.split("\n")):
                pre_lines = old_lines
            else:
                pre_lines = [{"text": ln, "trans": ""} for ln in old_content.split("\n")]
            merged_content, merged_items, changed = merge_ci_lines(p["content"], pre_lines)
            if changed:
                ci_merged += 1
                old_c = p["content"]
                old_py2 = p["py_chars"]
                p["content"] = merged_content
                p["py_chars"] = align_py(old_c, merged_content, old_py2, {})
                rebuilt_lines = merged_items

        # plain / lines / py_chars 收尾
        if not p.get("content"):
            raise SystemExit("empty content %s" % p["id"])
        p["plain"] = p["content"].replace("\n", "")
        assert len(p["py_chars"]) == len(p["content"]), (p["id"], len(p["py_chars"]), len(p["content"]))
        if rebuilt_lines is not None:
            p["lines"] = [{"text": x["text"], "trans": x["trans"]} for x in rebuilt_lines]
        else:
            new_lines = p["content"].split("\n")
            old_lines = p.get("lines") or []
            if len(old_lines) == len(new_lines):
                # 字替换 / 无行数变化
                for i, ln in enumerate(new_lines):
                    if isinstance(old_lines[i], dict):
                        old_lines[i]["text"] = ln
                    else:
                        old_lines[i] = {"text": ln, "trans": ""}
                p["lines"] = old_lines
            else:
                # 夹注清理导致行数变化：保留按行翻译（这些篇目通常无逐行翻译）
                trans_by_old = []
                for i, ol in enumerate(old_lines):
                    if isinstance(ol, dict) and (ol.get("trans") or "").strip():
                        trans_by_old.append(ol["trans"].strip())
                trans_text = " ".join(trans_by_old)
                p["lines"] = [{"text": ln, "trans": trans_text if i == 0 and trans_text else ""}
                              for i, ln in enumerate(new_lines)]
        # 确保 lines 文本与 content 完全一致
        assert [l["text"] for l in p["lines"]] == p["content"].split("\n"), p["id"]

        # 仍然存在的缺字符号：记录（应为空）
        if "□" in p["content"] or "\ufffd" in p["content"]:
            raise SystemExit("still broken char in %s: %r" % (p["id"], p["content"]))
        kept.append(p)

    json.dump(kept, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("after", len(kept), "featured", sum(1 for p in kept if p.get("featured")))
    print("removed", len(poems) - len(kept), "fixed881", fixed_881,
          "notes", note_cleaned, "ci_merged", ci_merged, "glyph_poems", glyph_poems)

    # 清理指向已移除诗文的 quotes
    qpath = os.path.join(ROOT, "data", "quotes.json")
    if os.path.exists(qpath):
        qs = json.load(open(qpath, encoding="utf-8"))
        kept_ids = {p["id"] for p in kept}
        before = len(qs)
        qs = [q for q in qs if int(q.get("poem_id") or 0) == 0 or int(q.get("poem_id") or 0) in kept_ids]
        if len(qs) != before:
            shutil.copy2(qpath, qpath + ".bak_glyphfix_20261218")
            json.dump(qs, open(qpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("quotes", before, "->", len(qs))


if __name__ == "__main__":
    main()