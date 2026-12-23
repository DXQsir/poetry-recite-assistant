# -*- coding: utf-8 -*-
"""重建诗友圈数据：2026 条动态（古代诗人 + 当代网友原创古诗）。

规则：
1. 总共 2026 条：古代诗人动态 1986 条 + 当代网友原创古诗 40 条；
2. 每位古代诗人至少保留一条动态；
3. 每条动态有 2-10 位不同读者评论，作者本人至少回复其中 1 位（部分回复 2 位）；
4. 当代网友作者的动态标注 author_type=modern，不绑定 authors.json 的古诗人主页。

用法：.venv\\Scripts\\python.exe scripts\\rebuild_friends.py
"""
import collections
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
FRIENDS = os.path.join(DATA, "friends.json")
AUTHORS = os.path.join(DATA, "authors.json")
TARGET_TOTAL = 2026
MODERN_COUNT = 40

MODERN_POEMS = [
    ("山窗听雨", "早春", "一夜轻寒退，推窗见柳芽。\n檐前新雨细，湿了半庭花。"),
    ("山窗听雨", "夏夜", "竹影移窗月满阶，蛙声一阵过溪来。\n蒲扇轻摇茶未冷，风吹荷叶乱成排。"),
    ("江左晚风", "江边", "江声催暮色，帆影入云低。\n独立长堤上，归鸦三两啼。"),
    ("江左晚风", "秋信", "一叶桐阴落，人间已觉秋。\n故人无尺素，鸿雁过南楼。"),
    ("半盏清茶", "读书", "小窗灯火晚，书卷伴茶香。\n读到会心处，抬头月满墙。"),
    ("半盏清茶", "冬晴", "十日阴寒一日晴，晒书庭院喜窗明。\n梅花未放香先到，已有春痕上枝生。"),
    ("南巷旧人", "归途", "暮色沿街起，灯明小店前。\n归人撑伞过，雨落一肩烟。"),
    ("南巷旧人", "桂花", "小巷秋风起，桂花落满肩。\n香随人远去，留我立阶前。"),
    ("纸上青山", "山中", "石径入云深，松风似古琴。\n山僧无一事，扫叶过前林。"),
    ("纸上青山", "晚望", "远岫衔红日，平湖漾晚风。\n渔舟归去缓，摇碎半江红。"),
    ("木樨庭主", "中秋", "小院桂香浮，清光满小楼。\n举杯遥祝处，千里共中秋。"),
    ("木樨庭主", "暮春", "风过蔷薇架，花飞小径深。\n留春留不住，拾取落花簪。"),
    ("长安夜读", "夜读", "万籁俱沉后，孤灯一卷开。\n古人如对面，说到月西来。"),
    ("长安夜读", "雪夜", "夜雪敲窗纸，红炉煮旧茶。\n忽思年少友，应在海之涯。"),
    ("云水闲客", "湖上", "烟波一抹青，白鸟下沙汀。\n小艇无人系，风吹过短亭。"),
    ("云水闲客", "晨起", "推门山气冷，宿雨洗青苔。\n昨夜溪声满，今朝鸟语来。"),
    ("青瓦小院", "夏至", "石榴花照眼，蒲叶扇轻摇。\n午后蝉声里，一枕梦初消。"),
    ("青瓦小院", "秋窗", "一雨凉生袖，梧桐叶报秋。\n小窗闲坐久，灯影上帘钩。"),
    ("临水照花", "荷塘", "风约一池香，红衣映晚妆。\n采莲人不见，月照水中央。"),
    ("临水照花", "春愁", "细雨湿梨花，春深客忆家。\n小楼人独坐，听雨到天涯。"),
    ("石桥听泉", "山居", "结屋青山下，开门见白云。\n松风来枕畔，清梦自纷纷。"),
    ("石桥听泉", "访友", "一带青山远，溪桥过小村。\n柴门犬迎客，茶熟正黄昏。"),
    ("西窗剪烛", "秋池", "残荷听夜雨，冷月照空池。\n欲寄相思字，灯花落砚迟。"),
    ("西窗剪烛", "元宵", "灯火连街市，笙歌入夜风。\n谁家小楼上，人月两朦胧。"),
    ("竹里馆人", "竹", "一庭修竹瘦，四季自青青。\n风过无尘语，萧萧似读经。"),
    ("竹里馆人", "端午", "菖蒲悬小户，角黍带香蒸。\n江上年年水，犹传屈子名。"),
    ("秋水长天", "登高", "危栏独倚晚风秋，万壑千峰一望收。\n落日不知人去处，仍随江水向东流。"),
    ("秋水长天", "海上看月", "海阔月来迟，潮声入酒卮。\n同看今夜月，各有故乡思。"),
    ("闲云野鹤", "雨后", "雨歇山如洗，新蝉鸣树梢。\n儿童追蛱蝶，误入野花坳。"),
    ("闲云野鹤", "山村", "几缕炊烟起，山村近夕阳。\n老牛归缓步，篱落豆花香。"),
    ("人间烟火", "赶集", "晨起趁街市，篮中带露蔬。\n归来逢邻叟，烟雨话田庐。"),
    ("人间烟火", "腊月", "腊月风初紧，人家腌肉香。\n小童扳指算，几日换新裳。"),
    ("墨香居士", "临帖", "晨起临池水，墨香浮小窗。\n一行还未稳，日影过西厢。"),
    ("墨香居士", "岁末", "岁晚灯前坐，翻看旧日诗。\n一年风雨过，都作鬓边丝。"),
    ("听雨轩主", "春夜", "小楼听夜雨，点滴到天明。\n花落知多少，阶前绿渐生。"),
    ("听雨轩主", "山中访梅", "踏雪沿溪去，寒香引路斜。\n不知山远近，忽见一枝花。"),
    ("北城旧巷", "初雪", "初雪落无声，小城灯火明。\n围炉煮新酒，闲话到三更。"),
    ("北城旧巷", "老屋", "木门斑驳久，檐下燕双归。\n院角藤萝绿，年年上旧扉。"),
    ("松间明月", "秋山", "霜染千林赤，云开一径深。\n秋声何处起，尽是故人心。"),
    ("松间明月", "夜渡", "月出江天静，孤舟一叶轻。\n风吹芦荻岸，疑有故人声。"),
]

ANCIENT_POOL = [
    "李白", "杜甫", "王维", "白居易", "刘禹锡", "柳宗元", "韩愈", "孟浩然", "王昌龄",
    "王之涣", "岑参", "高适", "贺知章", "韦应物", "孟郊", "贾岛", "李贺", "李商隐",
    "杜牧", "温庭筠", "韦庄", "李煜", "李璟", "冯延巳", "苏轼", "黄庭坚", "秦观",
    "陆游", "辛弃疾", "李清照", "欧阳修", "王安石", "范仲淹", "晏殊", "贺铸",
    "张孝祥", "岳飞", "文天祥", "周邦彦", "张先", "宋祁", "姜夔", "吴文英",
    "陶渊明", "谢灵运", "谢朓", "鲍照", "江淹", "庾信", "骆宾王", "陈子昂",
    "王勃", "杨炯", "卢照邻", "张九龄", "王翰", "崔颢", "李颀", "刘长卿",
    "顾况", "元稹", "张籍", "王建", "许浑", "赵嘏", "司空图", "罗隐", "皮日休",
    "陆龟蒙", "韦应物", "高启", "唐寅", "于谦", "郑燮", "袁枚", "龚自珍",
    "纳兰性德", "朱彝尊", "陈维崧",
]

MODERN_POOL = [
    "江左客", "山阴旧友", "听雨生", "竹外一枝", "南窗", "半砚", "临川钓叟", "小蓬瀛",
    "青笠", "扫叶僧", "西泠桥畔", "酒边词客", "扶犁人", "藕花深处", "寒山寺钟",
    "洛下书生", "蜀道行人", "梅边吹笛", "湖心亭看雪", "秋灯琐忆", "晚风书签",
    "周末读诗", "海边散步", "桂花酒酿", "北漂小周", "阿蘅", "小满", "清和", "知夏",
    "拾光", "一苇", "南风知我意", "云在青天", "慢半拍", "星河入梦", "山有木兮",
    "青梅煮酒", "春水煎茶", "旧书摊主", "地铁读诗", "夜里看海", "橘子汽水",
    "晚自习下课", "阿柴", "小鹿", "松果", "麦田", "月亮邮差", "今天的风",
    "不想加班", "早睡早起", "周末去看展", "楼下有猫", "巷口花店", "半糖去冰",
]

ANCIENT_COMMENTS = [
    "「{line}」一句，最见性情。",
    "读此作如对故人，不觉移时。",
    "气象不凡，犹有唐音。",
    "此句炼字极稳，佩服。",
    "后生可畏，末句尤有余味。",
    "诗贵真，此作得之矣。",
    "同是天涯，读来未免怅然。",
    "若能再敛一分，便更沉稳。",
    "此中有人，呼之欲出。",
    "有汉魏风骨，不落时蹊。",
    "一字未稳，余皆可诵。",
    "读罢齿颊生香。",
    "不知此句，可是眼前所见？",
    "我亦有此意，被君先说。",
    "何不更作一首，以续此兴？",
    "当浮一大白。",
    "语淡而味长，难得。",
    "起句已自不凡，结句更佳。",
    "此等句子，非亲历者不能道。",
    "愿抄录一过，置之座右。",
]

MODERN_COMMENTS = [
    "打卡第 {n} 天，今天也来读诗。",
    "这一句太有画面感了，已摘抄。",
    "收藏了，睡前再读一遍。",
    "原来古诗里也有这种心情。",
    "被最后一句戳到了。",
    "读了好几遍，越读越喜欢。",
    "写得太好了，能抄在笔记本上吗？",
    "每次心里烦的时候都来读一读。",
    "这一联我总背错，来评论区复习一下。",
    "以前课本上见过，今天才读懂。",
    "读到这里，想起很久没回去的故乡。",
    "评论区果然人才多，学习了。",
    "已转发给同样喜欢古诗的朋友。",
    "这首适合下雨天读。",
    "文字很轻，后劲很大。",
    "读到「{line}」，忽然安静下来了。",
    "画面感太强，像看了一部短片。",
    "同好握手，有空常来交流。",
    "这种淡淡的感觉最难得。",
    "我也是，读到最后一句愣了一会儿。",
]

MODERN_ORIGINAL_COMMENTS = [
    "网友原创能写成这样，服气！",
    "末句很有古人余韵，收藏了。",
    "这首有画面有声音，像在眼前。",
    "自己写的吗？太有才了，已摘抄。",
    "读着读着就慢下来了，真好。",
    "当代人写古诗还能这么自然，难得。",
    "建议多写，蹲一个系列。",
    "这一句反复读了几遍，太喜欢了。",
    "想拿去当今天的睡前诗。",
    "有被治愈到，谢谢分享。",
    "格律先不说，意境是真的到了。",
    "起承转合很完整，学习了。",
]

AUTHOR_REPLY_ANCIENT = [
    "回复{who}：承蒙雅评，某愧不敢当。",
    "回复{who}：知音难得，敬谢。",
    "回复{who}：君言甚合吾意。",
    "回复{who}：偶得此句，聊以自遣，劳君细读。",
    "回复{who}：一字之师，当为君浮一大白。",
    "回复{who}：承蒙垂念，感愧交集。",
    "回复{who}：尘世浮名不足挂齿，得君一评，足慰。",
    "回复{who}：多谢记挂，改日当以新作相酬。",
    "回复{who}：君读得细，此句确曾数易其稿。",
    "回复{who}：诗道漫漫，愿与君共勉。",
]

AUTHOR_REPLY_MODERN = [
    "回复{who}：谢谢喜欢！写的时候刚好也在想这句。",
    "回复{who}：被你看出来了，末句改了三次。",
    "回复{who}：同好握爪，回头也去读你的分享。",
    "回复{who}：多谢指点，我再斟酌一下第二句。",
    "回复{who}：写的就是当时眼前那点景色，见笑了。",
    "回复{who}：你读得真细，那句我自己也最喜欢。",
    "回复{who}：过奖啦，还在慢慢学，会继续写的。",
    "回复{who}：谢谢捧场，下次换一个季节写。",
]


def load(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def dump(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def pick_lines(post):
    line = (post.get("quote") or "").strip()
    if not line:
        text = (post.get("text") or "").strip()
        line = next((x.strip() for x in text.splitlines() if x.strip()), "")
    for sep in ("。", "，", "？", "！", "；"):
        if sep in line:
            first = line.split(sep)[0]
            if 3 <= len(first) <= 12:
                return first
    return line[:10]


def build_replies(post, all_ancient, rnd):
    author = post["author"]
    is_modern = post.get("author_type") == "modern"
    line = pick_lines(post)

    # 2-10 位不同读者
    weights = [8, 14, 16, 14, 12, 10, 8, 6, 5]
    other_n = rnd.choices(range(2, 11), weights=weights)[0]

    existing = []
    seen = set()
    for r in post.get("replies") or []:
        who = (r.get("who") or "").strip()[:16]
        text = (r.get("text") or "").strip()
        if not who or not text or who == author or who in seen:
            continue
        seen.add(who)
        existing.append({"who": who, "text": text, "mine": False})
        if len(existing) >= other_n:
            break

    if is_modern:
        # 当代原创诗：古诗人 + 当代网友一起评论
        n_ancient = max(1, other_n // 3)
        cats = ["ancient"] * n_ancient + ["modern"] * (other_n - n_ancient)
    else:
        # 古代诗人动态：以当代网友评论为主，穿插其他古诗人
        n_ancient = max(1, other_n * 2 // 5)
        cats = ["ancient"] * n_ancient + ["modern"] * (other_n - n_ancient)
    rnd.shuffle(cats)

    def name_for(cat):
        pool = [n for n in (all_ancient if cat == "ancient" else MODERN_POOL)
                if n != author and n not in seen]
        if not pool:
            pool = [n for n in MODERN_POOL if n != author and n not in seen]
        if not pool:
            pool = ["读者%d" % rnd.randint(100, 999)]
        return rnd.choice(pool)

    others = list(existing)
    # 已有评论如果类型不符也无妨，保留原评论者的真实口吻
    while len(others) < other_n:
        cat = cats[len(others) % len(cats)]
        who = name_for(cat)
        seen.add(who)
        if cat == "ancient":
            text = rnd.choice(ANCIENT_COMMENTS).format(line=line)
        else:
            pool = MODERN_COMMENTS + (MODERN_ORIGINAL_COMMENTS if is_modern else [])
            text = rnd.choice(pool).format(line=line, n=rnd.randint(12, 360))
        others.append({"who": who, "text": text, "mine": False})

    # 作者本人回复：每条至少 1 条，读者 >=5 时部分回复 2 条
    author_n = 2 if other_n >= 5 and rnd.random() < 0.45 else 1
    positions = [1] if author_n == 1 else [1, 4]
    replies = []
    pool = AUTHOR_REPLY_MODERN if is_modern else AUTHOR_REPLY_ANCIENT
    used_reply = set()
    for i, c in enumerate(others):
        replies.append(c)
        if (i + 1) in positions:
            tpl = rnd.choice(pool)
            for _ in range(4):
                if tpl not in used_reply:
                    break
                tpl = rnd.choice(pool)
            used_reply.add(tpl)
            replies.append({"who": author, "text": tpl.format(who=c["who"]), "mine": False})
    return replies


def main():
    data = load(FRIENDS, {"posts": []})
    authors = load(AUTHORS, {})
    all_ancient = [n for n in ANCIENT_POOL if n in authors]
    rnd = random.Random(20261216)

    old_posts = [p for p in data.get("posts", []) if p.get("author_type") != "modern"]
    by_author = collections.defaultdict(list)
    for p in old_posts:
        by_author[p["author"]].append(p)
    for rows in by_author.values():
        rows.sort(key=lambda x: str(x.get("id")))

    # 每位古诗人至少留一条，再随机补齐到 1986 条
    keep = []
    rest = []
    for name in sorted(by_author):
        rows = by_author[name]
        keep.append(rows[0])
        rest.extend(rows[1:])
    need_ancient = TARGET_TOTAL - len(MODERN_POEMS)
    assert len(keep) <= need_ancient, "作者数超过动态配额"
    rnd.shuffle(rest)
    keep.extend(rest[: need_ancient - len(keep)])
    ancient_posts = keep

    for p in ancient_posts:
        p["author_type"] = "ancient"
        p["self"] = False
        if p.get("kind") not in ("excerpt", "persona"):
            p["kind"] = "excerpt" if p.get("quote") else "persona"

    modern_posts = []
    for i, (author, title, body) in enumerate(MODERN_POEMS):
        modern_posts.append({
            "id": "m%d" % (1001 + i),
            "author": author,
            "author_type": "modern",
            "dynasty": "当代",
            "era": "当代",
            "poem_id": 0,
            "poem_title": title,
            "quote": "",
            "text": body,
            "likes": rnd.choice([12, 18, 26, 35, 48, 66, 88, 120, 168, 220, 320]),
            "kind": "modern",
            "days_ago": rnd.randint(0, 150),
            "self": False,
            "replies": [],
        })

    all_posts = ancient_posts + modern_posts
    assert len(all_posts) == TARGET_TOTAL, (len(all_posts), TARGET_TOTAL)

    for p in all_posts:
        p["replies"] = build_replies(p, all_ancient, rnd)

    # 打乱，但保证默认第一批里能看到当代网友原创诗
    rnd.shuffle(all_posts)
    modern_slots = [3, 11, 17]
    modern_set = [p for p in all_posts if p.get("author_type") == "modern"][:len(modern_slots)]
    all_posts = [p for p in all_posts if p not in modern_set]
    for slot, p in sorted(zip(modern_slots, modern_set), reverse=True):
        all_posts.insert(min(slot, len(all_posts)), p)

    data = {
        "meta": {"count": len(all_posts), "updated": "2026-12-16", "mock": True},
        "posts": all_posts,
    }
    dump(FRIENDS, data)

    counts = collections.Counter()
    for p in all_posts:
        who_other = {r["who"] for r in p["replies"] if r["who"] != p["author"]}
        author_n = sum(1 for r in p["replies"] if r["who"] == p["author"])
        counts["min_other"] = min(counts.get("min_other", 99), len(who_other))
        counts["max_other"] = max(counts.get("max_other", 0), len(who_other))
        counts["min_author"] = min(counts.get("min_author", 99), author_n)
        counts["max_author"] = max(counts.get("max_author", 0), author_n)
    print("动态 %d 条（古诗人 %d + 当代网友 %d）" % (len(all_posts), len(ancient_posts), len(modern_posts)))
    print("读者人数范围 %d-%d，作者回复范围 %d-%d" %
          (counts["min_other"], counts["max_other"], counts["min_author"], counts["max_author"]))


if __name__ == "__main__":
    main()