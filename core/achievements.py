# -*- coding: utf-8 -*-
"""成就与勋章：按练习记录、打卡、收藏、计划、小玩法和自背篇目自动解锁。"""

DEFS = [
    {"key": "first_step", "name": "初出茅庐", "desc": "完成第一次背诵练习", "icon": "🌱", "group": "练习",
     "hint": "完成 1 次语音、默写或挖空", "cur": lambda m: m["total"], "goal": 1},
    {"key": "practice_10", "name": "小试牛刀", "desc": "累计完成 10 次练习", "icon": "🐣", "group": "练习",
     "hint": "语音、默写、挖空都算", "cur": lambda m: m["total"], "goal": 10},
    {"key": "practice_50", "name": "勤学不辍", "desc": "累计完成 50 次练习", "icon": "📚", "group": "练习",
     "hint": "坚持练习，积少成多", "cur": lambda m: m["total"], "goal": 50},
    {"key": "voice_5", "name": "声情并茂", "desc": "完成 5 次语音背诵", "icon": "🎙️", "group": "练习",
     "hint": "开口朗读并背诵", "cur": lambda m: m["voice_n"], "goal": 5},
    {"key": "text_5", "name": "笔下生花", "desc": "完成 5 次默写", "icon": "✍️", "group": "练习",
     "hint": "凭记忆默写全文", "cur": lambda m: m["text_n"], "goal": 5},
    {"key": "blank_5", "name": "挖空达人", "desc": "完成 5 次挖空填空", "icon": "🧩", "group": "练习",
     "hint": "挖字或挖句都可以", "cur": lambda m: m["blank_n"], "goal": 5},
    {"key": "all_modes", "name": "三项全能", "desc": "语音、默写、挖空三种模式都练过", "icon": "🎯", "group": "练习",
     "hint": "三种模式各完成 1 次", "cur": lambda m: int(m["voice_n"] > 0) + int(m["text_n"] > 0) + int(m["blank_n"] > 0), "goal": 3},
    {"key": "perfect_once", "name": "一字不差", "desc": "任意一次练习拿到 100 分", "icon": "💯", "group": "练习",
     "hint": "争取一次满分", "cur": lambda m: m["max_score"], "goal": 100},
    {"key": "poems_10", "name": "十篇达成", "desc": "练习过 10 篇不同的诗文", "icon": "📖", "group": "练习",
     "hint": "多换几篇练一练", "cur": lambda m: m["distinct_poems"], "goal": 10},
    {"key": "streak_3", "name": "三日之约", "desc": "连续 3 天打卡练习", "icon": "🌙", "group": "坚持",
     "hint": "每天来练一次", "cur": lambda m: m["streak"], "goal": 3},
    {"key": "streak_7", "name": "七日成诗", "desc": "连续 7 天打卡练习", "icon": "🔥", "group": "坚持",
     "hint": "连续一周不中断", "cur": lambda m: m["streak"], "goal": 7},
    {"key": "fav_10", "name": "博采众长", "desc": "收藏诗文、诗句或名言累计 10 条", "icon": "⭐", "group": "收藏",
     "hint": "收藏喜欢的句子和诗文", "cur": lambda m: m["fav_total"], "goal": 10},
    {"key": "plan_1", "name": "目标玩家", "desc": "创建 1 个背诵计划", "icon": "🗺️", "group": "计划",
     "hint": "给自己定个小目标", "cur": lambda m: m["plan_count"], "goal": 1},
    {"key": "plan_done", "name": "计划达成", "desc": "完成 1 个背诵计划", "icon": "✅", "group": "计划",
     "hint": "把计划标记为完成", "cur": lambda m: m["plan_done"], "goal": 1},
    {"key": "custom_1", "name": "自成一卷", "desc": "添加 1 篇自己的背诵篇目", "icon": "📜", "group": "自定义",
     "hint": "粘贴、语音、拍照或上传文件添加", "cur": lambda m: m["custom_count"], "goal": 1},
    {"key": "game_1", "name": "初入诗局", "desc": "完成 1 局小玩法", "icon": "🎲", "group": "玩法",
     "hint": "去「玩法」玩一局", "cur": lambda m: m["games"], "goal": 1},
    {"key": "game_10", "name": "十局老手", "desc": "累计完成 10 局小玩法", "icon": "🏅", "group": "玩法",
     "hint": "多玩几局小游戏", "cur": lambda m: m["games"], "goal": 10},
    {"key": "game_perfect", "name": "满堂彩", "desc": "任意一局小玩法拿满分", "icon": "🎊", "group": "玩法",
     "hint": "一局 5 题全对", "cur": lambda m: m["game_perfect"], "goal": 1},
    {"key": "chain_best", "name": "接龙高手", "desc": "上下句接龙单局答对 4 题及以上", "icon": "🔗", "group": "玩法",
     "hint": "接龙单局至少答对 4 题", "cur": lambda m: m["chain_best"], "goal": 4},
    {"key": "feihua_best", "name": "飞花令主", "desc": "飞花令单局答对 4 题及以上", "icon": "🌸", "group": "玩法",
     "hint": "飞花令单局至少答对 4 题", "cur": lambda m: m["feihua_best"], "goal": 4},
    {"key": "guess_poem_best", "name": "诗文侦探", "desc": "猜古诗文单局答对 4 题及以上", "icon": "🔍", "group": "玩法",
     "hint": "猜篇名单局至少答对 4 题", "cur": lambda m: m["guess_poem_best"], "goal": 4},
    {"key": "guess_author_best", "name": "知音识人", "desc": "猜作者单局答对 4 题及以上", "icon": "🧠", "group": "玩法",
     "hint": "猜作者单局至少答对 4 题", "cur": lambda m: m["guess_author_best"], "goal": 4},
    {"key": "all_games", "name": "四艺全能", "desc": "四种小玩法各完成至少 1 局", "icon": "🎨", "group": "玩法",
     "hint": "接龙、飞花令、猜诗文、猜作者都玩一次", "cur": lambda m: m["game_kinds"], "goal": 4},
]

GROUPS = ["练习", "坚持", "收藏", "计划", "自定义", "玩法"]


def build_items(metrics, earned_map):
    items = []
    for d in DEFS:
        try:
            cur = int(d["cur"](metrics) or 0)
        except Exception:
            cur = 0
        goal = int(d["goal"])
        key = d["key"]
        earned_at = earned_map.get(key)
        items.append({
            "key": key, "name": d["name"], "desc": d["desc"], "icon": d["icon"],
            "group": d["group"], "hint": d["hint"],
            "earned": bool(earned_at), "earned_at": earned_at or "",
            "progress": {"cur": min(cur, goal), "goal": goal, "raw": cur, "percent": min(100, int(cur * 100 / goal)) if goal else 0},
        })
    return items