# -*- coding: utf-8 -*-
"""给诗友圈旧动态补齐网友评论，并打乱顺序，避免列表总是同一批。

只做一次数据整理，不改 app 运行逻辑。
"""
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRIENDS = os.path.join(ROOT, "data", "friends.json")

NAMES = ["江左客", "山阴旧友", "听雨生", "竹外一枝", "南窗", "半砚", "临川钓叟",
         "小蓬瀛", "青笠", "扫叶僧", "西泠桥畔", "酒边词客", "扶犁人", "藕花深处",
         "寒山寺钟", "洛下书生", "蜀道行人", "梅边吹笛", "湖心亭看雪", "秋灯琐忆"]
COMMENTS = [
    "此句读来齿颊生香。",
    "有唐人余韵，收下了。",
    "昨夜也读到这一首，忽然想家。",
    "字面平常，背后却有一层凉意。",
    "若在舟中读此，怕是要忘了靠岸。",
    "好句。只是如今能静心读诗的人少了。",
    "这一联最见性情。",
    "我更喜欢前半句，干净。",
    "抄在小笺上，正好配窗外的雨。",
    "读到这里，想起旧年同游的人。",
    "气象不小，难得。",
    "有点意思，愿闻其详。",
    "诗不必句句求解，这一句就很好。",
    "今日课童，正好拿它作例。",
    "末尾一转，余味就出来了。",
    "这样的句子，年轻时读不懂。",
    "收了。改日也写一首和它。",
    "看似随手，其实炼字很稳。",
    "读诗如对故人，不必多言。",
    "我倒觉得稍嫌熟滑，但仍是好句。",
]


def main():
    with open(FRIENDS, "r", encoding="utf-8") as f:
        data = json.load(f)
    posts = data.get("posts", [])
    backup = FRIENDS + ".bak"
    if not os.path.exists(backup):
        with open(backup, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    rnd = random.Random(20261215)
    filled = 0
    for p in posts:
        reps = p.get("replies") or []
        if not reps:
            n = rnd.randint(1, 3)
            names = rnd.sample(NAMES, n)
            reps = [{"who": names[i], "text": rnd.choice(COMMENTS), "mine": False} for i in range(n)]
            p["replies"] = reps
            filled += 1
        if not p.get("likes"):
            p["likes"] = rnd.randint(3, 260)
    rnd.shuffle(posts)
    with open(FRIENDS, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print("旧动态补评论：%d 条，总计 %d 条" % (filled, len(posts)))


if __name__ == "__main__":
    main()