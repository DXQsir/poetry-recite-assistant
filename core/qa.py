# -*- coding: utf-8 -*-
"""轻量问答：围绕诗库做意图识别与检索，不依赖外部模型。

返回结构里的 confidence 用来决定是否需要交给 ERNIE 兜底：
    high —— 精讲篇目，字段完整，直接回答
    low  —— 拓展篇目缺少译注，或只是模糊检索，建议由大模型补充
"""
import random
import re

STOP = set("的了是在有和与及或就都也很还又而及其之乎者也吗呢吧啊呀什么怎么如何哪谁")

# 问答页推荐问句池：数量多、覆盖情感 / 翻译 / 背景 / 赏析 / 作者 / 推荐 / 背诵方法
SUGGESTIONS = [
    "《静夜思》表达了什么情感",
    "《静夜思》的作者是谁",
    "《静夜思》的赏析",
    "《春望》的翻译",
    "《春望》表达了什么情感",
    "《春望》的创作背景",
    "《静女》的翻译",
    "《陋室铭》怎么背",
    "《枫桥夜泊》表达了什么情感",
    "《枫桥夜泊》的创作背景",
    "《登鹳雀楼》怎么背",
    "《江雪》的翻译",
    "《游子吟》表达了什么情感",
    "《使至塞上》的赏析",
    "《望庐山瀑布》的作者是谁",
    "《天净沙·秋思》表达了什么情感",
    "《水调歌头》的创作背景",
    "《春晓》的翻译",
    "《咏鹅》的作者是谁",
    "《赋得古原草送别》表达了什么情感",
    "推荐几首写送别的诗",
    "推荐几首写思乡的诗",
    "推荐几首写春天的诗",
    "推荐几首写月亮的诗",
    "推荐几首写边塞的诗",
    "推荐几首爱国主题的诗",
    "推荐几首小学适合背的诗",
    "推荐几首宋词",
    "推荐几首描写田园的诗",
    "李白是哪个朝代的",
    "杜甫的代表作",
    "苏轼是哪个朝代的",
    "王维的代表作",
    "怎么背长诗",
]


def pick_suggestions(exclude=None, count=8):
    """从问句池随机取若干条，避开已问过 / 已展示过的问句。"""
    seen = set((x or "").strip() for x in (exclude or []) if (x or "").strip())
    pool = [q for q in SUGGESTIONS if q not in seen]
    if len(pool) < count:
        pool = list(SUGGESTIONS)
    count = max(1, min(int(count or 8), len(pool)))
    return random.sample(pool, count)


def clean_title(t):
    return re.sub(r"[《》〈〉\s]", "", t or "")


def has(q, *words):
    return any(w in q for w in words)


class QA:
    def __init__(self, dataset):
        self.ds = dataset
        self.titles = sorted(dataset.poems, key=lambda p: len(clean_title(p["title"])), reverse=True)
        self.author_names = sorted(dataset.authors.keys(), key=len, reverse=True)
        self.blobs = {}
        for p in dataset.poems:
            self.blobs[p["id"]] = (p["title"] + p["author"] + p["plain"] + p["emotion"]
                                   + " ".join(p.get("tags") or [])).lower()

    # ------------------------------------------------------------ 定位
    def find_poem(self, q):
        qt = clean_title(q)
        hits = []
        for p in self.titles:
            t = clean_title(p["title"])
            if len(t) >= 2 and t in qt:
                hits.append((len(t), 0 if p.get("famous") else 1, p))
                continue
            if "·" in t:
                head = t.split("·", 1)[0]
                if len(head) >= 3 and head in qt:
                    hits.append((len(head), 0 if p.get("famous") else 1, p))
        if hits:
            # 取匹配到的最长篇名，同长时精讲优先
            hits.sort(key=lambda x: (-x[0], x[1], len(x[2]["plain"])))
            return hits[0][2]
        for p in self.ds.poems:
            first = re.split(r"[，。！？；]", p["plain"])[0]
            if len(first) >= 5 and first in q:
                return p
        return None

    def find_author(self, q):
        for name in self.author_names:
            n = clean_title(name)
            if len(n) >= 2 and n in q:
                return name
        return None

    # ------------------------------------------------------------ 各类回答
    def _author_reply(self, name):
        a = self.ds.author(name)
        if not a:
            return None
        works = [p for p in self.ds.poems if p["author"] == name]
        head = f"{name}，{a.get('dynasty') or '古代'}诗人" if a.get("dynasty") else f"{name}"
        lines = [head + ("，" + a["style"] if a.get("style") else "") + "。"]
        if a.get("bio"):
            lines.append(a["bio"])
        if works:
            lines.append("诗库收录 %d 篇：" % len(works) + "、".join(f"《{p['title']}》" for p in works[:6])
                         + ("等。" if len(works) > 6 else "。"))
        return {
            "answer": "\n".join(lines), "kind": "author", "source": "诗库",
            "confidence": "high" if a.get("bio") else "low",
            "ref": {"author": name, "title": "", "poem_id": 0, "text": a.get("bio", "")},
            "chips": [f"{name}的代表作", f"{name}是哪个朝代的"],
        }

    def _tips(self, p):
        key = "、".join(f"第{i + 1}句" for i in (p.get("key_lines") or [])[:3]) or "开头两句"
        hard = "、".join(f"第{i + 1}句" for i in (p.get("hard_lines") or [])[:3]) or "中间写景的几句"
        notes = "、".join(n["w"] for n in (p.get("notes") or [])[:5])
        lines = [f"《{p['title']}》共 {len(p['lines'])} 句，可以这样背："]
        if notes:
            lines.append("1. 先把难字读准：" + notes + "。")
        else:
            lines.append("1. 先出声读两遍，把字音读顺。")
        lines += [
            "2. 按句拆开，先背第一句，背熟后再接下一句。",
            f"3. 抓住脉络：重点看{key}，难点在{hard}。",
            "4. 合上书默写一遍，错的地方单独抄三遍，再全文连背。",
            "5. 用语音背诵过一遍，听自己哪里卡住。",
        ]
        return {
            "answer": "\n".join(lines), "kind": "tips", "source": "背诵建议", "confidence": "high",
            "ref": {"poem_id": p["id"], "title": p["title"], "author": p["author"], "text": p["content"]},
            "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》的翻译"],
        }

    def _poem_reply(self, p, q):
        ref = {"poem_id": p["id"], "title": p["title"], "author": p["author"], "text": p["content"]}
        full = bool(p.get("translation") and p.get("analysis"))
        conf = "high" if full else "low"
        head = f"《{p['title']}》· {p['author']}（{p['dynasty']}）"

        if has(q, "作者", "谁写", "谁作"):
            a = self.ds.author(p["author"]) or {}
            text = f"《{p['title']}》的作者是{p['author']}，{p['dynasty']}代。"
            if a.get("bio"):
                text += "\n" + a["bio"]
            return {"answer": text, "kind": "poem", "source": "诗库", "confidence": "high" if a.get("bio") else "low",
                    "ref": ref, "chips": [f"{p['author']}是哪个朝代的", f"《{p['title']}》表达了什么情感"]}
        if has(q, "朝代", "哪个朝"):
            return {"answer": f"《{p['title']}》是{p['dynasty']}代{p['author']}的作品。", "kind": "poem",
                    "source": "诗库", "confidence": "high", "ref": ref,
                    "chips": [f"《{p['title']}》的翻译", f"《{p['title']}》怎么背"]}
        if has(q, "背景", "创作", "写于", "故事"):
            if p.get("background"):
                text = f"《{p['title']}》的创作背景：\n{p['background']}"
                if p.get("analysis") and has(q, "赏析", "分析", "情感", "思想"):
                    text += f"\n\n赏析：\n{p['analysis']}"
                return {"answer": text, "kind": "poem",
                        "source": "诗库", "confidence": "high", "ref": ref,
                        "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》的赏析"]}
            return {"answer": f"{head}\n这是拓展篇目，暂时没有收录创作背景。原文是：\n{p['content']}",
                    "kind": "poem", "source": "诗库", "confidence": "low", "ref": ref,
                    "chips": [f"《{p['title']}》的翻译", "推荐几首写思乡的诗"]}
        if has(q, "中心句", "名句", "主旨句", "哪一句"):
            rows = [p["lines"][i]["text"] for i in (p.get("key_lines") or []) if i < len(p["lines"])]
            if rows:
                return {"answer": f"《{p['title']}》的重点句：\n" + "\n".join("· " + x for x in rows),
                        "kind": "poem", "source": "诗库", "confidence": "high", "ref": ref,
                        "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》的翻译"]}
            return {"answer": f"{head}\n{p['content']}", "kind": "poem", "source": "诗库",
                    "confidence": "low", "ref": ref, "chips": [f"《{p['title']}》的翻译", f"《{p['title']}》怎么背"]}
        if has(q, "情感", "表达", "思想", "主旨", "中心", "赏析", "手法", "好在", "妙处"):
            if p.get("analysis"):
                text = f"《{p['title']}》的情感关键词是“{p['emotion']}”。\n{p['analysis']}"
                if p.get("key_lines"):
                    text += "\n重点句：" + " ".join(p["lines"][i]["text"] for i in p["key_lines"][:2] if i < len(p["lines"]))
                return {"answer": text, "kind": "poem", "source": "诗库", "confidence": "high", "ref": ref,
                        "chips": [f"《{p['title']}》的翻译", f"《{p['title']}》怎么背"]}
            return {"answer": f"{head}，情绪上偏向“{p['emotion']}”。\n{p['content']}\n\n"
                              "这篇是拓展篇目，暂无人工赏析，我可以按原文给你讲讲大意。",
                    "kind": "poem", "source": "诗库", "confidence": "low", "ref": ref,
                    "chips": [f"《{p['title']}》的翻译", "推荐几首写思乡的诗"]}
        if has(q, "翻译", "意思", "讲了什么", "写的什么", "全文"):
            if p.get("translation"):
                return {"answer": f"《{p['title']}》的翻译：\n{p['translation']}", "kind": "poem",
                        "source": "诗库", "confidence": "high", "ref": ref,
                        "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》怎么背"]}
            return {"answer": f"{head}\n原文：\n{p['content']}\n\n这是拓展篇目，暂无人工翻译，"
                              "可以让我（ERNIE）帮你译成白话。",
                    "kind": "poem", "source": "诗库", "confidence": "low", "ref": ref,
                    "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》怎么背"]}
        if has(q, "注音", "读音", "怎么读", "字词", "注释"):
            rows = [f"{n['w']}（{n['py']}）：{n['g']}" for n in (p.get("notes") or [])]
            if rows:
                return {"answer": f"《{p['title']}》的重难点字词：\n" + "\n".join(rows), "kind": "poem",
                        "source": "诗库", "confidence": "high", "ref": ref,
                        "chips": [f"《{p['title']}》的翻译", f"《{p['title']}》表达了什么情感"]}
            return {"answer": f"《{p['title']}》没有单独的字词注释，点开详情可以看逐字注音。", "kind": "poem",
                    "source": "诗库", "confidence": "high", "ref": ref,
                    "chips": [f"《{p['title']}》的翻译", "推荐几首写送别的诗"]}
        if has(q, "怎么背", "如何背", "技巧", "方法", "难背"):
            return self._tips(p)
        text = f"{head}\n{p['content']}"
        if p.get("translation"):
            text += "\n\n翻译：" + p["translation"]
        if p.get("summary"):
            text += "\n\n梗概：" + p["summary"]
        return {"answer": text, "kind": "poem", "source": "诗库", "confidence": "high" if full else "low",
                "ref": ref, "chips": [f"《{p['title']}》表达了什么情感", f"《{p['title']}》怎么背"]}

    def _recommend(self, q):
        theme_aliases = {
            "送别": ("送别", "离别", "离愁", "别离", "折柳", "渭城", "阳关"),
            "思乡": ("思乡", "乡愁", "思归", "故乡", "思念家乡"),
            "春天": ("春天", "春日", "春景", "春"),
            "夏天": ("夏天", "夏日", "夏"),
            "秋天": ("秋天", "秋日", "秋风", "秋"),
            "冬天": ("冬天", "冬日", "冬"),
            "月亮": ("月亮", "明月", "月夜", "月"),
            "边塞": ("边塞", "塞外", "征战"),
            "爱国": ("爱国", "忧国", "报国"),
            "爱情": ("爱情", "爱恋", "恋爱", "相思", "闺怨", "恋人"),
            "田园": ("田园", "农家", "乡村"),
            "高洁": ("高洁", "咏物", "梅花", "石灰", "竹"),
            "壮志": ("壮志", "豪情", "抱负"),
            "友情": ("友情", "朋友", "赠友", "友谊"),
            "山水": ("山水", "写景"),
        }
        q_themes = [t for t, aliases in theme_aliases.items() if any(a in q for a in aliases)]
        pool = []
        for p in self.ds.poems:
            blob = self.blobs[p["id"]]
            score = 0
            for theme in q_themes:
                if any(a in blob for a in theme_aliases[theme]):
                    score += 3
            for kw in ["孤", "愁"]:
                if kw in q and kw in blob:
                    score += 2
            if "唐诗" in q and "唐" == p["dynasty"]:
                score += 3
            if "宋词" in q and p["genre"] == "词":
                score += 4
            if "小学" in q and p["stage"] == "小学":
                score += 4
            if "初中" in q and p["stage"] == "初中":
                score += 4
            if "高中" in q and p["stage"] == "高中":
                score += 4
            if score and p.get("famous"):
                score += 4
            if score:
                pool.append((score, p))
        pool.sort(key=lambda x: (-x[0], x[1]["id"]))
        if not pool:
            return None
        # 同一作者最多取一首，保证推荐面更广
        picked, seen_authors = [], set()
        for _, p in pool:
            if p["author"] in seen_authors:
                continue
            seen_authors.add(p["author"])
            picked.append(p)
            if len(picked) >= 4:
                break
        lines = ["可以读读这几首："] + [f"·《{p['title']}》{p['author']}（{p['dynasty']}）——{p['emotion']}" for p in picked]
        return {
            "answer": "\n".join(lines), "kind": "recommend", "source": "诗库", "confidence": "high",
            "ref": {"poem_id": picked[0]["id"], "title": picked[0]["title"], "author": picked[0]["author"],
                    "text": picked[0]["content"]},
            "items": [{"id": p["id"], "title": p["title"], "author": p["author"], "dynasty": p["dynasty"]} for p in picked],
            "chips": [f"《{picked[0]['title']}》的翻译", f"《{picked[0]['title']}》表达了什么情感"],
        }

    def _search(self, q):
        kws = [c for c in re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", q) if c not in STOP]
        if not kws:
            return None
        scored = []
        for p in self.ds.poems:
            blob = self.blobs[p["id"]]
            n = sum(1 for k in set(kws) if k in blob)
            if n >= 2:
                scored.append((n + (1 if p.get("famous") else 0), p))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            return None
        picked = [p for _, p in scored[:3]]
        lines = ["诗库里和这个问题最接近的是："] + [f"·《{p['title']}》{p['author']}：{p['lines'][0]['text']}" for p in picked]
        return {
            "answer": "\n".join(lines), "kind": "search", "source": "诗库", "confidence": "low",
            "ref": {"poem_id": picked[0]["id"], "title": picked[0]["title"], "author": picked[0]["author"],
                    "text": picked[0]["content"]},
            "items": [{"id": p["id"], "title": p["title"], "author": p["author"], "dynasty": p["dynasty"]} for p in picked],
            "chips": [f"《{picked[0]['title']}》的翻译", "推荐几首写思乡的诗"],
        }

    def answer(self, question):
        q = (question or "").strip()
        if not q:
            return {"answer": "想问点什么？可以试试：“《静夜思》表达了什么情感？”", "kind": "fallback",
                    "source": "诗库", "confidence": "low", "ref": None,
                    "chips": ["推荐几首写思乡的诗", "《春望》的翻译"]}
        if has(q, "推荐", "找几首", "来几首"):
            rep = self._recommend(q)
            if rep:
                return rep
        p = self.find_poem(q)
        if p and has(q, "怎么背", "如何背", "技巧", "方法", "难背"):
            return self._tips(p)
        if p:
            return self._poem_reply(p, q)
        a = self.find_author(q)
        if a:
            rep = self._author_reply(a)
            if rep:
                return rep
        if has(q, "推荐", "有哪些", "找几首", "来几首", "关于"):
            rep = self._recommend(q)
            if rep:
                return rep
            picks = [p for p in self.ds.poems if p.get("famous")][:4]
            if picks:
                lines = ["推荐几首："] + [f"·《{p['title']}》{p['author']}（{p['dynasty']}）——{p['emotion']}" for p in picks]
                return {"answer": "\n".join(lines), "kind": "recommend", "source": "诗库", "confidence": "high",
                        "ref": {"poem_id": picks[0]["id"], "title": picks[0]["title"],
                                "author": picks[0]["author"], "text": picks[0]["content"]},
                        "items": [{"id": p["id"], "title": p["title"], "author": p["author"], "dynasty": p["dynasty"]}
                                  for p in picks],
                        "chips": [f"《{picks[0]['title']}》的翻译", "推荐几首写思乡的诗"]}
        if has(q, "思乡", "送别", "边塞", "爱国", "田园", "月亮", "春天"):
            rep = self._recommend(q)
            if rep:
                return rep
        rep = self._search(q)
        if rep:
            return rep
        return {
            "answer": "这个问题我暂时没在诗库里找到对应内容。可以换成具体篇名或作者，比如"
                      "“《静夜思》的作者是谁”“推荐几首写送别的诗”。",
            "kind": "fallback", "source": "诗库", "confidence": "low", "ref": None,
            "chips": ["《静夜思》的作者是谁", "推荐几首写送别的诗", "《陋室铭》怎么背"],
        }