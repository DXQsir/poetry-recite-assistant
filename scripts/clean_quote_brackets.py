# -*- coding: utf-8 -*-
"""清理名言库中的舞台提示 / 校勘括号（可重复执行）。"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "quotes.json")
HAN = re.compile(r"[\u4e00-\u9fff]")


def clean(text):
    s = str(text or "")
    s = re.sub(r"[（(][^（）()]*[）)]", "", s)
    s = re.sub(r"[【〔][^【】〔〕]*[】〕]", "", s)
    # 缺少左括号的校勘残留：“明月一作：日月)抽刀……”
    s = re.sub(r"^[^（）()\n]{1,16}?(?:一作|通：)[^（）()\n]{0,12}?[)）]", "", s)
    s = re.sub(r"[\[\]]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^[，。、；：！？,.;:!?\s]+", "", s)
    s = re.sub(r"[，。、；：,;:\s]+$", "", s)
    return s


def main():
    q = json.load(open(PATH, encoding="utf-8"))
    out, seen = [], set()
    changed = removed = 0
    for it in q:
        old = it.get("q", "")
        new = clean(old)
        if new != old:
            changed += 1
            if len(new) < 4 or not HAN.search(new):
                removed += 1
                continue
            it = dict(it)
            it["q"] = new
        if new in seen:
            removed += 1
            continue
        seen.add(new)
        out.append(it)
    json.dump(out, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    left = [x["q"] for x in out if re.search(r"[()（）【】〔〕\[\]]", x.get("q", ""))]
    print("quotes: %d -> %d, changed %d, removed %d, residual %d" % (len(q), len(out), changed, removed, len(left)))
    return 0 if not left else 1


if __name__ == "__main__":
    raise SystemExit(main())
