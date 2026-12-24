# -*- coding: utf-8 -*-
"""数据加载与查询（大规模诗库）。"""
import datetime
import hashlib
import json
import os
import random
import re

from core.difficulty import analyze

INDEX_FIELDS = ("id", "title", "author", "dynasty", "stage", "genre", "emotion", "featured")
GENERIC_STYLE_RE = re.compile(
    r"^(?:唐|宋|元|明|清|隋|五代|南北朝|魏晋|汉|先秦)?代?"
    r"(?:诗人|文人|词人|散曲家|杂剧作家|文学家|作者|乐府民歌|民歌)$"
)
DYNASTY_ORDER = ["先秦", "汉", "魏晋", "南北朝", "唐", "五代", "宋", "元", "明", "清"]
DYNASTY_ALIASES = {
    "东汉": "汉", "西汉": "汉", "汉": "汉",
    "晋": "魏晋", "东晋": "魏晋", "西晋": "魏晋", "魏晋": "魏晋",
    "南北": "南北朝", "南北朝": "南北朝",
    "五": "五代", "五代": "五代", "五代十国": "五代",
    "唐": "唐", "宋": "宋", "元": "元", "明": "明", "清": "清",
    "先秦": "先秦",
}


def normalize_dynasty(value):
    raw = str(value or "").strip()
    return DYNASTY_ALIASES.get(raw, raw)


def public_author(a):
    """整理作者展示字段：把原数据里误当“风格”的泛称 / 字号拆成准确标签。"""
    out = dict(a or {})
    orig = (out.get("style") or "").strip()
    bio = out.get("bio") or ""
    alias, alias_label = "", ""
    if orig and not GENERIC_STYLE_RE.match(orig):
        if "世称" in orig:
            alias, alias_label = orig, "别称"
        elif "字" in orig or "号" in orig:
            alias, alias_label = orig, "字号"
        elif "名" in orig:
            alias, alias_label = orig, "名号"
        elif orig.endswith("人"):
            alias, alias_label = orig, "籍贯"
    if not alias:
        m = re.search(r"(?:^|[，。；、\s])(字[^，。；、\s]{1,6})", bio)
        if m:
            alias, alias_label = m.group(1), "字号"
        m2 = re.search(r"(?:自号|号)([^，。；、\s]{1,8})", bio)
        if m2:
            hao = "号" + m2.group(1)
            alias = (alias + "，" + hao).strip("，") if alias else hao
            alias_label = "字号"
    style_brief = ""
    bad = ("不详", "不可考", "无从", "未见", "无明确", "难以", "缺乏", "不确", "无考", "未详", "无法")
    for m in re.finditer(r"(?:诗风|词风|文风|曲风|风格)\s*([^。；，！？]{1,20})", bio):
        cand = m.group(1).strip()
        if cand.startswith("由"):
            cand = cand[1:]
        if cand and not any(b in cand for b in bad):
            style_brief = cand[:14]
            break
    if not style_brief:
        m = re.search(r"(浪漫主义|现实主义)", bio)
        if m:
            style_brief = m.group(1)
    if not style_brief and "豪放词" in bio:
        style_brief = "豪放词派"
    if not style_brief and "婉约" in bio and "词" in bio:
        style_brief = "婉约词派"
    out["alias"] = alias
    out["alias_label"] = alias_label
    out["style_brief"] = style_brief
    out["style"] = style_brief
    return out


def _load(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


class Dataset:
    def __init__(self, root):
        self.root = root
        self.data_dir = os.path.join(root, "data")
        self.poems = _load(os.path.join(self.data_dir, "poems.json"), [])
        self.authors = _load(os.path.join(self.data_dir, "authors.json"), {})
        self.all_quotes = _load(os.path.join(self.data_dir, "quotes.json"), [])
        self.friends = _load(os.path.join(self.data_dir, "friends.json"), {"posts": []})
        self.metrics = _load(os.path.join(self.data_dir, "metrics.json"), {})
        self.validation = _load(os.path.join(self.data_dir, "validation.json"), {})

        # 朝代统一为规范值，避免「五」「南北」「东汉」「其他」等脏值出现在筛选里
        for p in self.poems:
            p["dynasty"] = normalize_dynasty(p.get("dynasty"))
        self.by_id = {p["id"]: p for p in self.poems}
        self.index = [{k: p.get(k) for k in INDEX_FIELDS} for p in self.poems]

        self.stages = self._ordered({p["stage"] for p in self.poems}, ["小学", "初中", "高中", "拓展"])
        self.genres = self._ordered({p["genre"] for p in self.poems}, ["诗", "词", "曲", "文"])
        self.emotions = sorted({p["emotion"] for p in self.poems if p.get("emotion")})
        present = {p["dynasty"] for p in self.poems}
        self.dynasties = [d for d in DYNASTY_ORDER if d in present]

        # 作者筛选项：按收录篇数排序，展示前 500 位，其余可通过搜索框输入
        counts = {}
        for p in self.poems:
            counts[p["author"]] = counts.get(p["author"], 0) + 1
        self.author_counts = counts
        self.author_filter = [a for a, _ in sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:500]]
        self._search_cache = {}
        self._diff_cache = {}

    def difficulty(self, poem):
        """返回诗文的逐字难度（py_show 与 content 对齐，metas 与 plain 对齐），带缓存。"""
        pid = poem.get("id")
        hit = self._diff_cache.get(pid)
        if hit is None and pid is not None:
            hit = analyze(poem)
            self._diff_cache[pid] = hit
        return hit or analyze(poem)

    @staticmethod
    def _ordered(values, prefer):
        head = [v for v in prefer if v in values]
        rest = sorted(values - set(head))
        return head + rest

    # ------------------------------------------------------------ 查询
    def get(self, poem_id):
        try:
            return self.by_id.get(int(poem_id))
        except (TypeError, ValueError):
            return None

    def author(self, name):
        return self.authors.get((name or "").strip())

    def _filter_poems(self, q="", stage="", genre="", emotion="", author="", dynasty="", featured=""):
        q = (q or "").strip().lower()
        dynasty = normalize_dynasty(dynasty)
        only_featured = str(featured or "").lower() in ("1", "true", "yes", "on")
        hits = []
        for p in self.poems:
            if stage and p["stage"] != stage:
                continue
            if genre and p["genre"] != genre:
                continue
            if emotion and p["emotion"] != emotion:
                continue
            if dynasty and p["dynasty"] != dynasty:
                continue
            if author and p["author"] != author:
                continue
            if only_featured and not p.get("featured") and not p.get("famous"):
                continue
            if q and q not in self._haystack(p):
                continue
            hits.append(p)
        return hits

    def search(self, q="", stage="", genre="", emotion="", author="", dynasty="",
               offset=0, limit=60, featured="", seed="", order=""):
        offset = max(0, int(offset or 0))
        limit = max(1, min(int(limit or 60), 200))
        hits = self._filter_poems(q, stage, genre, emotion, author, dynasty, featured)
        if seed:
            # “换一批”：同一个 seed 内分页顺序稳定，筛选结果随机打乱
            random.Random(str(seed)).shuffle(hits)
        elif str(order or "").lower() == "desc":
            # 列表逆序：不随机，按诗库原顺序倒着翻
            hits.reverse()
        total = len(hits)
        page = hits[offset:offset + limit]
        out = []
        for p in page:
            row = {k: p.get(k) for k in INDEX_FIELDS}
            row["featured"] = bool(p.get("featured") or p.get("famous"))
            out.append(row)
        return out, total

    def search_ids(self, q="", stage="", genre="", emotion="", author="", dynasty="", featured=""):
        hits = self._filter_poems(q, stage, genre, emotion, author, dynasty, featured)
        return [p["id"] for p in hits]

    def search_compact(self, q="", stage="", genre="", emotion="", author="", dynasty="", featured=""):
        """筛选结果精简信息（诗单按条件批量添加用，不返回正文）。"""
        hits = self._filter_poems(q, stage, genre, emotion, author, dynasty, featured)
        return [{"id": p["id"], "title": p.get("title") or "", "author": p.get("author") or "",
                 "dynasty": p.get("dynasty") or ""} for p in hits]

    def _haystack(self, p):
        hit = self._search_cache.get(p["id"])
        if hit is None:
            auth = self.authors.get(p.get("author") or "") or {}
            note_bits = []
            for n in p.get("notes") or []:
                note_bits.extend([n.get("w", ""), n.get("g", ""), n.get("py", "")])
            hit = " ".join([
                p.get("title") or "", p.get("author") or "", p.get("dynasty") or "",
                p.get("stage") or "", p.get("genre") or "", p.get("emotion") or "",
                p.get("content") or "", p.get("plain") or "",
                p.get("translation") or "", p.get("background") or "", p.get("analysis") or "",
                auth.get("dynasty") or "", auth.get("style") or "", auth.get("bio") or "",
                " ".join(note_bits)
            ]).lower()
            self._search_cache[p["id"]] = hit
        return hit

    def stats(self):
        return {
            "poems": len(self.poems),
            "authors": len(self.authors),
            "quotes": len(self.all_quotes),
            "posts": len(self.friends.get("posts", [])),
            "famous": sum(1 for p in self.poems if p.get("famous")),
            "chars": sum(len(p["plain"]) for p in self.poems),
            "stages": {s: sum(1 for p in self.poems if p["stage"] == s) for s in self.stages},
            "featured": sum(1 for p in self.poems if p.get("featured") or p.get("famous")),
        }

    def filters(self):
        return {
            "stages": self.stages,
            "dynasties": self.dynasties,
            "genres": self.genres,
            "emotions": self.emotions,
            "authors": self.author_filter,
        }

    def bootstrap(self):
        return {
            "stats": self.stats(),
            "filters": self.filters(),
            "featured": self.featured(),
            "metrics": {
                "macro_f1": self.metrics.get("macro_f1"),
                "qa_accuracy": self.metrics.get("qa_accuracy"),
                "voice_pass": (self.metrics.get("voice") or {}).get("pass_rate"),
                "updated": self.metrics.get("generated_at"),
            },
        }

    def featured(self, limit=60):
        """背诵页可轮换的推荐篇目：精讲优先，其次名篇。"""
        out = []
        for p in self.poems:
            if p.get("famous"):
                out.append({k: p.get(k) for k in INDEX_FIELDS})
        for p in self.poems:
            if len(out) >= limit:
                break
            if not p.get("famous") and p.get("source") in ("唐诗三百首", "千家诗", "诗经") \
                    and len(p["plain"]) <= 60:
                out.append({k: p.get(k) for k in INDEX_FIELDS})
        return out[:limit]

    def random_poem(self, exclude=None):
        """从全库 3200 篇中随机抽取一篇；exclude 可传篇目 id 集合避免连续重复。"""
        ex = set()
        for x in (exclude or []):
            try:
                ex.add(int(x))
            except (TypeError, ValueError):
                pass
        pool = [p for p in self.poems if p["id"] not in ex]
        if not pool:
            pool = self.poems
        return random.choice(pool) if pool else None

    # ------------------------------------------------------------ 名言
    def lucky_poem(self, openid=""):
        """今日诗签：同一天同一个人固定，只从 32 篇名篇中抽取，不调用大模型。"""
        day = datetime.date.today()
        pool = [p for p in self.poems if p.get("famous")] or self.poems
        seed = int(hashlib.md5((day.isoformat() + "|" + (openid or "")).encode("utf-8")).hexdigest(), 16)
        p = pool[seed % len(pool)]
        lines = [ln.strip() for ln in str(p.get("content") or "").split("\n") if ln.strip()]
        line = "".join(lines[:2]) if lines else str(p.get("plain") or "")[:24]
        if len(line) > 40:
            line = line[:39] + "…"
        emo = str(p.get("emotion") or "")
        yi_map = [
            (("思", "乡", "羁旅", "孤", "愁"), "给牵挂的人发条消息"),
            (("送别", "离别", "友情", "赠"), "珍惜眼前人"),
            (("边塞", "爱国", "怀古", "壮志", "豪"), "把腰杆挺直一点"),
            (("山水", "田园", "写景", "闲适", "自然"), "出门看看云和树"),
            (("爱情", "闺", "相思"), "把心意说出口"),
            (("哲理", "咏物", "讽喻"), "静下心想一件小事"),
        ]
        yi = next((v for keys, v in yi_map if any(k in emo for k in keys)), "静心慢读三分钟")
        ji_list = ["心浮气躁", "熬夜刷手机", "半途而废", "走马观花", "妄自菲薄", "把事拖到明天"]
        ji = ji_list[(seed // 7) % len(ji_list)]
        levels = ["上上签", "上签", "中吉签", "小吉签"]
        return {
            "id": p["id"],
            "title": p["title"],
            "author": p["author"],
            "dynasty": p["dynasty"],
            "line": line,
            "level": levels[(seed // 13) % len(levels)],
            "yi": yi,
            "ji": ji,
            "date_label": "%d月%d日 · 周%s" % (day.month, day.day, "一二三四五六日"[day.weekday()]),
        }

    def quote_of_day(self):
        if not self.all_quotes:
            return None
        import datetime
        idx = datetime.date.today().toordinal() % len(self.all_quotes)
        return self.all_quotes[idx]

    def quote_pool(self, count=12, seed=None):
        """取一组适合轮播的名句：优先精讲与名篇。"""
        rnd = random.Random(seed)
        pool = self.all_quotes[:240] if len(self.all_quotes) > 240 else self.all_quotes
        count = max(1, min(int(count or 12), 50))
        if len(pool) <= count:
            return pool
        return rnd.sample(pool, count)

    # ------------------------------------------------------------ 诗友圈
    def posts_page(self, offset=0, limit=20):
        posts = self.friends.get("posts", [])
        total = len(posts)
        offset = max(0, int(offset or 0))
        limit = max(1, min(int(limit or 20), 50))
        return posts[offset:offset + limit], total

    def post(self, post_id):
        for p in self.friends.get("posts", []):
            if str(p.get("id")) == str(post_id):
                return p
        return None

    # ------------------------------------------------------------ 挖空
    def blank_positions(self, poem, count=8, seed=None):
        """挖空位置：优先挖重点 / 难点 / 易错字，其余按正文均匀分布，只挖汉字。
        seed 为 None 时沿用稳定布局；传入 seed/nonce 时每次重新随机（“换一组” / AI 随机挖空）。"""
        plain = poem["plain"]
        plain_meta = self.difficulty(poem)["plain_meta"]
        candidates = [i for i, ch in enumerate(plain) if "\u4e00" <= ch <= "\u9fa5"]
        if not candidates:
            return []
        count = max(1, min(int(count or 8), 20, len(candidates)))
        rnd = random.Random(poem["id"] * 97 + count if seed is None else seed)
        weighted = [i for i in candidates
                    if i < len(plain_meta) and plain_meta[i] and plain_meta[i].get("weight", 1.0) >= 2.0]
        wset = set(weighted)
        normal = [i for i in candidates if i not in wset]
        rnd.shuffle(weighted)
        rnd.shuffle(normal)
        n_weighted = min(len(weighted), max(1, int(round(count * 0.7))))
        picked = weighted[:n_weighted]
        rest = normal + weighted[n_weighted:]
        rnd.shuffle(rest)
        picked += rest[:count - len(picked)]
        return sorted(picked[:count])

    def blank_sentences(self, poem, count=4, seed=None):
        """随机挑选要挖空的句子下标。"""
        sents = self.sentences(poem)
        if not sents:
            return []
        count = max(1, min(int(count or 4), 14, len(sents)))
        rnd = random.Random(poem["id"] * 113 + count if seed is None else seed)
        idxs = list(range(len(sents)))
        rnd.shuffle(idxs)
        return sorted(idxs[:count])

    def sentences(self, poem):
        """把正文拆成句，供“挖句”和“逐句隐藏/朗读”使用。"""
        lines = [ln.strip() for ln in str(poem.get("content") or "").split("\n") if ln.strip()]
        out = []
        for li, line in enumerate(lines):
            parts = [s for s in re.findall(r"[^。！？；，,!?;]+[。！？；，,!?;]?", line) if s.strip()]
            for sent in parts:
                if len(re.findall(r"[\u4e00-\u9fa5]", sent)) >= 1:
                    out.append({"index": len(out), "line": li, "text": sent.strip()})
        return out

    # ------------------------------------------------------------ 检索辅助
    def find_poems(self, text, limit=3):
        """按片段找诗，供问答引用。"""
        text = re.sub(r"\s+", "", text or "")
        if len(text) < 2:
            return []
        hits = [p for p in self.poems if text in p["plain"] or text in p["title"]]
        return hits[:limit]