# -*- coding: utf-8 -*-
"""字词难度与权重：决定哪些字需要注音、哪些属于重点 / 难点 / 易错点。

规则（依据《通用规范汉字表》一级字表 3500 常用字，data/common_chars_3500.txt）：
  - 生僻字：不在 3500 常用字表中 → 需要注音，计入「难点」；
  - 多音字：不在常见虚词停用表中的多音字 → 需要注音，计入「难点」「易错点」；
  - 注释词：诗文自带字词注释里的字 → 计入「重点」「易错点」；
  - 重点句（key_lines）里的字 → 计入「重点」；
  - 难点句（hard_lines）里的字 → 计入「难点」。

计分权重：基础 1.0，是重点 +1.0，是难点 +1.0，是易错点 +1.0（最高 4.0）。
这样重点、难点、易错点答错时对分数的影响更大，符合背诵检查的导向。
"""
import os
import re

from pypinyin import Style, pinyin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMON_PATH = os.path.join(ROOT, "data", "common_chars_3500.txt")

_COMMON = None
_READING_CACHE = {}

# 这些字虽然是多音字，但太常见，标注音会满屏都是，不纳入“需要注音”
POLY_STOP = set("的了着地得吗呢吧啊呀嘛哦么之乎者也而其于与及和就都也很又还一不有在是我你他她它们个这那")

# 中小学常见的多音字（只收真正容易读错、值得注音的，不依赖 pypinyin 的冷僻异读）
POLY_SET = set(
    "行长重还看为地着得了乐藏数种少好分处相间难中空应传便给当觉教结解尽强省参差和载兴"
    "横供喝假济奇骑曲圈任散丧色折舍什似宿提调吐瓦鲜纤相降校血燕叶与择扎占涨正种转幢"
    "朝称盛乘冲臭畜创倒度发缝干更勾观冠号划华晃混几系将禁劲卷卡量笼露落埋没蒙模宁弄"
    "排胖喷片漂屏迫铺切亲厦苫识熟汤委吓咽粘大车单弹钉都读肚端答薄柏暴背奔辟扁便别"
    "剥泊搏参曾叉差颤场嘲车称澄盛匙仇臭处创伺攒撮逮担弹当倒得提的调跌订斗读度囤"
    "恶发番坊分缝佛服脯杆葛给更颈勾骨谷冠观纶龟过哈还汗号喝横哄华划晃会混豁几亟"
    "系夹间将嚼侥角脚教结解禁劲卷倔卡看坷壳空夸拉落累擂笼露绿埋蔓没闷蒙靡模抹牟"
    "娜难宁拗排胖刨炮喷片漂撇屏泊铺仆奇泊栖骑浅强悄翘切亲曲圈任撒塞丧扫色厦扇少"
    "折舍什似熟数说宿削巷削校血咽燕应佣与吁载攒脏择扎轧粘涨正中种重轴转幢着作"
)

GROUP_LABELS = (("key", "重点"), ("hard", "难点"), ("error", "易错点"))


def common_set():
    global _COMMON
    if _COMMON is None:
        try:
            with open(COMMON_PATH, "r", encoding="utf-8") as f:
                _COMMON = set(f.read().strip())
        except OSError:
            _COMMON = set()
    return _COMMON


def readings(ch):
    hit = _READING_CACHE.get(ch)
    if hit is None:
        try:
            hit = set(pinyin(ch, style=Style.NORMAL, heteronym=True)[0])
        except Exception:
            hit = set()
        _READING_CACHE[ch] = hit
    return hit


def is_poly(ch):
    return ch in POLY_SET and ch not in POLY_STOP


def analyze(poem):
    """返回 {py_show, metas}：
    py_show 与 content 等长（0/1），metas 与 plain 逐字对应。
    """
    common = common_set()
    content = poem.get("content") or ""
    note_chars = set()
    for n in poem.get("notes") or []:
        for ch in re.findall(r"[\u4e00-\u9fa5]", n.get("w") or ""):
            note_chars.add(ch)
    key_lines = set(int(x) for x in (poem.get("key_lines") or []) if str(x).lstrip("-").isdigit())
    hard_lines = set(int(x) for x in (poem.get("hard_lines") or []) if str(x).lstrip("-").isdigit())

    # 同一首诗里同一个字出现不同读音（如“长”cháng / zhǎng），一定是多音字
    seen_py = {}
    for i, ch in enumerate(content):
        if "\u4e00" <= ch <= "\u9fa5" and i < len(poem.get("py_chars") or []):
            py = poem["py_chars"][i]
            if py:
                seen_py.setdefault(ch, set()).add(py)
    in_poem_poly = {ch for ch, s in seen_py.items() if len(s) > 1 and ch not in POLY_STOP}

    py_show = [0] * len(content)
    metas = []
    line = 0
    for i, ch in enumerate(content):
        if ch == "\n":
            line += 1
            continue
        if not ("\u4e00" <= ch <= "\u9fa5"):
            continue
        rare = ch not in common
        note = ch in note_chars
        in_key = line in key_lines
        in_hard = line in hard_lines
        key = in_key or note
        # 注音只给真正生僻、可能读不出来的字；普通多音字不再满屏注音
        hard = rare or in_hard
        err = rare or note
        weight = 1.0 + (1.0 if key else 0.0) + (1.0 if hard else 0.0) + (1.0 if err else 0.0)
        if rare:
            py_show[i] = 1
        metas.append({
            "ch": ch, "weight": weight, "key": key, "hard": hard, "error": err,
            "rare": rare, "poly": is_poly(ch) or ch in in_poem_poly, "line": line,
        })
    # 与 poem["plain"]（去掉换行但保留标点）逐位对齐：标点位置为 None
    plain_meta = []
    mi = 0
    for ch in content:
        if ch == "\n":
            continue
        if "\u4e00" <= ch <= "\u9fa5":
            plain_meta.append(metas[mi] if mi < len(metas) else None)
            mi += 1
        else:
            plain_meta.append(None)
    return {"py_show": py_show, "metas": metas, "plain_meta": plain_meta}


def summarize(metas, ok_flags, extra=0):
    """按权重统计得分与重点 / 难点 / 易错点分组。"""
    total_w = sum(m["weight"] for m in metas) or 1.0
    got_w = sum(m["weight"] for m, ok in zip(metas, ok_flags) if ok)
    if extra:
        # 多写 / 多读的字按每个 0.5 个基础权重扣分，避免越写越多反而满分
        got_w = max(0.0, got_w - 0.5 * extra)
    accuracy = got_w / total_w if total_w else 0.0
    groups = {}
    for key, label in GROUP_LABELS:
        rows = [(m, ok) for m, ok in zip(metas, ok_flags) if m[key]]
        total = len(rows)
        ok_n = sum(1 for _, ok in rows if ok)
        groups[label] = {
            "total": total, "ok": ok_n,
            "passed": round(ok_n / total, 4) if total else 1.0,
            "missed": [m["ch"] for m, ok in rows if not ok][:8],
        }
    return {
        "accuracy": accuracy,
        "weights": {"total": round(total_w, 2), "got": round(got_w, 2), "groups": groups},
    }