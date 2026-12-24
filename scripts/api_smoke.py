# -*- coding: utf-8 -*-
"""接口冒烟测试：python scripts/api_smoke.py [port]"""
import json
import os
import random
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = sys.argv[1] if len(sys.argv) > 1 else "8124"
BASE = "http://127.0.0.1:%s" % PORT
OPENID = "smoke_%d" % random.randint(1000, 9999)
OTHER = "smoke_other_%d" % random.randint(1000, 9999)
PASS, FAIL = [], []


def call_as(openid, path, data=None, method=None):
    url = BASE + path
    body = None
    headers = {"X-Openid": openid}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method or ("POST" if data else "GET"))
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call(path, data=None, method=None):
    return call_as(OPENID, path, data, method)


def raw(path):
    req = urllib.request.Request(BASE + path, headers={"X-Openid": OPENID})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return resp.read(), resp.headers.get("Content-Type", "")


def ok(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name + (("  " + str(detail)) if detail and not cond else ""))


def main():
    t0 = time.time()
    boot = call("/api/bootstrap")
    net = call("/api/network")
    ok("局域网地址接口返回当前地址与小程序配置",
       str(net.get("local_url", "")).endswith(":" + PORT) and
       str(net.get("lan_url", "")).startswith("http://") and
       isinstance(net.get("lan_urls"), list) and len(net.get("lan_urls")) >= 1 and
       isinstance(net.get("miniprogram_config"), dict), net)
    ok("bootstrap 不再下发全量索引", "index" not in boot, list(boot)[:8])
    ok("诗文总量 3340（去重后）", boot["stats"]["poems"] == 3340, boot["stats"]["poems"])
    ok("学段覆盖小学/初中/高中", boot["stats"]["stages"].get("小学") == 120 and
       boot["stats"]["stages"].get("初中") == 117 and boot["stats"]["stages"].get("高中") == 69,
       boot["stats"].get("stages"))
    ok("精选古诗文 1256 篇（含拓展名篇）", boot["stats"].get("featured") == 1256 and
       boot["stats"].get("stages", {}).get("拓展", 0) > 900, boot["stats"].get("featured"))
    ok("名言与推荐位", len(boot["quotes"]) == 24 and len(boot["featured"]) == 60,
       (len(boot["quotes"]), len(boot["featured"])))
    ok("语音识别状态可查", "enabled" in boot["asr"], boot.get("asr"))
    ok("语音与大模型状态可查",
       isinstance(boot["asr"].get("enabled"), bool) and isinstance(boot["llm"].get("enabled"), bool),
       (boot.get("asr"), boot.get("llm")))
    ok("筛选项齐全",
       all(boot["filters"].get(k) for k in ("stages", "dynasties", "genres", "emotions", "authors")),
       boot["filters"])
    print("    bootstrap %.2fs" % (time.time() - t0))

    r = call("/api/poems?stage=%E5%B0%8F%E5%AD%A6&limit=5")
    ok("按学段筛选（小学 120 篇）", r["total"] == 120 and len(r["items"]) == 5, r["total"])
    ok("列表字段含精选标记",
       set(r["items"][0]) == {"id", "title", "author", "dynasty", "stage", "genre", "emotion", "featured"},
       r["items"][0])
    r = call("/api/poems?q=%E6%98%8E%E6%9C%88&limit=3")
    ok("全文搜索", r["total"] > 0, r["total"])
    for kw, exp_id in (("静夜思", 1), ("春晓", 2), ("约客", 3297)):
        rr = call("/api/poems?q=" + urllib.parse.quote(kw) + "&limit=10")
        same = [x for x in rr["items"] if x["title"] == kw]
        ok("搜索《%s》不重复（唯一结果）" % kw, len(same) == 1 and same[0]["id"] == exp_id,
           [(x["id"], x["title"]) for x in rr["items"][:4]])
    r = call("/api/poems?author=%E6%9D%8E%E7%99%BD&limit=3")
    ok("按作者筛选", r["total"] > 50, r["total"])
    r1 = call("/api/poems?limit=30&offset=0")
    r2 = call("/api/poems?limit=30&offset=30")
    ok("分页不重复", r1["items"][0]["id"] != r2["items"][0]["id"] and len(r2["items"]) == 30,
       (r1["items"][0]["title"], r2["items"][0]["title"]))
    for key, val in (("dynasty", "%E5%94%90"), ("emotion", "%E6%80%9D%E4%B9%A1"),
                     ("genre", "%E8%AF%8D")):
        rr = call("/api/poems?%s=%s&limit=2" % (key, val))
        ok("按 %s 筛选" % key, rr["total"] > 0, rr["total"])
    feat = call("/api/poems?featured=1&limit=30&seed=abc123")
    ok("精选古诗文筛选 1256 篇", feat["total"] == 1256 and len(feat["items"]) == 30 and
       all(x.get("featured") for x in feat["items"]), feat["total"])
    ext = call("/api/poems?stage=%E6%8B%93%E5%B1%95&limit=5")
    ext_feat = call("/api/poems?stage=%E6%8B%93%E5%B1%95&featured=1&limit=5")
    ok("拓展学段可筛选且含精选拓展篇目", ext["total"] == 3034 and ext_feat["total"] == 950 and
       all(x.get("stage") == "拓展" and x.get("featured") for x in ext_feat["items"]),
       (ext["total"], ext_feat["total"]))
    # 搜索已绑定标题 / 原文 / 译文 / 背景 / 赏析 / 作者背景 / 字词解析等字段
    for label, kw, expect in (("译文", "泛起了一层白霜", 1), ("创作背景", "旅居扬州", 1),
                              ("赏析", "寻常意象", 1), ("作者背景", "浪漫主义", 1),
                              ("字词解析", "抬起头", 1)):
        rr = call("/api/poems?q=" + urllib.parse.quote(kw) + "&limit=5")
        ok("搜索可命中%s字段" % label, rr["total"] >= expect and any(x["id"] == 1 for x in rr["items"]),
           (rr["total"], [x["title"] for x in rr["items"][:3]]))
    feat_same = call("/api/poems?featured=1&limit=30&seed=abc123")
    feat_other = call("/api/poems?featured=1&limit=30&seed=zzz999")
    ok("精选列表按 seed 稳定分页且可换一批",
       [x["id"] for x in feat["items"]] == [x["id"] for x in feat_same["items"]] and
       [x["id"] for x in feat["items"]] != [x["id"] for x in feat_other["items"]],
       ([x["title"] for x in feat["items"]][:2], [x["title"] for x in feat_other["items"]][:2]))

    poem = call("/api/poem?id=1")["poem"]
    ok("单篇详情", poem["title"] == "静夜思" and len(poem["py_chars"]) == len(poem["content"]),
       (len(poem["py_chars"]), len(poem["content"])))
    ok("详情不返回作者背景字段", "author_bio" not in poem and poem.get("author_works_count", 0) > 0,
       poem.get("author_bio", "")[:20])
    ok("详情带难字注音标记", len(poem.get("py_show", [])) == len(poem["content"]) and sum(poem["py_show"]) == 0,
       sum(poem.get("py_show", [])))
    ok("详情按逗号/句号切句（静夜思 4 句）", len(poem.get("sentences", [])) == 4 and
       poem["sentences"][0]["text"] == "床前明月光，", [s.get("text") for s in poem.get("sentences", [])])
    ok("详情返回字词解析", len(poem.get("notes", [])) >= 2, len(poem.get("notes", [])))
    rare = call("/api/poem?id=6")["poem"]
    ok("难字才注音（江雪 蓑笠）", sum(rare.get("py_show", [])) == 2, sum(rare.get("py_show", [])))

    # 全库随机与每次重随机挖空
    rnd = call("/api/random-poem?exclude=1")
    ok("全库随机换一首且排除当前篇", rnd["poem"]["id"] != 1 and rnd["poem"]["id"] > 0, rnd["poem"]["id"])
    rnd2 = call("/api/random-poem")
    ok("随机接口包含完整诗文", len(rnd2["poem"].get("plain", "")) >= 4 and "content" in rnd2["poem"],
       rnd2["poem"].get("title"))
    b1 = call("/api/blank?poem_id=1&count=6&nonce=a1")["positions"]
    b2 = call("/api/blank?poem_id=1&count=6&nonce=a2")["positions"]
    b3 = call("/api/blank?poem_id=1&count=6&nonce=a1")["positions"]
    ok("挖字支持 nonce 重随机且同 nonce 稳定", b1 == b3 and len(b1) == 6 and len(b2) == 6, (b1, b2))
    sb = call("/api/blank?poem_id=1&unit=sentence&count=4&nonce=s1")
    ok("挖句返回句子下标", sb.get("unit") == "sentence" and len(sb.get("sentence_indices", [])) == 4 and
       len(sb.get("sentences", [])) == 4, sb.get("sentence_indices"))
    rb = call("/api/check", {"poem_id": 1, "mode": "blank", "positions": [], "answers": {}})
    ok("挖字不传位置时自动出题并记录", rb.get("result", {}).get("total") == 8 and
       rb.get("result", {}).get("mode") == "blank", rb.get("result", {}).get("total"))
    ok("挖字结果不再下发艾宾浩斯复习", "review" not in rb.get("result", {}), rb.get("result", {}).get("review"))

    # 朗读 TTS
    wav, ctype = raw("/api/tts?poem_id=1")
    ok("语音朗读返回 wav 音频", wav[:4] == b"RIFF" and "audio" in ctype and len(wav) > 1000,
       (ctype, len(wav), wav[:4]))
    wav2, ctype2 = raw("/api/tts?text=" + urllib.parse.quote("明月"))
    ok("单句/字词朗读返回 wav 音频", wav2[:4] == b"RIFF" and "audio" in ctype2 and len(wav2) > 500,
       (ctype2, len(wav2)))

    # 语音：原文 + 同音字
    text = poem["plain"]
    r = call("/api/check", {"poem_id": 1, "mode": "voice", "text": text, "seconds": 30})
    ok("语音满分", r["result"]["score"] == 100 and "review" not in r["result"], r["result"]["score"])
    homo = text.replace("霜", "双")
    r = call("/api/check", {"poem_id": 1, "mode": "voice", "text": homo, "seconds": 30})
    ok("同音字容错", r["result"]["score"] == 100 and r["result"]["homophones"], r["result"]["score"])
    r = call("/api/check", {"poem_id": 1, "mode": "text", "text": homo})
    ok("默写仍然严格要求", r["result"]["score"] < 100, r["result"]["score"])
    w = r["result"].get("weights") or {}
    ok("加权评分与评语", bool(r["result"].get("comment")) and w.get("groups", {}).get("易错点", {}).get("total", 0) > 0,
       (r["result"].get("comment", "")[:16], w.get("total")))
    r = call("/api/check", {"poem_id": 1, "mode": "text", "text": ""})
    ok("空着不填 0 分", r["result"]["score"] == 0)

    blank = call("/api/blank?poem_id=1&count=6")
    answers = {str(p): "错" for p in blank["positions"]}
    r = call("/api/check", {"poem_id": 1, "mode": "blank", "positions": blank["positions"], "answers": answers})
    ok("挖字全错 0 分", r["result"]["score"] == 0, r["result"]["score"])
    idx = sb["sentence_indices"]
    s_ans = {str(i): poem["sentences"][i]["text"] for i in idx}
    r = call("/api/check", {"poem_id": 1, "mode": "blank", "unit": "sentence",
                            "sentence_indices": idx, "answers": s_ans})
    ok("挖句整句写对满分", r["result"]["score"] == 100 and r["result"].get("unit") == "sentence" and
       r["result"].get("correct") == 4 and r["result"].get("total") == 4,
       (r["result"].get("score"), r["result"].get("unit")))
    r = call("/api/check", {"poem_id": 1, "mode": "blank", "unit": "sentence",
                            "sentence_indices": [0, 1], "answers": {"0": "床前明月光，", "1": "举头望明月，"}})
    ok("挖句部分答对按字数加权给分", 0 < r["result"]["score"] < 100 and r["result"].get("unit") == "sentence",
       r["result"].get("score"))
    r = call("/api/check", {"poem_id": 1, "mode": "blank", "unit": "sentence",
                            "sentence_indices": [0, 1], "answers": {"0": "错句", "1": ""}})
    ok("挖句空着按 0 分计", r["result"]["score"] == 0 and
       any(b["type"] == "missing" for b in r["result"].get("blanks", [])), r["result"]["score"])

    a = call("/api/ask", {"question": "《静夜思》表达了什么情感"})
    ok("问答命中诗库", a["kind"] == "poem" and a["confidence"] == "high", a.get("kind"))
    ok("问答引擎可用", a.get("engine") in ("rule", "ernie") and bool(a.get("answer")), a.get("engine"))
    s1 = call("/api/qa/suggestions?count=8")["items"]
    s2 = call("/api/qa/suggestions?count=8&exclude=" + urllib.parse.quote("|".join(s1)))["items"]
    ok("推荐问句 8 条且换批不重复", len(s1) == 8 and len(s2) == 8 and not (set(s1) & set(s2)),
       (len(s1), len(s2)))
    a2 = call("/api/ask", {"question": "《静夜思》表达了什么情感", "exclude": s1})
    ok("问答返回下一批推荐不重复", len(a2.get("suggestions", [])) == 8 and not (set(a2["suggestions"]) & set(s1)),
       len(a2.get("suggestions", [])))
    a = call("/api/ask", {"question": "用一句话解释赋比兴，并举一个例子"})
    ok("拓展问题走 ERNIE 或明确降级", bool(a.get("answer")) and
       (a.get("engine") == "ernie" or a.get("note") or a.get("engine_error")),
       (a.get("engine"), a.get("confidence"), a.get("engine_error")))
    a3 = call("/api/ask", {"question": "《静夜思》表达了什么情感"})
    ok("简单题继续走高置信规则快答", a3.get("engine") == "rule" and a3.get("kind") == "poem", a3.get("engine"))
    a4 = call("/api/ask", {"question": "就只有一首王维的《送别》吗"})
    ok("追问/数量类问题交给大模型兜底", bool(a4.get("answer")) and
       (a4.get("engine") == "ernie" or a4.get("note") or a4.get("engine_error")) and
       (a4.get("engine") != "ernie" or not str(a4.get("answer", "")).startswith("《送别》· 王维")),
       (a4.get("engine"), a4.get("note"), str(a4.get("answer", ""))[:40]))

    q = call("/api/quotes?limit=8")
    ok("名言轮播取到数据", len(q["items"]) >= 8, len(q["items"]))
    add = call("/api/quotes", {"text": "测试自添名言，一句就好", "author": "我", "source": "冒烟测试"})
    ok("手动添加名言", add["ok"] and add["item"]["mine"], add)
    upd = call("/api/quotes/update", {"id": add["item"]["id"], "text": "修改后的测试名言",
                                      "author": "苏轼", "source": "定风波"})
    ok("修改自添名言", upd["ok"] and upd["item"]["q"] == "修改后的测试名言" and
       upd["item"]["author"] == "苏轼" and upd["item"]["title"] == "定风波", upd)
    q2 = call("/api/quotes?limit=12&exclude=" + urllib.parse.quote("修改后的测试名言"))
    ok("名言排除已读", all(x["q"] != "修改后的测试名言" for x in q2["items"]))
    dele = call("/api/quotes/delete", {"id": add["item"]["id"]})
    ok("删除自添名言", dele["ok"])

    f = call("/api/friends?limit=5")
    ok("诗友圈分页", len(f["items"]) == 5 and f["total"] >= 1600 and f.get("static_total") == 2026, f.get("static_total"))
    f20 = call("/api/friends?limit=20&seed=abc123")
    modern_items = [x for x in f20["items"] if x.get("author_type") == "modern"]
    ok("每批含当代网友原创古诗", len(modern_items) >= 1 and all(x.get("poem_title") for x in modern_items),
       len(modern_items))
    if modern_items:
        md = call("/api/friends/post?id=" + urllib.parse.quote(modern_items[0]["id"]))
        ok("动态详情接口", md.get("ok") and md["post"]["author_type"] == "modern" and
           len(md["post"]["replies"]) >= 2 and any(r["who"] == md["post"]["author"] for r in md["post"]["replies"]),
           len(md.get("post", {}).get("replies", [])))
    f1 = call("/api/friends?limit=20&seed=11")
    f2 = call("/api/friends?limit=20&seed=11")
    f3 = call("/api/friends?limit=20&seed=99")
    ok("动态按 seed 随机且可稳定分页",
       [x["id"] for x in f1["items"]] == [x["id"] for x in f2["items"]] and
       [x["id"] for x in f1["items"]] != [x["id"] for x in f3["items"]],
       ([x.get("id") for x in f1["items"]][:2]))
    def _user_ids(rs):
        return [x["id"] for x in rs["items"] if str(x.get("id", "")).startswith("u")]

    def _static_ids(rs):
        return [x["id"] for x in rs["items"] if not str(x.get("id", "")).startswith("u")]

    def _walk_feed(seed):
        all_items, off = [], 0
        while off < 2200:
            rr = call("/api/friends?limit=50&offset=%d&seed=%s" % (off, seed))
            if not rr["items"]:
                break
            all_items.extend(rr["items"])
            off += 50
        return all_items

    wa, wb = _walk_feed(11), _walk_feed(99)
    ua = [i for i, x in enumerate(wa) if str(x["id"]).startswith("u")]
    ub = [i for i, x in enumerate(wb) if str(x["id"]).startswith("u")]
    ok("换一批时用户发布的动态一起参与重排（不再固定置顶）",
       len(ua) == len(ub) >= 1 and ua != ub and not all(i < 8 for i in ua),
       (ua[:6], ub[:6]))
    ok("换一批时静态动态也随 seed 重排", _static_ids(f1)[:4] != _static_ids(f3)[:4],
       (_static_ids(f1)[:4], _static_ids(f3)[:4]))
    f0 = call("/api/friends?limit=10")
    ok("不带 seed 时用户发布的动态仍排在最前", f0["items"][0]["id"].startswith("u"),
       [x["id"] for x in f0["items"][:3]])
    ok("动态总数 = 用户动态 + 2026 静态动态",
       f1["total"] == f1["user_total"] + f1["static_total"] and f1["static_total"] == 2026 and
       f1["total"] >= 2026 and f1["user_total"] >= 1, (f1["total"], f1["user_total"], f1["static_total"]))
    fuser = call("/api/friends?limit=50&scope=user")
    ok("只看用户发布的动态（scope=user）", fuser.get("scope") == "user" and fuser["total"] == fuser["user_total"] and
       len(fuser["items"]) == fuser["user_total"] and all(str(x["id"]).startswith("u") for x in fuser["items"]) and
       fuser["static_total"] == 2026, (fuser.get("scope"), fuser["total"], [x["id"] for x in fuser["items"]][:5]))
    ok("用户动态带发布时间与 days_ago 字段",
       all("created_at" in x and isinstance(x.get("days_ago"), int) for x in fuser["items"]),
       [(x.get("id"), x.get("created_at"), x.get("days_ago")) for x in fuser["items"][:3]])
    au = call("/api/author?name=" + urllib.parse.quote("李白"))
    ok("作者主页含作品与动态", bool(au["works"]) and bool(au["posts"]), (len(au["works"]), len(au["posts"])))
    ok("作者动态带点赞与评论", all(("liked" in p) and ("likes" in p) and len(p.get("replies", [])) >= 2 for p in au["posts"]),
       len(au["posts"]))
    static_posts = [x for x in f20["items"] if not str(x.get("id", "")).startswith("u")]
    ok("预置动态均有作者回复", bool(static_posts) and all(
        any(r.get("who") == x.get("author") for r in x.get("replies", [])) for x in static_posts),
       len(static_posts))
    pid = f["items"][0]["id"]
    like = call("/api/friends/like", {"id": pid})
    ok("点赞", like["ok"] and like["liked"], like)
    rep = call("/api/friends/reply", {"id": pid, "text": "接口测试回复"})
    ok("回复", rep["ok"], rep)
    total_before = call("/api/friends?limit=1")
    pub = call("/api/friends", {"text": "发布测试", "poem_id": 1})
    ok("发布动态", pub["ok"], pub)
    f2 = call("/api/friends?limit=1")
    ok("发布后动态总数与用户动态数同步 +1",
       f2["total"] == total_before["total"] + 1 and f2["user_total"] == total_before["user_total"] + 1 and
       f2["static_total"] == total_before["static_total"] == 2026,
       (total_before["total"], f2["total"], total_before["user_total"], f2["user_total"]))
    fu2 = call("/api/friends?limit=50&scope=user")
    ok("只看用户发布：新动态排第一且总数一致",
       fu2["items"][0]["id"] == pub["id"] and fu2["total"] == fu2["user_total"] == total_before["user_total"] + 1,
       (fu2["items"][0]["id"], fu2["total"], fu2["user_total"]))
    my_nick = call("/api/profile").get("nick")
    ok("新动态置顶且本人标记并显示当前昵称", f2["items"][0]["id"].startswith("u") and
       f2["items"][0].get("self") is True and f2["items"][0].get("author") == my_nick and my_nick != "我",
       (f2["items"][0].get("id"), f2["items"][0].get("self"), f2["items"][0].get("author"), my_nick))
    other_feed = call_as(OTHER, "/api/friends?limit=5")
    other_post = [x for x in other_feed["items"] if x["id"] == pub["id"]]
    ok("别人设备看同一条动态不标“我”", len(other_post) == 1 and other_post[0].get("self") is False and
       other_post[0].get("author") != "我",
       (len(other_post), other_post[0].get("self") if other_post else None,
        other_post[0].get("author") if other_post else None))
    uedit = call("/api/friends/update", {"id": pub["id"], "text": "修改后的发布测试"})
    ok("修改自己发布的动态", uedit["ok"] and uedit["text"] == "修改后的发布测试", uedit)
    udetail = call("/api/friends/post?id=" + urllib.parse.quote(pub["id"]))
    ok("修改后详情同步", udetail["post"]["text"] == "修改后的发布测试", udetail["post"]["text"])
    nk = call("/api/profile", {"nick": "接口新昵称"})
    fp_nick = call("/api/profile")
    mp_hit = [x for x in fp_nick.get("my_posts", []) if x.get("id") == pub["id"]]
    other_feed2 = call_as(OTHER, "/api/friends?limit=30")
    op_rows = [x for x in other_feed2.get("items", []) if x.get("id") == pub["id"]]
    feed_nick = call("/api/friends?limit=5")
    self_nick_row = next((x for x in feed_nick.get("items", []) if x.get("id") == pub["id"]), {})
    ok("改昵称同步已发布动态的昵称（含本人视角）", nk.get("ok") and fp_nick.get("nick") == "接口新昵称" and bool(mp_hit) and
       bool(op_rows) and op_rows[0].get("author") == "接口新昵称" and self_nick_row.get("author") == "接口新昵称",
       (nk.get("nick"), len(mp_hit), op_rows[0].get("author") if op_rows else None,
        self_nick_row.get("author")))
    # 允许重名：另一位诗友改成同昵称也应成功，且点作者主页按诗友号区分，不会把两人动态混在一起
    other_nk = call_as(OTHER, "/api/profile", {"nick": "接口新昵称"})
    other_pub = call_as(OTHER, "/api/friends", {"text": "接口冒烟重名诗友动态", "poem_id": 1})
    other_id = other_pub.get("id")
    dup_my_uid = op_rows[0].get("author_id") if op_rows else ""
    dup_my_page = call_as(OPENID, "/api/author?name=" + urllib.parse.quote("接口新昵称") + "&uid=" +
                          urllib.parse.quote(dup_my_uid or ""))
    dup_my_ids = [x.get("id") for x in dup_my_page.get("posts", [])]
    other_row = next((x for x in call_as(OPENID, "/api/friends?limit=40")["items"] if x.get("id") == other_id), {})
    other_page = call_as(OPENID, "/api/author?name=" + urllib.parse.quote("接口新昵称") + "&uid=" +
                         urllib.parse.quote(other_row.get("author_id") or ""))
    other_ids = [x.get("id") for x in other_page.get("posts", [])]
    ok("允许重名且诗友主页按诗友号区分", other_nk.get("ok") and other_nk.get("nick") == "接口新昵称" and
       bool(other_id) and pub["id"] in dup_my_ids and other_id not in dup_my_ids and
       other_id in other_ids and pub["id"] not in other_ids,
       (other_nk.get("nick"), dup_my_ids[:3], other_ids[:3]))
    if other_id:
        call_as(OTHER, "/api/friends/delete", {"id": other_id})
    bad_del = call("/api/friends/delete", {"id": "s1"})
    ok("不能删除预置古人动态", not bad_del.get("ok"), bad_del)
    other_del = call_as(OTHER, "/api/friends/delete", {"id": pub["id"]})
    ok("不能删除别人发布的动态", not other_del.get("ok"), other_del)
    udel = call("/api/friends/delete", {"id": pub["id"]})
    ok("删除自己发布的动态", udel["ok"], udel)

    fav = call("/api/favorites", {"poem_id": 1, "action": "add"})
    ok("收藏", fav["favorite"] is True, fav)
    ok("收藏列表回读", 1 in call("/api/favorites")["ids"])
    fav_q = q["items"][0]
    fav_qtext = fav_q["q"]
    qadd = call("/api/favorites/quote", {"q": fav_qtext, "author": fav_q.get("author", ""),
                                         "title": fav_q.get("title", ""),
                                         "poem_id": fav_q.get("poem_id", 0), "action": "add"})
    ok("收藏名言警句", qadd["ok"] and qadd["favorite"] is True, qadd)
    qfav = call("/api/favorites")
    ok("名言收藏列表回读", fav_qtext in qfav.get("quote_keys", []) and
       any(x["q"] == fav_qtext for x in qfav.get("quote_items", [])), len(qfav.get("quote_keys", [])))
    p6 = call("/api/poem?id=6")
    line_text = p6["poem"]["content"].split("\n")[1].strip()
    ladd = call("/api/favorites/line", {"poem_id": 6, "line_index": 1, "action": "add"})
    ok("单独收藏诗句", ladd["ok"] and ladd["favorite"] is True and ladd["text"] == line_text, ladd)
    lfav = call("/api/favorites")
    ok("诗句收藏列表回读", any(x["poem_id"] == 6 and x["line_index"] == 1 and x["text"] == line_text
                              for x in lfav.get("line_items", [])), len(lfav.get("line_items", [])))
    p6b = call("/api/poem?id=6")
    ok("详情返回已收藏诗句标记", 1 in p6b.get("poem", {}).get("line_favs", []),
       p6b.get("poem", {}).get("line_favs"))
    prof = call("/api/profile")
    ok("我的页含名言摘抄", any(x["q"] == fav_qtext for x in prof.get("quote_favorite_items", [])) and
       prof["stats"].get("quote_favorites", 0) >= 1, prof["stats"].get("quote_favorites"))
    ok("我的页含收藏诗句", any(x["poem_id"] == 6 and x["line_index"] == 1 and x["text"] == line_text
                              for x in prof.get("line_favorite_items", [])) and
       prof["stats"].get("line_favorites", 0) >= 1, prof["stats"].get("line_favorites"))
    qrem = call("/api/favorites/quote", {"q": fav_qtext, "action": "remove"})
    ok("取消收藏名言警句", qrem["ok"] and qrem["favorite"] is False and
       fav_qtext not in call("/api/favorites").get("quote_keys", []), qrem)
    lrem = call("/api/favorites/line", {"poem_id": 6, "line_index": 1, "action": "remove"})
    ok("取消收藏诗句", lrem["ok"] and lrem["favorite"] is False and
       call("/api/poem?id=6")["poem"].get("line_favs") == [], lrem)
    ok("只记录语音时长", prof["stats"]["count"] >= 2 and prof["stats"]["voice_count"] >= 2 and
       prof["stats"]["minutes"] > 0, prof["stats"])
    modes = {r.get("mode") for r in prof["records"]}
    ok("背诵记录覆盖语音/默写/挖空且带模式名", {"voice", "text", "blank"} <= modes and
       all(r.get("mode_name") for r in prof["records"]), (modes, prof["records"][:2]))
    ok("我的页含总练习与近 7 天活跃", prof["stats"]["total_attempts"] >= 5 and
       len(prof.get("activity", [])) == 7, prof["stats"])
    ok("我的页不再下发艾宾浩斯与监督字段",
       "review_summary" not in prof and "review_due" not in prof and "supervise" not in prof and
       "supervise_code" not in prof, [k for k in prof if "review" in k or "supervise" in k])
    ok("我的页统计", prof["stats"]["minutes"] > 0 and prof["nick"], prof["stats"])
    ok("指标存在", prof["metrics"].get("macro_f1") and prof["metrics"].get("qa_accuracy"), prof["metrics"])
    ok("最近记录带篇名", all(r.get("title") for r in prof["records"]), prof["records"][:1])

    # 最近背诵：自选批量删除（新增 3 条测试记录，再删其中 2 条）
    for _ in range(3):
        call("/api/check", {"poem_id": 1, "mode": "text",
                            "text": "床前明月光，疑是地上霜。举头望明月，低头思故乡。", "seconds": 5})
    before_rec = call("/api/profile")["records"]
    new_ids = [r["id"] for r in before_rec[:3]]
    other_bd = call_as(OTHER, "/api/records/batch_delete", {"ids": new_ids})
    ok("不能批量删除别人的记录", other_bd.get("ok") and other_bd.get("count") == 0 and
       all(rid in [x["id"] for x in call("/api/profile")["records"]] for rid in new_ids), other_bd)
    bd = call("/api/records/batch_delete", {"ids": new_ids[:2] + [new_ids[0], 0, -3, "x", 99999999]})
    after_rec = call("/api/profile")["records"]
    after_ids = [r["id"] for r in after_rec]
    ok("批量删除所选记录（去重且忽略非法 id）", bd.get("ok") and bd.get("count") == 2 and
       new_ids[0] not in after_ids and new_ids[1] not in after_ids and new_ids[2] in after_ids, bd)
    empty_msg = ""
    try:
        call("/api/records/batch_delete", {"ids": []})
    except urllib.error.HTTPError as e:
        empty_msg = (str(e.code) + " " + e.read().decode("utf-8"))
    ok("批量删除空入参给出明确提示", empty_msg.startswith("400") and "请先勾选" in empty_msg, empty_msg)

    # 自建背诵计划：创建 / 编辑 / 完成 / 恢复 / 删除
    pl = call("/api/plans", {"action": "create", "title": "接口冒烟计划", "target_count": 3,
                             "deadline": "2026-12-25", "note": "每天一首"})
    plan_id = pl.get("id")
    ok("创建背诵计划", pl.get("ok") and plan_id and any(x["id"] == plan_id and x["title"] == "接口冒烟计划"
                                                for x in pl.get("items", [])), pl.get("items"))
    pl2 = call("/api/plans", {"action": "update", "id": plan_id, "title": "接口冒烟计划改",
                              "target_count": 5, "deadline": "", "note": ""})
    one = [x for x in pl2.get("items", []) if x["id"] == plan_id]
    ok("编辑背诵计划", len(one) == 1 and one[0]["title"] == "接口冒烟计划改" and one[0]["target_count"] == 5 and
       one[0]["deadline"] == "", one)
    pl3 = call("/api/plans", {"action": "toggle", "id": plan_id})
    one = [x for x in call("/api/plans").get("items", []) if x["id"] == plan_id]
    ok("标记计划完成", pl3.get("ok") and pl3.get("done") is True and len(one) == 1 and
       one[0].get("done") is True, (pl3, one))
    pl4 = call("/api/plans", {"action": "toggle", "id": plan_id})
    one = [x for x in call("/api/plans").get("items", []) if x["id"] == plan_id]
    ok("恢复计划", pl4.get("ok") and pl4.get("done") is False and len(one) == 1 and
       one[0].get("done") is False, (pl4, one))
    pg = call("/api/plans")
    ok("计划列表回读", any(x["id"] == plan_id for x in pg.get("items", [])), len(pg.get("items", [])))
    prof2 = call("/api/profile")
    ok("我的页返回计划与计划计数", any(x["id"] == plan_id for x in prof2.get("plans", [])) and
       prof2["stats"].get("plan_count", 0) >= 1 and prof2["stats"].get("active_plan_count", 0) >= 1,
       (prof2["stats"].get("plan_count"), prof2["stats"].get("active_plan_count")))
    pl5 = call("/api/plans", {"action": "delete", "id": plan_id})
    ok("删除背诵计划", pl5.get("ok") and plan_id not in [x["id"] for x in call("/api/plans").get("items", [])], pl5)

    # ============ 本轮新增：时长分项 / 成就勋章 / 小玩法 / 自背篇目 / OCR / 音频转写 ============
    chk_text = call("/api/check", {"poem_id": 1, "mode": "text", "text": "床前明月光，疑是地上霜。举头望明月，低头思故乡。",
                                   "seconds": 12})
    ok("默写判分返回秒数", chk_text.get("ok") and chk_text.get("result", {}).get("score") == 100 and
       chk_text.get("result", {}).get("seconds") == 12, chk_text.get("result", {}).get("seconds"))
    prof_new = call("/api/profile")
    st = prof_new.get("stats", {})
    ok("我的页分项记录语音/默写/挖空时长",
       st.get("voice_seconds", 0) >= 30 and st.get("text_seconds", 0) >= 12 and "blank_seconds" in st,
       (st.get("voice_seconds"), st.get("text_seconds"), st.get("blank_seconds")))
    ach = call("/api/achievements")
    ok("成就勋章定义 23 枚且带分组", len(ach.get("items", [])) == 23 and len(ach.get("groups", [])) >= 4 and
       ach.get("total") == 23 and all(x.get("key") and x.get("name") and x.get("icon") for x in ach.get("items", [])),
       (ach.get("total"), ach.get("groups")))
    ok("我的页内嵌成就进度", isinstance(prof_new.get("achievements", {}).get("items"), list) and
       prof_new.get("achievements", {}).get("total") == 23, prof_new.get("achievements", {}).get("earned_count"))

    # 自背篇目：创建 / 详情 / 挖空 / TTS / 判分 / 删除
    content = "千山鸟飞绝，万径人踪灭。\n孤舟蓑笠翁，独钓寒江雪。"
    cs = call("/api/custom/save", {"action": "create", "title": "接口自背测试", "author": "测试", "content": content})
    cid = cs.get("id")
    cpoem = cs.get("poem_id")
    ok("新增自背篇目并映射负数 poem_id", cs.get("ok") and cid and cpoem == -int(cid), (cid, cpoem))
    cl = call("/api/customs")
    ok("自背篇目列表回读", any(x.get("id") == cid and x.get("title") == "接口自背测试" and x.get("poem_id") == cpoem
                         for x in cl.get("items", [])), len(cl.get("items", [])))
    cp = call("/api/poem?id=%d" % cpoem)
    ok("自背篇目详情可读", cp.get("poem", {}).get("title") == "接口自背测试" and
       cp.get("poem", {}).get("custom") is True, cp.get("poem", {}).get("title"))
    cb = call("/api/blank?poem_id=%d&count=4" % cpoem)
    ok("自背篇目支持挖空", len(cb.get("positions", [])) == 4, cb.get("positions"))
    cwav, ctype = raw("/api/tts?poem_id=%d" % cpoem)
    ok("自背篇目支持朗读", cwav[:4] == b"RIFF" and len(cwav) > 1000, (ctype, len(cwav)))
    cc = call("/api/check", {"poem_id": cpoem, "mode": "text", "text": content, "seconds": 7})
    ok("自背篇目判分并带达成记录", cc.get("ok") and cc.get("result", {}).get("score") == 100 and
       cc.get("result", {}).get("seconds") == 7 and isinstance(cc.get("new_achievements"), list),
       (cc.get("result", {}).get("score"), cc.get("new_achievements")))
    prof_c = call("/api/profile")
    ok("自背篇目进入我的记录", any(r.get("poem_id") == cpoem for r in prof_c.get("records", [])),
       len(prof_c.get("records", [])))
    ok("我的页返回我添加的诗文", any(x.get("id") == cid and x.get("title") == "接口自背测试"
                              for x in prof_c.get("custom_poems", [])) and prof_c.get("stats", {}).get("custom_count", 0) >= 1,
       len(prof_c.get("custom_poems", [])))
    cs2 = call("/api/custom/save", {"action": "update", "id": cid, "title": "接口自背测试改", "content": content})
    ok("编辑自背篇目", cs2.get("ok") and any(x.get("id") == cid and x.get("title") == "接口自背测试改"
                                     for x in cs2.get("items", [])), cs2.get("error"))
    cd = call("/api/custom/save", {"action": "delete", "id": cid})
    ok("删除自背篇目", cd.get("ok") and cid not in [x.get("id") for x in cd.get("items", [])], cd.get("deleted"))
    b1 = call("/api/custom/save", {"action": "create", "title": "批量删甲", "content": content})
    b2 = call("/api/custom/save", {"action": "create", "title": "批量删乙", "content": content})
    bd = call("/api/custom/save", {"action": "batch_delete", "ids": [b1.get("id"), b2.get("id")]})
    left_ids = [x.get("id") for x in bd.get("items", [])]
    ok("自背篇目批量删除", bd.get("ok") and bd.get("deleted") == 2 and
       b1.get("id") not in left_ids and b2.get("id") not in left_ids, (bd.get("deleted"), left_ids))

    # 小玩法：四种玩法 + 完整对局 + 战绩
    gs = call("/api/games/stats")
    kinds = [k.get("kind") for k in gs.get("kinds", [])]
    ok("小玩法首页 4 种玩法", kinds == ["chain", "feihua", "guess_poem", "guess_author"], kinds)
    gstart = call("/api/game/start", {"kind": "chain"})
    sid = gstart.get("session_id")
    ok("接龙开局 5 题", gstart.get("ok") and sid and len(gstart.get("questions", [])) == 5,
       len(gstart.get("questions", [])))
    last = {}
    for _ in range(5):
        last = call("/api/game/answer", {"session_id": sid, "choice": 0})
        if last.get("finished"):
            break
    ok("接龙 5 题答完出总成绩", last.get("finished") is True and isinstance(last.get("score"), int) and
       last.get("total") == 5, (last.get("finished"), last.get("score")))
    gst2 = call("/api/games/stats")
    ok("小玩法战绩与最佳分回写", gst2.get("total_plays", 0) >= 1 and
       gst2.get("stats", {}).get("chain", {}).get("plays", 0) >= 1 and len(gst2.get("recent", [])) >= 1,
       gst2.get("total_plays"))
    for kind in ("feihua", "guess_poem", "guess_author"):
        gx = call("/api/game/start", {"kind": kind})
        ok("开局玩法 %s" % kind, gx.get("ok") and len(gx.get("questions", [])) == 5, gx.get("error"))
    ok("未选学段时 meta 默认为全部学段", gstart["meta"].get("stage") == "" and gstart["meta"].get("stage_name") == "全部学段",
       gstart["meta"])
    for stage in ("小学", "初中", "高中"):
        for kind in ("chain", "feihua", "guess_poem", "guess_author"):
            gx = call("/api/game/start", {"kind": kind, "stage": stage})
            ok("按学段开局 %s/%s" % (stage, kind), gx.get("ok") and gx["meta"].get("stage") == stage and
               gx["meta"].get("stage_name") == stage and len(gx.get("questions", [])) == 5, gx.get("error"))
    gx_bad = call("/api/game/start", {"kind": "guess_poem", "stage": "大学"})
    ok("非法学段回退为全部学段", gx_bad.get("ok") and gx_bad["meta"].get("stage") == "" and gx_bad["meta"].get("stage_name") == "全部学段",
       gx_bad.get("meta"))
    ach2 = call("/api/achievements")
    ok("完成对局后成就进度更新", ach2.get("earned_count", 0) >= 1 and
       any((x.get("progress") or {}).get("cur", 0) > 0 or x.get("earned") for x in ach2.get("items", []) if x.get("key") == "game_1"),
       ach2.get("earned_count"))

    # OCR：文字图片 + 纯文本文件
    def _png_b64():
        import base64
        import io
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (960, 260), "white")
        dr = ImageDraw.Draw(img)
        font = None
        for fp in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simsun.ttc", r"C:\Windows\Fonts\simhei.ttf"):
            if os.path.exists(fp):
                font = ImageFont.truetype(fp, 48)
                break
        dr.text((40, 80), "床前明月光，疑是地上霜。", fill="black", font=font)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")

    try:
        ocr = call("/api/ocr", {"filename": "smoke.png", "data": _png_b64()})
        ok("OCR 识别图片中的中文", ocr.get("ok") and ("床前" in ocr.get("text", "") or "明月" in ocr.get("text", "")),
           ocr.get("text", "")[:30])
    except Exception as e:  # noqa: BLE001
        ok("OCR 识别图片中的中文", False, str(e)[:80])
    txt_b64 = __import__("base64").b64encode("停车坐爱枫林晚\n霜叶红于二月花".encode("utf-8")).decode("ascii")
    ocr_txt = call("/api/ocr", {"filename": "smoke.txt", "data": txt_b64})
    ok("OCR 通道支持纯文本文件", ocr_txt.get("ok") and "停车坐爱枫林晚" in ocr_txt.get("text", ""),
       ocr_txt.get("text", "")[:30])

    # 音频转写：用 TTS 生成一段语音再上传识别
    if boot.get("asr", {}).get("enabled"):
        try:
            twav, _ = raw("/api/tts?text=" + urllib.parse.quote("床前明月光，疑是地上霜。"))
            tb64 = __import__("base64").b64encode(twav).decode("ascii")
            tr = call("/api/transcribe", {"filename": "smoke.wav", "audio": tb64})
            ok("上传音频转写（TTS 回环）", tr.get("ok") and ("床前" in tr.get("text", "") or "明月" in tr.get("text", ""))
               and tr.get("duration", 0) > 0, (tr.get("text", "")[:20], tr.get("duration")))
        except Exception as e:  # noqa: BLE001
            ok("上传音频转写（TTS 回环）", False, str(e)[:80])
    else:
        ok("上传音频转写（TTS 回环）", True, "语音识别未启用，跳过")

    # 监督接口已移除
    removed_ok = True
    for pth in ("/api/supervise/code", "/api/supervise/report?code=ABC123"):
        try:
            call(pth)
            removed_ok = False
        except urllib.error.HTTPError as e:
            if e.code != 404:
                removed_ok = False
    ok("监督接口已移除（404）", removed_ok)

    # 小程序实时语音：PCM 裸流自动补 WAV 头送语音识别（无有效语音时返回空文本或明确错误）
    pcm_b64 = __import__("base64").b64encode(b"\x00\x00" * 3200).decode("ascii")
    try:
        asr_res = call("/api/asr", {"audio": pcm_b64, "format": "pcm", "rate": 16000})
        pcm_ok = asr_res.get("ok") is True and "text" in asr_res
    except urllib.error.HTTPError as e:
        err_body = json.loads(e.read().decode("utf-8"))
        err = str(err_body.get("error") or "")
        pcm_ok = e.code == 400 and (err == "没有识别到内容" or err.startswith("识别失败"))
        asr_res = err_body
    ok("语音识别接受裸 PCM（自动补 WAV 头）", pcm_ok, asr_res)

    # ---------------- 本轮迭代新增 / 修复回归 ----------------
    expect_dyn = ["先秦", "汉", "魏晋", "南北朝", "唐", "五代", "宋", "元", "明", "清"]
    ok("朝代筛选项已规范化（无 五/其他/东晋 等脏值）", boot["filters"]["dynasties"] == expect_dyn, boot["filters"]["dynasties"])
    r = call("/api/poems?dynasty=%E5%94%90&limit=30")
    ok("按朝代筛选：唐 分页结果全为唐", r["items"] and all(x["dynasty"] == "唐" for x in r["items"]), [(x["title"], x["dynasty"]) for x in r["items"][:3]])
    ids = call("/api/poems?dynasty=%E5%94%90&limit=500&ids_only=1")
    ok("诗库筛选 ids_only 与 total 一致", ids.get("ids") and len(ids["ids"]) == ids["total"] == r["total"], (len(ids.get("ids") or []), ids.get("total"), r["total"]))
    a = call("/api/author?name=%E8%AF%97%E5%8F%8B")
    ok("诗友作者页不再报作者不存在", a.get("user_profile") is True and a.get("author", {}).get("name") == "诗友", a)
    fr = call("/api/friends?offset=0&limit=10")
    demo_posts = [x for x in fr.get("items", []) if x.get("author_type") == "user"]
    ok("动态含多用户与独立诗友号", len(demo_posts) >= 4 and all(x.get("author_id") for x in demo_posts), [(x.get("author"), x.get("author_id")) for x in demo_posts[:3]])
    ok("演示诗友作者页可访问", all(call_as(OPENID, "/api/author?name=" + urllib.parse.quote(x["author"])).get("user_profile") for x in demo_posts[:2]))
    fav = call("/api/favorites/batch", {"poem_ids": [1, 2, 3], "action": "add"})
    ok("批量收藏", fav.get("ok") and set(fav.get("ids", [])) >= {1, 2, 3} and fav.get("changed") == 3, fav)
    fav2 = call("/api/favorites/batch", {"poem_ids": [1, 2], "action": "remove"})
    ok("批量取消收藏", fav2.get("ok") and 1 not in fav2.get("ids", []) and 3 in fav2.get("ids", []) and fav2.get("changed") == 2, fav2)
    pl = call("/api/plans", {"action": "create", "title": "接口冒烟计划甲", "target_count": 3, "deadline": "", "note": "", "poem_ids": [1, 2]})
    pid = pl.get("plan", {}).get("id") or pl.get("id")
    pl2 = call("/api/plans", {"action": "create", "title": "接口冒烟计划乙", "target_count": 2, "deadline": "", "note": ""})
    plans = call("/api/plans")
    ok("可创建多个背诵计划且携带篇目", len(plans.get("items", [])) >= 2 and any(x["title"] == "接口冒烟计划甲" for x in plans["items"]), plans.get("items"))
    addp = call("/api/plans/poems", {"plan_id": pid, "action": "add", "poem_ids": [3]})
    ok("计划添加篇目", addp.get("ok"), addp)
    rm = call("/api/plans/poems", {"plan_id": pid, "action": "remove", "poem_ids": [1]})
    prof = call("/api/profile")
    mine_plan = next((x for x in prof.get("plans", []) if x.get("id") == pid), {})
    ok("计划移除篇目并返回篇目列表", rm.get("ok") and [i["poem_id"] for i in mine_plan.get("poem_items", [])] == [2, 3] and mine_plan.get("plan_mode") == "poems", mine_plan)
    call("/api/quotes", {"text": "接口冒烟名言甲", "author": "测试", "source": "冒烟集"})
    call("/api/quotes", {"text": "接口冒烟名言乙", "author": "测试", "source": "冒烟集"})
    prof = call("/api/profile")
    mq = [q for q in prof.get("my_quotes", []) if q.get("text", "").startswith("接口冒烟名言")]
    ok("个人添加名言出现在我的", len(mq) == 2, prof.get("my_quotes"))
    bd = call("/api/quotes/batch_delete", {"ids": [q["id"] for q in mq]})
    ok("批量删除我的名言", bd.get("ok") and bd.get("count", 0) == 2, bd)
    gs = call("/api/game/start", {"kind": "feihua"})
    q = (gs.get("questions") or [{}])[0]
    ok("飞花令改为文本输入题（不返回选项）", q.get("type") == "text" and q.get("options") == [] and q.get("char") and q.get("hint1") and q.get("hint2"), q)
    ga = call("/api/game/answer", {"session_id": gs.get("session_id"), "text": "接口冒烟不是诗"})
    ok("飞花令文本判分返回参考与出处", ga.get("ok") is True and "correct" in ga and ga.get("reference") and ga.get("explain"), {k: ga.get(k) for k in ("correct", "reference", "reference_source")})
    # 清理本轮计划
    for x in call("/api/plans").get("items", []):
        if x.get("title", "").startswith("接口冒烟计划"):
            call("/api/plans", {"action": "delete", "id": x["id"]})

    asc_all = call("/api/poems?stage=%E5%B0%8F%E5%AD%A6&limit=500")
    desc_all = call("/api/poems?stage=%E5%B0%8F%E5%AD%A6&limit=500&order=desc")
    asc_ids = [x.get("id") for x in asc_all.get("items", [])]
    desc_ids = [x.get("id") for x in desc_all.get("items", [])]
    ok("诗库支持正序/逆序列表切换", len(asc_ids) > 10 and asc_ids == list(reversed(desc_ids)),
       (len(asc_ids), len(desc_ids), asc_ids[:3], desc_ids[:3]))

    print("\n通过 %d，失败 %d" % (len(PASS), len(FAIL)))
    return 0 if not FAIL else 1


def cleanup():
    """测试结束后清掉本次冒烟 openid 的全部痕迹，避免测试动态出现在诗友圈。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db = os.environ.get("SHISONG_DB") or os.path.join(root, "data", "app.db")
    if not os.path.exists(db):
        return
    try:
        con = sqlite3.connect(db)
        for oid in (OPENID, OTHER):
            ids = [r[0] for r in con.execute("SELECT id FROM user_posts WHERE openid=?", (oid,))]
            for i in ids:
                pid = "u%d" % i
                con.execute("DELETE FROM auto_replies WHERE post_id=?", (pid,))
                con.execute("DELETE FROM likes WHERE post_id=?", (pid,))
                con.execute("DELETE FROM replies WHERE post_id=?", (pid,))
            con.execute("DELETE FROM user_posts WHERE openid=?", (oid,))
        con.execute("DELETE FROM auto_replies WHERE post_id LIKE 'u%' AND CAST(substr(post_id,2) AS INTEGER) NOT IN (SELECT id FROM user_posts)")
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for oid in (OPENID, OTHER):
            for table in ("replies", "likes", "favorites", "quote_favorites", "line_favorites", "records",
                          "user_quotes", "profile", "study_plans", "review_plan", "supervise_codes",
                          "custom_poems", "achievements", "game_sessions", "game_records"):
                if table in tables:
                    con.execute("DELETE FROM %s WHERE openid=?" % table, (oid,))
        con.commit()
        con.close()
    except Exception as e:  # noqa: BLE001 - 清理失败不影响测试结果
        print("  (清理冒烟数据失败：%s)" % e)


if __name__ == "__main__":
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)