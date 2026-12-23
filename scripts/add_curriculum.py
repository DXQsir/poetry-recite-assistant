# -*- coding: utf-8 -*-
"""把统编版小学 / 初中 / 高中必背古诗文补进诗库。

- 诗库中已有的名篇：直接归入对应学段并标记为「精选 / 教材必背」；
- 诗库中缺少的篇目：调用 ERNIE 生成原文与标题、朝代、作者、情感、译文、
  赏析、创作背景、字词解析，写入 data/curriculum_cache.json（断点续跑）；
- 更新 data/poems.json、data/authors.json，并重新统计。

用法：.venv\\Scripts\\python.exe scripts\\add_curriculum.py
"""
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.llm import Ernie

DATA = os.path.join(ROOT, "data")
POEMS = os.path.join(DATA, "poems.json")
AUTHORS = os.path.join(DATA, "authors.json")
CACHE = os.path.join(DATA, "curriculum_cache.json")

SPECS = {
    "小学": """咏鹅|骆宾王
江南|汉乐府
画|王维
悯农（其二）|李绅
古朗月行|李白
风|李峤
春晓|孟浩然
赠汪伦|李白
静夜思|李白
寻隐者不遇|贾岛
池上|白居易
小池|杨万里
梅花|王安石
小儿垂钓|胡令能
登鹳雀楼|王之涣
望庐山瀑布|李白
江雪|柳宗元
夜宿山寺|李白
敕勒歌|北朝民歌
村居|高鼎
咏柳|贺知章
赋得古原草送别|白居易
晓出净慈寺送林子方|杨万里
绝句|杜甫
悯农（其一）|李绅
舟夜书所见|查慎行
所见|袁枚
山行|杜牧
赠刘景文|苏轼
夜书所见|叶绍翁
望天门山|李白
饮湖上初晴后雨|苏轼
望洞庭|刘禹锡
早发白帝城|李白
采莲曲|王昌龄
惠崇春江晚景|苏轼
三衢道中|曾几
忆江南|白居易
元日|王安石
清明|杜牧
九月九日忆山东兄弟|王维
滁州西涧|韦应物
大林寺桃花|白居易
暮江吟|白居易
题西林壁|苏轼
雪梅|卢钺
出塞|王昌龄
凉州词|王翰
夏日绝句|李清照
别董大|高适
嫦娥|李商隐
宿新市徐公店|杨万里
四时田园杂兴（其二十五）|范成大
清平乐·村居|辛弃疾
芙蓉楼送辛渐|王昌龄
塞下曲|卢纶
墨梅|王冕
独坐敬亭山|李白
蜂|罗隐
江畔独步寻花|杜甫
蝉|虞世南
乞巧|林杰
示儿|陆游
题临安邸|林升
己亥杂诗|龚自珍
山居秋暝|王维
枫桥夜泊|张继
长相思|纳兰性德
渔歌子|张志和
观书有感|朱熹
题秋江独钓图|王士祯
四时田园杂兴（其三十一）|范成大
稚子弄冰|杨万里
村晚|雷震
从军行|王昌龄
秋夜将晓出篱门迎凉有感|陆游
闻官军收河南河北|杜甫
游子吟|孟郊
鸟鸣涧|王维
凉州词|王之涣
宿建德江|孟浩然
六月二十七日望湖楼醉书|苏轼
西江月·夜行黄沙道中|辛弃疾
浪淘沙|刘禹锡
江南春|杜牧
书湖阴先生壁|王安石
回乡偶书|贺知章
春日|朱熹
天净沙·秋思|马致远
寒食|韩翃
迢迢牵牛星|佚名
十五夜望月|王建
长歌行|汉乐府
马诗|李贺
石灰吟|于谦
竹石|郑燮
采薇|佚名
送元二使安西|王维
春夜喜雨|杜甫
早春呈水部张十八员外|韩愈
江上渔者|范仲淹
泊船瓜洲|王安石
游园不值|叶绍翁
卜算子·送鲍浩然之浙东|王观
浣溪沙|苏轼
清平乐|黄庭坚
司马光|佚名
守株待兔|韩非
精卫填海|佚名
王戎不取道旁李|刘义庆
囊萤夜读|房玄龄等
铁杵成针|祝穆
自相矛盾|韩非
杨氏之子|刘义庆
伯牙鼓琴|佚名
书戴嵩画牛|苏轼
学弈|孟子
两小儿辩日|列子
古人谈读书|孔子等
少年中国说|梁启超""",
    "初中": """观沧海|曹操
闻王昌龄左迁龙标遥有此寄|李白
次北固山下|王湾
天净沙·秋思|马致远
峨眉山月歌|李白
江南逢李龟年|杜甫
行军九日思长安故园|岑参
夜上受降城闻笛|李益
秋词|刘禹锡
夜雨寄北|李商隐
十一月四日风雨大作|陆游
潼关|谭嗣同
咏雪|刘义庆
陈太丘与友期行|刘义庆
论语十二章|孔子
诫子书|诸葛亮
狼|蒲松龄
穿井得一人|吕不韦
杞人忧天|列子
木兰诗|佚名
孙权劝学|司马光
卖油翁|欧阳修
陋室铭|刘禹锡
爱莲说|周敦颐
河中石兽|纪昀
登幽州台歌|陈子昂
望岳|杜甫
登飞来峰|王安石
游山西村|陆游
己亥杂诗|龚自珍
泊秦淮|杜牧
贾生|李商隐
过松源晨炊漆公店|杨万里
约客|赵师秀
竹里馆|王维
春夜洛城闻笛|李白
逢入京使|岑参
晚春|韩愈
三峡|郦道元
答谢中书书|陶弘景
记承天寺夜游|苏轼
与朱元思书|吴均
野望|王绩
黄鹤楼|崔颢
使至塞上|王维
渡荆门送别|李白
钱塘湖春行|白居易
庭中有奇树|佚名
龟虽寿|曹操
赠从弟|刘桢
梁甫行|曹植
饮酒|陶渊明
春望|杜甫
雁门太守行|李贺
赤壁|杜牧
渔家傲|李清照
浣溪沙|晏殊
采桑子|欧阳修
相见欢|朱敦儒
如梦令|李清照
得道多助失道寡助|孟子
富贵不能淫|孟子
生于忧患死于安乐|孟子
愚公移山|列子
周亚夫军细柳|司马迁
桃花源记|陶渊明
小石潭记|柳宗元
核舟记|魏学洢
北冥有鱼|庄子
庄子与惠子游于濠梁之上|庄子
虽有嘉肴|礼记
大道之行也|礼记
马说|韩愈
关雎|佚名
蒹葭|佚名
式微|佚名
子衿|佚名
送杜少府之任蜀州|王勃
望洞庭湖赠张丞相|孟浩然
题破山寺后禅院|常建
送友人|李白
卜算子·黄州定慧院寓居作|苏轼
卜算子·咏梅|陆游
卖炭翁|白居易
茅屋为秋风所破歌|杜甫
石壕吏|杜甫
岳阳楼记|范仲淹
醉翁亭记|欧阳修
湖心亭看雪|张岱
行路难|李白
酬乐天扬州初逢席上见赠|刘禹锡
水调歌头|苏轼
月夜忆舍弟|杜甫
长沙过贾谊宅|刘长卿
左迁至蓝关示侄孙湘|韩愈
商山早行|温庭筠
无题|李商隐
丑奴儿·书博山道中壁|辛弃疾
行香子|秦观
鱼我所欲也|孟子
唐雎不辱使命|刘向
送东阳马生序|宋濂
曹刿论战|左丘明
邹忌讽齐王纳谏|刘向
出师表|诸葛亮
陈涉世家|司马迁
江城子·密州出猎|苏轼
破阵子·为陈同甫赋壮词以寄之|辛弃疾
满江红|秋瑾
临江仙·夜登小阁忆洛中旧游|陈与义
太常引·建康中秋夜为吕叔潜赋|辛弃疾
浣溪沙|纳兰性德
十五从军征|佚名
白雪歌送武判官归京|岑参
南乡子·登京口北固亭有怀|辛弃疾
过零丁洋|文天祥
山坡羊·潼关怀古|张养浩
山坡羊·骊山怀古|张养浩
朝天子·咏喇叭|王磐""",
    "高中": """静女|佚名
无衣|佚名
离骚|屈原
涉江采芙蓉|佚名
短歌行|曹操
归园田居|陶渊明
拟行路难|鲍照
春江花月夜|张若虚
山居秋暝|王维
蜀道难|李白
梦游天姥吟留别|李白
将进酒|李白
燕歌行|高适
李凭箜篌引|李贺
琵琶行|白居易
锦瑟|李商隐
虞美人|李煜
望海潮|柳永
桂枝香·金陵怀古|王安石
江城子·乙卯正月二十日夜记梦|苏轼
念奴娇·赤壁怀古|苏轼
永遇乐·京口北固亭怀古|辛弃疾
声声慢|李清照
书愤|陆游
临安春雨初霁|陆游
念奴娇·过洞庭|张孝祥
贺新郎·国脉微如缕|刘克庄
菩萨蛮·书江西造口壁|辛弃疾
青玉案·元夕|辛弃疾
鹊桥仙|秦观
扬州慢|姜夔
长亭送别|王实甫
氓|佚名
孔雀东南飞|佚名
登高|杜甫
蜀相|杜甫
客至|杜甫
登快阁|黄庭坚
劝学|荀子
师说|韩愈
赤壁赋|苏轼
登泰山记|姚鼐
谏太宗十思疏|魏征
答司马谏议书|王安石
阿房宫赋|杜牧
六国论|苏洵
子路曾皙冉有公西华侍坐|孔子
齐桓晋文之事|孟子
庖丁解牛|庄子
烛之武退秦师|左丘明
鸿门宴|司马迁
屈原列传|司马迁
过秦论|贾谊
伶官传序|欧阳修
陈情表|李密
项脊轩志|归有光
兰亭集序|王羲之
归去来兮辞|陶渊明
种树郭橐驼传|柳宗元
石钟山记|苏轼
谏逐客书|李斯
与妻书|林觉民
促织|蒲松龄
大学之道|礼记
人皆有不忍人之心|孟子
老子四章|老子
五石之瓠|庄子
兼爱|墨子
苏武传|班固
窦娥冤|关汉卿""",
}

WEN_TITLES = set("""司马光 守株待兔 精卫填海 王戎不取道旁李 囊萤夜读 铁杵成针 自相矛盾
杨氏之子 伯牙鼓琴 书戴嵩画牛 学弈 两小儿辩日 古人谈读书 少年中国说
咏雪 陈太丘与友期行 论语十二章 诫子书 狼 穿井得一人 杞人忧天 孙权劝学 卖油翁
陋室铭 爱莲说 河中石兽 三峡 答谢中书书 记承天寺夜游 与朱元思书 得道多助失道寡助
富贵不能淫 生于忧患死于安乐 愚公移山 周亚夫军细柳 桃花源记 小石潭记 核舟记 北冥有鱼
庄子与惠子游于濠梁之上 虽有嘉肴 大道之行也 马说 岳阳楼记 醉翁亭记 湖心亭看雪 鱼我所欲也
唐雎不辱使命 送东阳马生序 曹刿论战 邹忌讽齐王纳谏 出师表 陈涉世家
劝学 师说 赤壁赋 登泰山记 谏太宗十思疏 答司马谏议书 阿房宫赋 六国论 子路曾皙冉有公西华侍坐
齐桓晋文之事 庖丁解牛 烛之武退秦师 鸿门宴 屈原列传 过秦论 伶官传序 陈情表 项脊轩志
兰亭集序 归去来兮辞 种树郭橐驼传 石钟山记 谏逐客书 与妻书 促织 大学之道 人皆有不忍人之心
老子四章 五石之瓠 兼爱 苏武传 窦娥冤""".split())

CI_TITLES = set("""忆江南 清平乐·村居 长相思 渔歌子 西江月·夜行黄沙道中 卜算子·送鲍浩然之浙东 浣溪沙 清平乐
天净沙·秋思 渔家傲 采桑子 相见欢 如梦令 卜算子·黄州定慧院寓居作 卜算子·咏梅 水调歌头
丑奴儿·书博山道中壁 行香子 江城子·密州出猎 破阵子·为陈同甫赋壮词以寄之 满江红 临江仙·夜登小阁忆洛中旧游
太常引·建康中秋夜为吕叔潜赋 南乡子·登京口北固亭有怀 虞美人 望海潮 桂枝香·金陵怀古
江城子·乙卯正月二十日夜记梦 念奴娇·赤壁怀古 永遇乐·京口北固亭怀古 声声慢 念奴娇·过洞庭
贺新郎·国脉微如缕 菩萨蛮·书江西造口壁 青玉案·元夕 鹊桥仙 扬州慢""".split())
QU_TITLES = set("""天净沙·秋思 山坡羊·潼关怀古 山坡羊·骊山怀古 朝天子·咏喇叭 长亭送别 窦娥冤""".split())

DYN_FIX = {
    "春秋": "先秦", "战国": "先秦", "秦": "先秦", "西周": "先秦",
    "西汉": "汉", "东汉": "汉", "三国": "魏晋", "西晋": "魏晋", "东晋": "魏晋",
    "南北朝": "南北朝", "隋": "隋", "五代十国": "五代", "北宋": "宋", "南宋": "宋",
    "元代": "元", "明代": "明", "清代": "清", "近现代": "清", "近代": "清",
}

SYSTEM = "你是古诗文教材编辑。只输出 JSON，不要 markdown，不要解释。"
LOCK = threading.Lock()


def load(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def norm(s):
    return re.sub(r"[\s《》·（）()：:，,。！？?、\-—_/]", "", s or "")


def genre_of(title):
    if title in WEN_TITLES:
        return "文"
    if title in QU_TITLES or title.startswith("天净沙") or title.startswith("山坡羊") or title.startswith("朝天子"):
        return "曲"
    if title in CI_TITLES or "·" in title and title not in ("四时田园杂兴（其二十五）", "四时田园杂兴（其三十一）"):
        return "词"
    return "诗"


def normalize_dynasty(d, fallback=""):
    d = (d or "").strip().replace("朝", "").replace("代", "")
    d = DYN_FIX.get(d, d) or fallback
    return d or "其他"


def parse_json(text):
    if not text:
        raise ValueError("空响应")
    s = text.strip()
    s = re.sub(r"^```(?:json)?", "", s).strip()
    s = re.sub(r"```$", "", s).strip()
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j <= i:
        i, j = s.find("["), s.rfind("]")
        if i < 0 or j <= i:
            raise ValueError("没有 JSON")
        return {"items": json.loads(s[i:j + 1])}
    return json.loads(s[i:j + 1])


def spec_items():
    out, seen = [], set()
    for stage in ("小学", "初中", "高中"):
        for line in SPECS[stage].strip().splitlines():
            title, author = line.strip().split("|", 1)
            key = (norm(title), norm(author))
            if key in seen:
                continue
            seen.add(key)
            out.append({"stage": stage, "title": title.strip(), "author": author.strip(),
                        "genre": genre_of(title.strip())})
    return out


def find_existing(poems, title, author):
    nt, na = norm(title), norm(author)
    same_author = [p for p in poems if na and (norm(p.get("author")) == na or na in norm(p.get("author")) or norm(p.get("author")) in na)]
    for p in same_author:
        if norm(p.get("title")) == nt:
            return p
    for p in same_author:
        pt = norm(p.get("title"))
        if pt and nt and (pt.startswith(nt) or nt.startswith(pt)) and abs(len(pt) - len(nt)) <= 5:
            return p
    return None


def prompt_for(items):
    rows = []
    for it in items:
        rows.append({
            "stage": it["stage"], "title": it["title"], "author": it["author"],
            "genre": it["genre"],
        })
    return (
        "请补全下列中小学必背古诗文的准确原文和资料。每一条必须严格对应给定篇名、作者、体裁。\n"
        "返回 JSON：{\"items\":[{\"title\":\"\",\"dynasty\":\"\",\"content\":\"\",\"emotion\":\"\","
        "\"translation\":\"\",\"analysis\":\"\",\"background\":\"\",\"notes\":[{\"w\":\"\",\"py\":\"\",\"g\":\"\"}]}]}\n"
        "要求：\n"
        "1. dynasty 用简短规范朝代名（先秦/汉/魏晋/南北朝/唐/五代/宋/元/明/清等）；\n"
        "2. content 是准确原文，保留标点，句子或段落之间用换行 \\n 分隔，不要标题、序号、引号；长篇文言文必须输出完整课文原文；\n"
        "3. emotion 用 2-4 字概括，如 思乡、送别、爱国、边塞、田园、写景、咏物、怀古、哲理、友情、亲情、闺怨、励志、讽喻；\n"
        "4. translation 为忠实现代汉语翻译，诗词 40-120 字，文言文按篇幅完整翻译；\n"
        "5. analysis 为 50-100 字赏析，点出意象、手法、情感，文言文可 80-160 字；\n"
        "6. background 为 40-80 字创作背景，不确定时写“具体创作时间不详”，不得编造年份和事件；\n"
        "7. notes 给 3-5 个难字/重点词，含拼音和释义。\n"
        "篇目：" + json.dumps(rows, ensure_ascii=False)
    )


def ask_batch(ernie, batch, tries=2):
    last = ""
    for attempt in range(tries):
        text, err = ernie.chat(
            [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt_for(batch)}],
            max_tokens=16000, temperature=0.15, timeout=240)
        if err:
            last = err
            time.sleep(2 + attempt * 3)
            continue
        try:
            data = parse_json(text)
            items = data.get("items") if isinstance(data, dict) else data
            got = {}
            for it in items or []:
                title = str(it.get("title") or "").strip()
                if not title:
                    continue
                content = str(it.get("content") or "").strip()
                content = re.sub(r"\r\n?", "\n", content)
                content = re.sub(r"\n{3,}", "\n\n", content).strip()
                if len(content) < 8:
                    continue
                got[norm(title)] = {
                    "title": title,
                    "dynasty": normalize_dynasty(it.get("dynasty")),
                    "content": content,
                    "emotion": (str(it.get("emotion") or "").strip() or "咏怀")[:8],
                    "translation": str(it.get("translation") or "").strip(),
                    "analysis": str(it.get("analysis") or "").strip(),
                    "background": str(it.get("background") or "").strip() or "具体创作时间不详。",
                    "notes": [n for n in (it.get("notes") or []) if isinstance(n, dict) and n.get("w")][:6],
                }
            if got:
                return got, None
            last = "返回为空"
        except Exception as e:
            last = "解析失败：%s" % str(e)[:80]
        time.sleep(1)
    return {}, last


def make_poem(it, data, pid):
    content = data["content"]
    paras = [p.strip() for p in content.split("\n") if p.strip()]
    plain = re.sub(r"\s+", "", "".join(paras))
    lines = [{"text": p, "trans": ""} for p in paras]
    stage = it["stage"]
    title = it["title"]
    genre = it["genre"]
    return {
        "id": pid,
        "title": title,
        "author": it["author"],
        "dynasty": data.get("dynasty") or "其他",
        "stage": stage,
        "genre": genre,
        "emotion": data.get("emotion") or "咏怀",
        "tags": ["教材必背", "精选", stage + "必背"],
        "source": "统编教材必背",
        "famous": False,
        "featured": True,
        "content": content,
        "plain": plain,
        "lines": lines,
        "translation": data.get("translation") or "",
        "notes": data.get("notes") or [],
        "key_lines": [],
        "hard_lines": [],
        "background": data.get("background") or "具体创作时间不详。",
        "analysis": data.get("analysis") or "",
        "summary": "",
        "py_chars": build_py(content),
    }


def build_py(content):
    from pypinyin import Style, pinyin
    res = pinyin(content, style=Style.TONE, heteronym=False)
    out = []
    for ch, item in zip(content, res):
        if "\u4e00" <= ch <= "\u9fa5":
            out.append(item[0] if item else None)
        else:
            out.append(None)
    return out


def main():
    poems = load(POEMS, [])
    authors = load(AUTHORS, {})
    cache = load(CACHE, {})
    items = spec_items()
    plan = []
    used_ids = set()
    for it in items:
        ex = find_existing(poems, it["title"], it["author"])
        if ex and ex["id"] not in used_ids:
            used_ids.add(ex["id"])
            it["existing"] = ex
        else:
            plan.append(it)
    print("教材目录：%d，已有：%d，待新增：%d" % (len(items), len(items) - len(plan), len(plan)))

    # 已有篇目直接归入学段
    for it in items:
        p = it.get("existing")
        if not p:
            continue
        p["stage"] = it["stage"]
        p["featured"] = True
        tags = list(p.get("tags") or [])
        for t in ("教材必背", "精选", it["stage"] + "必背"):
            if t not in tags:
                tags.append(t)
        p["tags"] = tags
        if not p.get("background"):
            p["background"] = "具体创作时间不详。"
        if not p.get("analysis"):
            p["analysis"] = ""
        if not p.get("translation"):
            p["translation"] = ""
        p["stage_order"] = {"小学": 1, "初中": 2, "高中": 3}.get(it["stage"], 9)

    # 待新增：先读取缓存，再分批请求
    todo = [it for it in plan if (it["stage"] + "|" + it["title"] + "|" + it["author"]) not in cache]
    print("待 AI 补全：%d，缓存：%d" % (len(todo), len(cache)))
    if todo:
        ernie = Ernie(ROOT)
        if not ernie.enabled:
            raise RuntimeError("ERNIE 未配置，无法补全新篇目")
        # 文言文单独小批量，避免输出过长被截断
        batches = []
        prose = [it for it in todo if it["genre"] == "文"]
        poems_todo = [it for it in todo if it["genre"] != "文"]
        for i in range(0, len(poems_todo), 8):
            batches.append(poems_todo[i:i + 8])
        for i in range(0, len(prose), 2):
            batches.append(prose[i:i + 2])
        print("批次数：%d" % len(batches), flush=True)
        done = 0

        def work(batch):
            got, err = ask_batch(ernie, batch)
            if len(got) < len(batch):
                for it in batch:
                    if norm(it["title"]) in got:
                        continue
                    one, e1 = ask_batch(ernie, [it], tries=1)
                    if one:
                        got.update(one)
                    else:
                        print("  失败：%s《%s》 %s" % (it["stage"], it["title"], e1), flush=True)
            return batch, got

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(work, b) for b in batches]
            for fut in as_completed(futures):
                batch, got = fut.result()
                with LOCK:
                    for it in batch:
                        val = got.get(norm(it["title"]))
                        if val:
                            val["genre"] = it["genre"]
                            cache[it["stage"] + "|" + it["title"] + "|" + it["author"]] = val
                    done += len(batch)
                    save(CACHE, cache)
                    print("进度 %d/%d，缓存 %d" % (done, len(todo), len(cache)), flush=True)

    next_id = max([p.get("id", 0) for p in poems] + [0]) + 1
    added = 0
    missing = []
    for it in plan:
        key = it["stage"] + "|" + it["title"] + "|" + it["author"]
        val = cache.get(key)
        if not val:
            missing.append("《%s》%s" % (it["title"], it["author"]))
            continue
        p = make_poem(it, val, next_id)
        poems.append(p)
        next_id += 1
        added += 1
        if it["author"] not in authors:
            authors[it["author"]] = {
                "name": it["author"], "dynasty": val.get("dynasty") or "其他",
                "style": "", "bio": "", "works": 0, "sample": [],
            }
    # 更新作者作品数
    works = {}
    for p in poems:
        works[p["author"]] = works.get(p["author"], 0) + 1
    for name, a in authors.items():
        a["works"] = works.get(name, a.get("works", 0))
    # 排序：小学 -> 初中 -> 高中 -> 拓展，保持 id 顺序
    order = {"小学": 1, "初中": 2, "高中": 3, "拓展": 4}
    poems.sort(key=lambda p: (order.get(p.get("stage"), 9), p.get("id", 0)))
    save(POEMS, poems)
    save(AUTHORS, authors)
    from collections import Counter
    print("新增 %d 篇，总篇目 %d" % (added, len(poems)))
    print("学段：", dict(Counter(p.get("stage") for p in poems)))
    print("体裁：", dict(Counter(p.get("genre") for p in poems)))
    if missing:
        print("仍缺：", "、".join(missing))


if __name__ == "__main__":
    main()