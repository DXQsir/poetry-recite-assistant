# -*- coding: utf-8 -*-
"""构建大规模诗库数据。

数据源：chinese-poetry 开源语料（唐诗三百首 / 千家诗 / 诗经 / 全唐诗 / 宋词 / 元曲）
        + 项目自带的 32 篇精讲篇目（scripts/seed_core.json）。

产出：
    data/poems.json     3200 篇
    data/authors.json   2400 位
    data/quotes.json    3000 条
    data/friends.json   1600 条动态
    data/validation.json 字段绑定校验报告

运行：.venv\\Scripts\\python.exe scripts\\build_corpus.py
"""
import json
import os
import random
import re
import sys

from opencc import OpenCC
from pypinyin import Style, pinyin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SCRIPTS = os.path.join(ROOT, "scripts")
CORPUS = os.path.join(os.environ.get("TEMP", ""), "cpcorpus", "x", "package", "chinese-poetry")

TARGET_POEMS = 3200
TARGET_AUTHORS = 2400
TARGET_QUOTES = 3000
TARGET_POSTS = 1600

CC = OpenCC("t2s")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def dump(path, obj, indent=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if indent:
            json.dump(obj, f, ensure_ascii=False, indent=indent)
        else:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def simp(text):
    return CC.convert(text or "").strip()


def is_cjk(ch):
    return "\u4e00" <= ch <= "\u9fa5"


# ---------------------------------------------------------------- 注音
def build_py(content, overrides=None):
    """逐字注音，返回与 content 等长的列表；非汉字为 None。"""
    res = pinyin(content, style=Style.TONE, heteronym=False)
    if len(res) != len(content):
        res = [[p[0]] if p else [c] for c in content for p in [pinyin(c, style=Style.TONE)[0] or [c]]]
    out = []
    for ch, item in zip(content, res):
        if not is_cjk(ch):
            out.append(None)
            continue
        val = item[0] if item else ""
        if overrides and ch in overrides:
            val = overrides[ch]
        out.append(val or None)
    return out


# ---------------------------------------------------------------- 情绪/体裁
EMOTION_RULES = [
    ("思乡", ["故乡", "乡关", "归家", "客舍", "旅", "乡书", "家书", "望月", "羁", "天涯", "故园"]),
    ("送别", ["送", "别", "赠", "饯", "折柳", "离亭", "长亭", "南浦", "留别"]),
    ("边塞", ["塞", "关山", "戍", "胡", "羌笛", "大漠", "沙场", "烽", "铁衣", "楼兰", "阴山"]),
    ("爱国", ["中原", "神州", "报国", "山河", "社稷", "王师", "恢复", "胡尘", "靖康"]),
    ("田园", ["田家", "农", "桑", "锄", "篱", "村", "耕", "稻", "麦", "牧童"]),
    ("山水", ["山", "江", "湖", "水", "峰", "泉", "溪", "云", "涧", "瀑"]),
    ("爱情", ["相思", "红颜", "佳人", "妾", "君", "罗裳", "同心", "嫁", "闺"]),
    ("友情", ["故人", "知交", "friend", "同游", "携手", "寄友"]),
    ("怀古", ["古", "昔", "当年", "遗", "故国", "兴亡", "六朝", "宫殿", "荒台"]),
    ("咏物", ["咏", "梅", "竹", "菊", "松", "柳", "蝉", "雪", "荷", "海棠"]),
    ("励志", ["志", "功名", "少年", "奋斗", "万里", "丈夫", "青云", "长风"]),
    ("闲适", ["闲", "静", "幽", "独坐", "烹茶", "琴", "棋", "书", "枕"]),
    ("愁怨", ["愁", "恨", "怨", "泪", "断肠", "憔悴", "寂寥", "凄凉"]),
    ("亲情", ["儿", "母", "父", "兄弟", "姊妹", "稚子", "家"]),
    ("悼亡", ["悼", "亡", "哭", "挽", "墓", "遗容"]),
]


def guess_emotion(title, content):
    blob = title + content
    best, best_score = "咏怀", 0
    for name, kws in EMOTION_RULES:
        score = sum(blob.count(k) for k in kws)
        if score > best_score:
            best, best_score = name, score
    return best


# ---------------------------------------------------------------- 语料读取
def load_tang300():
    d = load(os.path.join(CORPUS, "mengxue", "tangshisanbaishou.json"))
    out = []
    for group in d["content"]:
        genre = group.get("type", "")
        for item in group["content"]:
            for flat in flatten(item):
                out.append({
                    "title": simp(flat["title"]),
                    "author": simp(item.get("author") or "佚名"),
                    "dynasty": "唐",
                    "paragraphs": [simp(p) for p in flat["paragraphs"]],
                    "genre": "词" if "詞" in genre or "词" in genre else "诗",
                    "source": "唐诗三百首",
                })
    return out


def flatten(item):
    """把「其一/其二」这类嵌套段落摊平成多首。"""
    paras = item.get("paragraphs") or []
    if paras and isinstance(paras[0], dict):
        out = []
        for sub in paras:
            out.append({"title": "%s·%s" % (item.get("chapter") or item.get("title") or "",
                                            sub.get("subchapter") or ""),
                        "paragraphs": sub.get("paragraphs") or []})
        return out
    return [{"title": item.get("chapter") or item.get("title") or "", "paragraphs": paras}]


def load_qianjiashi():
    d = load(os.path.join(CORPUS, "mengxue", "qianjiashi.json"))
    out = []
    for group in d["content"]:
        genre = group.get("type", "")
        for item in group["content"]:
            author = simp(item.get("author") or "")
            dynasty = ""
            m = re.match(r"^[（(]([^）)]+)[）)]\s*(.+)$", author)
            if m:
                dynasty, author = m.group(1), m.group(2)
            if not author:
                author = "佚名"
            for flat in flatten(item):
                out.append({
                    "title": simp(flat["title"]),
                    "author": author,
                    "dynasty": "宋" if "宋" in dynasty else ("唐" if "唐" in dynasty else dynasty),
                    "paragraphs": [simp(p) for p in flat["paragraphs"]],
                    "genre": "词" if "詞" in genre or "词" in genre else "诗",
                    "source": "千家诗",
                })
    return out


def load_shijing():
    d = load(os.path.join(CORPUS, "shijing", "shijing.json"))
    out = []
    for item in d:
        out.append({
            "title": simp(item["title"]),
            "author": "佚名",
            "dynasty": "先秦",
            "paragraphs": [simp(p) for p in item["content"]],
            "genre": "诗",
            "source": "诗经",
        })
    return out


def load_tangshi(files):
    out = []
    for name in files:
        path = os.path.join(CORPUS, "json", name)
        if not os.path.exists(path):
            continue
        for item in load(path):
            out.append({
                "title": simp(item.get("title") or ""),
                "author": simp(item.get("author") or "佚名"),
                "dynasty": "唐",
                "paragraphs": [simp(p) for p in item.get("paragraphs") or []],
                "genre": "诗",
                "source": "全唐诗",
            })
    return out


def load_ci(files):
    out = []
    for name in files:
        path = os.path.join(CORPUS, "ci", name)
        if not os.path.exists(path):
            continue
        for item in load(path):
            out.append({
                "title": simp(item.get("rhythmic") or ""),
                "author": simp(item.get("author") or "佚名"),
                "dynasty": "宋",
                "paragraphs": [simp(p) for p in item.get("paragraphs") or []],
                "genre": "词",
                "source": "宋词",
            })
    return out


def load_yuanqu():
    d = load(os.path.join(CORPUS, "yuanqu", "yuanqu.json"))
    out = []
    for item in d:
        out.append({
            "title": simp(item.get("title") or ""),
            "author": simp(item.get("author") or "佚名"),
            "dynasty": "元",
            "paragraphs": [simp(p) for p in item.get("paragraphs") or []],
            "genre": "曲",
            "source": "元曲",
        })
    return out


# ---------------------------------------------------------------- 组装
def normalize_title(t):
    t = re.sub(r"\s+", "·", t.strip())
    t = re.sub(r"[·]{2,}", "·", t)
    return t.strip("·")


def to_poem(raw, pid, stage, famous=False):
    paras = [p.strip() for p in raw["paragraphs"] if p and p.strip()]
    content = "\n".join(paras)
    plain = "".join(paras)
    plain = re.sub(r"\s+", "", plain)
    lines = [{"text": p, "trans": ""} for p in paras]
    return {
        "id": pid,
        "title": raw["title"],
        "author": raw["author"],
        "dynasty": raw["dynasty"] or "其他",
        "stage": stage,
        "genre": raw.get("genre") or "诗",
        "emotion": guess_emotion(raw["title"], plain),
        "tags": [raw.get("source", "拓展")],
        "source": raw.get("source", "拓展"),
        "famous": famous,
        "content": content,
        "plain": plain,
        "lines": lines,
        "translation": "",
        "notes": [],
        "key_lines": [],
        "hard_lines": [],
        "background": "",
        "analysis": "",
        "summary": "",
        "py_chars": build_py(content),
    }


def pick_extended():
    """按 名篇集合 → 短篇全唐诗 → 宋词 → 元曲 的顺序取篇目。"""
    seen = set()
    picked = []

    def add(batch, limit, maxlen, stage="拓展", minlen=10, max_title=24):
        added = 0
        for raw in batch:
            if added >= limit or len(picked) >= TARGET_POEMS:
                break
            raw["title"] = normalize_title(raw["title"])
            if not raw["title"] or len(raw["title"]) > max_title:
                continue
            if not raw["paragraphs"]:
                continue
            plain = "".join(raw["paragraphs"])
            n = len(CJK.findall(plain))
            if n < minlen or n > maxlen:
                continue
            key = (raw["title"], raw["author"])
            if key in seen:
                continue
            seen.add(key)
            picked.append(raw)
            added += 1

    add(load_tang300(), 400, 160, minlen=8)
    add(load_qianjiashi(), 300, 160, minlen=8)
    add(load_shijing(), 320, 120, minlen=20)
    add(load_ci(["ci.song.0.json", "ci.song.1000.json"]), 600, 72, minlen=20, max_title=12)
    add(load_yuanqu(), 300, 72, minlen=15, max_title=14)
    add(load_tangshi(["poet.tang.0.json", "poet.tang.1000.json", "poet.tang.2000.json",
                      "poet.tang.3000.json", "poet.tang.4000.json", "poet.tang.5000.json",
                      "poet.tang.10000.json", "poet.tang.20000.json"]),
        TARGET_POEMS, 64, minlen=12)
    return picked


AUTHOR_DESC_LIMIT = 150


def build_authors(core_authors, poems):
    tang = {simp(a["name"]): simp(a.get("desc") or "") for a in load(os.path.join(CORPUS, "json", "authors.tang.json"))}
    song = {simp(a["name"]): simp(a.get("desc") or "") for a in load(os.path.join(CORPUS, "json", "authors.song.json"))}

    works = {}
    for p in poems:
        works.setdefault(p["author"], []).append(p)

    out = {}
    # 1) 精讲篇目的作者保留人工小传
    for name, a in core_authors.items():
        out[name] = {
            "name": name,
            "dynasty": a.get("dynasty", ""),
            "style": a.get("style", ""),
            "bio": a.get("bio", ""),
            "works": len(works.get(name, [])),
            "sample": [p["title"] for p in works.get(name, [])[:6]],
        }

    # 2) 诗库中出现的作者优先
    order = sorted(works.keys(), key=lambda n: (-len(works[n]), n))
    for name in order:
        if name in out:
            continue
        dynasty = works[name][0]["dynasty"]
        desc = song.get(name) or tang.get(name) or ""
        bio = clean_desc(desc)
        out[name] = {
            "name": name,
            "dynasty": dynasty,
            "style": "",
            "bio": bio,
            "works": len(works[name]),
            "sample": [p["title"] for p in works[name][:6]],
        }

    # 3) 补充历史作者，凑到目标规模
    for pool, dynasty in ((tang, "唐"), (song, "宋")):
        for name, desc in pool.items():
            if len(out) >= TARGET_AUTHORS:
                break
            if name in out:
                continue
            out[name] = {
                "name": name,
                "dynasty": dynasty,
                "style": "",
                "bio": clean_desc(desc),
                "works": 0,
                "sample": [],
            }

    for name, a in out.items():
        if not a["style"] and a["dynasty"]:
            a["style"] = f"{a['dynasty']}代诗人" if a["works"] else f"{a['dynasty']}代文人"
    return out


def clean_desc(desc):
    desc = re.sub(r"\s+", "", desc or "")
    desc = re.sub(r"（[^）]*）|\([^)]*\)", "", desc)
    parts, total = [], 0
    for seg in desc.split("。"):
        if not seg:
            continue
        if total + len(seg) > 108:
            break
        parts.append(seg + "。")
        total += len(seg) + 1
    return "".join(parts) or desc[:100]


def split_lines(plain):
    parts = [s for s in re.split(r"[。！？；]", plain) if len(CJK.findall(s)) >= 5]
    if not parts:
        parts = [plain] if plain else []
    return parts


def build_quotes(core_quotes, poems, limit):
    out = []
    by_title = {}
    for p in poems:
        by_title.setdefault(p["title"], p)

    for q in core_quotes:
        p = by_title.get(re.sub(r"[《》]", "", q["author"] and "" or "")) if False else None
        item = {"q": q["q"], "author": q["author"], "cat": q.get("cat", ""), "poem_id": 0, "title": ""}
        for cand in poems:
            if item["q"].replace("，", "") in cand["plain"]:
                item["poem_id"] = cand["id"]
                item["title"] = cand["title"]
                break
        out.append(item)

    rnd = random.Random(20261215)
    famous = [p for p in poems if p.get("famous")]
    canon = [p for p in poems if not p.get("famous") and p.get("source") in ("唐诗三百首", "千家诗", "诗经")]
    rest = [p for p in poems if not p.get("famous") and p.get("source") not in ("唐诗三百首", "千家诗", "诗经")]
    for group in (famous, canon, rest):
        rnd.shuffle(group)
    for p in famous + canon + rest:
        if len(out) >= limit:
            break
        cands = [s for s in split_lines(p["plain"]) if 7 <= len(s) <= 30]
        if not cands:
            continue
        line = max(cands, key=len)
        out.append({"q": line, "author": p["author"], "cat": p["emotion"], "poem_id": p["id"], "title": p["title"]})
    return out[:limit]


MODERN_NICKS = [
    "晚风", "青灯", "砚池", "半山听雨", "小满", "林间有鹿", "竹外一枝", "秋水", "云在青天",
    "书页响", "南山客", "月照松间", "荼蘼", "鹿鸣", "旧书摊", "一杯清茶", "江上舟", "归鸟",
    "石阶苔", "小窗明", "故纸堆", "杏花村", "雨打芭蕉", "不系舟", "看山", "拾光", "听雪",
    "溪云", "风过竹", "慢慢", "白露", "三更有梦", "薄暮", "槐序", "梅子黄时", "苔花",
    "清欢", "第七页", "山月", "长夏", "客舟听雨", "野渡", "一蓑烟雨", "南风知我意",
]

POET_NAMES = ["李白", "杜甫", "王维", "苏轼", "辛弃疾", "李清照", "白居易", "孟浩然", "陶渊明", "陆游",
              "柳永", "欧阳修", "王安石", "李商隐", "杜牧", "刘禹锡", "范仲淹", "晏几道", "温庭筠", "元好问"]

FEELINGS = [
    "忽然懂了小时候背它时没读懂的那层意思", "心里那点烦躁一下就散了", "读出声来，比默看更动人",
    "小时候只觉得顺口，现在才知道重", "这句放在今天也一点不过时", "短短几个字，全是画面",
    "背到这里总想停一下", "像是替我把话说了", "读着读着就想起家里的院子", "这一句有光",
    "越读越觉得安静", "古人的心事和我们也差不多", "抄在本子上，字都写得慢了些",
    "晚上读它最有感觉", "这一句终于背顺了", "合上书还留在脑子里",
]

NOTES = [
    "背到第三遍才顺下来，明天再默写一遍。", "今天只背了前半段，明天接着来。", "错在两个字，抄了三遍。",
    "用挖空练了一遍，比整篇默写有效。", "录了音听回放，发现自己断句不对。", "早起背书记得最牢。",
    "把它抄在便签上贴桌边了。", "通勤路上默背了一遍，居然全对。", "这次语音背诵只错了一个同音字。",
    "朗读三遍，再合上书，效率高很多。",
]

REPLY_TEMPLATES = [
    "同感，尤其是「{q}」这一句。", "这句我也抄过，握手。", "我昨天刚背完这首，还是你读得细。",
    "被你说得想再读一遍了。", "这一句我总背错中间两个字。", "古人写景，其实都在写心情。",
    "打卡第 {n} 天，一起坚持。", "你这句点评比注解好看。", "已收藏，晚上回去背。",
    "这首我更喜欢后一句。", "读到这里的时候我也停了一下。", "同背一首，进度比你慢两拍。",
]

ASKS = [
    "到底该怎么断句？", "这里的“{w}”是什么意思？", "为什么说它写的是{cat}？", "有没有更顺的背法？",
    "前后两句是什么关系？", "这一句的翻译我一直拿不准。",
]


def build_posts(poems, quotes, limit):
    rnd = random.Random(7788)
    posts = []
    for i in range(limit):
        p = poems[rnd.randrange(len(poems))]
        q = rnd.choice(quotes) if rnd.random() < 0.35 else None
        line = q["q"] if q else (split_lines(p["plain"]) or [p["plain"]])[0]
        kind = rnd.choices(["excerpt", "checkin", "question", "thought", "feihua"], [34, 28, 14, 16, 8])[0]
        poet = rnd.random() < 0.18
        author = rnd.choice(POET_NAMES) if poet else rnd.choice(MODERN_NICKS) + (str(rnd.randint(1, 99)) if rnd.random() < 0.45 else "")
        if kind == "checkin":
            text = f"今天背《{p['title']}》，{rnd.choice([85, 88, 90, 92, 95, 97, 100])} 分。{rnd.choice(NOTES)}"
        elif kind == "question":
            text = f"《{p['title']}》里「{line}」这句，{rnd.choice(ASKS).format(w=line[:1], cat=p['emotion'])}"
        elif kind == "thought":
            text = f"{line}——{p['author']}。{rnd.choice(FEELINGS)}。"
        elif kind == "feihua":
            text = f"飞花令「{line[rnd.randrange(len(line))] if line else '月'}」：{line}"
        else:
            text = f"又读到「{line}」，{rnd.choice(FEELINGS)}。"

        replies = []
        for _ in range(rnd.choices([0, 1, 2, 3], [35, 35, 20, 10])[0]):
            replies.append({
                "who": rnd.choice(MODERN_NICKS) if rnd.random() < 0.8 else rnd.choice(POET_NAMES),
                "text": rnd.choice(REPLY_TEMPLATES).format(q=line, n=rnd.randint(3, 300)),
            })
        posts.append({
            "id": i + 1,
            "author": author,
            "dynasty": "唐" if poet else "当代",
            "era": "诗友圈",
            "poem_id": p["id"],
            "poem_title": p["title"],
            "quote": line,
            "likes": rnd.choice([0, 3, 8, 15, 26, 48, 76, 120, 233, 512, 900, 1680, 2600]),
            "kind": kind,
            "days_ago": rnd.randrange(0, 400),
            "self": False,
            "replies": replies,
        })
    posts.sort(key=lambda x: (-x["id"]))
    return {"meta": {"count": len(posts), "updated": "2026-12-15", "mock": True}, "posts": posts}


def main():
    core = load(os.path.join(SCRIPTS, "seed_core.json"))
    core_quotes = load(os.path.join(SCRIPTS, "seed_quotes.json"))
    core_authors = load(os.path.join(SCRIPTS, "seed_authors.json"))

    poems = []
    for p in core:
        p["famous"] = True
        p["source"] = "教材精讲"
        p["tags"] = p.get("tags") or ["精选"]
        # 旧的 py_chars 不含换行位，这里补齐，保证与 content 逐字对齐
        old = p.get("py_chars") or []
        new, k = [], 0
        for ch in p["content"]:
            if ch == "\n":
                new.append(None)
            elif k < len(old):
                new.append(old[k])
                k += 1
            else:
                new.append(None)
        if len(new) != len(p["content"]) or any(
                is_cjk(ch) and not new[i] for i, ch in enumerate(p["content"])):
            new = build_py(p["content"])
        p["py_chars"] = new
        poems.append(p)

    extended = pick_extended()
    pid = len(poems) + 1
    for raw in extended[: TARGET_POEMS - len(poems)]:
        poems.append(to_poem(raw, pid, "拓展"))
        pid += 1

    # 作者兜底：诗里出现但作者表没有的
    for p in poems:
        p["author"] = p["author"] or "佚名"
        if p["author"] in ("不详", "无名氏", "無名氏", "佚名"):
            p["author"] = "佚名"
    authors = build_authors(core_authors, poems)
    for p in poems:
        if p["author"] not in authors:
            authors[p["author"]] = {"name": p["author"], "dynasty": p["dynasty"], "style": "",
                                    "bio": "", "works": 1, "sample": [p["title"]]}

    quotes = build_quotes(core_quotes, poems, TARGET_QUOTES)
    posts = build_posts(poems, quotes, TARGET_POSTS)

    dump(os.path.join(DATA, "poems.json"), poems)
    dump(os.path.join(DATA, "authors.json"), authors, indent=0)
    dump(os.path.join(DATA, "quotes.json"), quotes)
    dump(os.path.join(DATA, "friends.json"), posts)

    report = validate(poems, authors, quotes, posts)
    dump(os.path.join(DATA, "validation.json"), report, indent=2)

    print("=" * 52)
    print("诗文 %d 篇（精讲 %d）" % (len(poems), len(core)))
    print("作者 %d 位 / 名句 %d 条 / 动态 %d 条" % (len(authors), len(quotes), len(posts["posts"])))
    print("校验：", "通过" if report["ok"] else "存在问题", report["summary"])
    print("字号分布：", report["stage"], report["genre"])
    print("=" * 52)


def validate(poems, authors, quotes, posts):
    errors = []
    stage, genre, dyn = {}, {}, {}
    for p in poems:
        stage[p["stage"]] = stage.get(p["stage"], 0) + 1
        genre[p["genre"]] = genre.get(p["genre"], 0) + 1
        dyn[p["dynasty"]] = dyn.get(p["dynasty"], 0) + 1
        py = p.get("py_chars") or []
        if len(py) != len(p["content"]):
            errors.append({"id": p["id"], "title": p["title"], "type": "py_len",
                           "detail": "%d vs %d" % (len(py), len(p["content"]))})
            continue
        for i, ch in enumerate(p["content"]):
            if is_cjk(ch) and not py[i]:
                errors.append({"id": p["id"], "title": p["title"], "type": "py_missing", "detail": "%d:%s" % (i, ch)})
            elif not is_cjk(ch) and py[i]:
                errors.append({"id": p["id"], "title": p["title"], "type": "py_extra", "detail": "%d:%s" % (i, ch)})
        normalized_content = "\n".join(x for x in p["content"].split("\n") if x.strip())
        if "\n".join(line["text"] for line in p["lines"]) != normalized_content:
            errors.append({"id": p["id"], "title": p["title"], "type": "lines", "detail": "分行与正文不一致"})
        if p["plain"].replace(" ", "") != p["content"].replace("\n", "").replace(" ", ""):
            errors.append({"id": p["id"], "title": p["title"], "type": "plain", "detail": "plain 与 content 不一致"})
        plain_norm = "".join(ch for ch in p.get("plain", "") if ch.isalnum())
        for n in p.get("notes") or []:
            if n["w"] not in p["content"] and n["w"] not in plain_norm and n["w"] not in p["title"]:
                errors.append({"id": p["id"], "title": p["title"], "type": "note", "detail": n["w"]})
        for i in p.get("key_lines") or []:
            if i >= len(p["lines"]):
                errors.append({"id": p["id"], "title": p["title"], "type": "key_line", "detail": str(i)})
        if p["author"] not in authors:
            errors.append({"id": p["id"], "title": p["title"], "type": "author", "detail": p["author"]})
    ids = {p["id"] for p in poems}
    for q in quotes:
        if q.get("poem_id") and q["poem_id"] not in ids:
            errors.append({"id": q["poem_id"], "title": q.get("title"), "type": "quote_ref", "detail": q["q"][:12]})
    for post in posts["posts"]:
        if post.get("poem_id") and post["poem_id"] not in ids:
            errors.append({"id": post["poem_id"], "title": post.get("poem_title"), "type": "post_ref", "detail": ""})
    return {
        "ok": len(errors) == 0,
        "summary": {"poems": len(poems), "authors": len(authors), "quotes": len(quotes),
                    "posts": len(posts["posts"]), "errors": len(errors),
                    "py_chars": sum(len(p.get("py_chars") or []) for p in poems)},
        "stage": stage, "genre": genre, "dynasty": dict(sorted(dyn.items(), key=lambda x: -x[1])[:10]),
        "errors": errors[:200],
    }


if __name__ == "__main__":
    sys.exit(main())