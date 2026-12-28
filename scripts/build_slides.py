# -*- coding: utf-8 -*-
"""生成 02-答辩演示.pptx（16:9，21 页，含运行截图）"""
import os
import json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = r"D:\毕设-背诵助手"
OUT = os.path.join(ROOT, "release", "诗诵小检-结题材料-20261228")
SHOTS = os.path.join(ROOT, "runtime", "portable_build", "诗诵小检-完整交付包", "运行截图")
os.makedirs(OUT, exist_ok=True)

PURPLE = RGBColor(0x5B, 0x2E, 0x91)
PINK = RGBColor(0xFF, 0x4F, 0x8B)
INK = RGBColor(0x2B, 0x2B, 0x36)
GREY = RGBColor(0x6B, 0x6B, 0x7A)
LIGHT = RGBColor(0xF7, 0xF4, 0xFF)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "微软雅黑"

m = json.load(open(os.path.join(ROOT, "data", "metrics.json"), encoding="utf-8"))
ds = m["dataset"]

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def sl():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = LIGHT; bg.line.fill.background()
    return s


def txbox(s, x, y, w, h, text, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, line=1.25):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line
        r = p.add_run(); r.text = ln
        r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = FONT
    return tb


def header(s, title, kicker=None):
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.16))
    bar.fill.solid(); bar.fill.fore_color.rgb = PURPLE; bar.line.fill.background()
    bar2 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(0.16), Inches(2.6), Inches(0.06))
    bar2.fill.solid(); bar2.fill.fore_color.rgb = PINK; bar2.line.fill.background()
    if kicker:
        txbox(s, 0.8, 0.45, 10, 0.4, kicker, 12, False, PINK)
    txbox(s, 0.8, 0.78, 11.6, 0.8, title, 30, True, PURPLE)


def card(s, x, y, w, h, title, lines, tsize=15, lsize=13, accent=PURPLE):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid(); box.fill.fore_color.rgb = CARD
    box.line.color.rgb = RGBColor(0xE4, 0xDD, 0xF7); box.line.width = Pt(1)
    box.adjustments[0] = 0.06
    strip = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.06), Inches(h))
    strip.fill.solid(); strip.fill.fore_color.rgb = accent; strip.line.fill.background()
    txbox(s, x + 0.28, y + 0.2, w - 0.5, 0.4, title, tsize, True, accent)
    txbox(s, x + 0.28, y + 0.62, w - 0.5, h - 0.8, lines, lsize, False, INK, line=1.35)


def kpi(s, x, y, w, number, label):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(1.35))
    box.fill.solid(); box.fill.fore_color.rgb = WHITE
    box.line.color.rgb = RGBColor(0xE4, 0xDD, 0xF7); box.line.width = Pt(1)
    txbox(s, x + 0.2, y + 0.16, w - 0.4, 0.6, number, 30, True, PINK, PP_ALIGN.CENTER)
    txbox(s, x + 0.2, y + 0.82, w - 0.4, 0.4, label, 12, False, GREY, PP_ALIGN.CENTER)


def bullets(s, x, y, w, h, items, size=16, gap=0.06):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10); p.line_spacing = 1.3
        r = p.add_run(); r.text = "· " + it
        r.font.size = Pt(size); r.font.color.rgb = INK; r.font.name = FONT
    return tb


def table(s, x, y, w, rows, col_w, size=12, header_row=True):
    n = len(rows); c = len(rows[0])
    shape = s.shapes.add_table(n, c, Inches(x), Inches(y), Inches(w), Inches(0.42 * n))
    t = shape.table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = t.cell(i, j)
            cell.text = str(v)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.1); cell.margin_right = Inches(0.06)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            for r in p.runs:
                r.font.size = Pt(size); r.font.name = FONT
                r.font.bold = (i == 0 and header_row)
                r.font.color.rgb = WHITE if (i == 0 and header_row) else INK
            cell.fill.solid()
            cell.fill.fore_color.rgb = PURPLE if (i == 0 and header_row) else (WHITE if i % 2 else RGBColor(0xFB, 0xF8, 0xFF))
    return t


def pic(s, path, x, y, w=None, h=None):
    if not os.path.exists(path):
        return
    if h:
        s.shapes.add_picture(path, Inches(x), Inches(y), height=Inches(h))
    else:
        s.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))


W_MP = os.path.join(SHOTS, "小程序端")
W_WEB = os.path.join(SHOTS, "网页端")

# 1 封面
s = sl()
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(4.2))
bg.fill.solid(); bg.fill.fore_color.rgb = PURPLE; bg.line.fill.background()
txbox(s, 0.9, 1.15, 11.5, 0.5, "毕业设计（论文）答辩", 16, False, RGBColor(0xE7, 0xDC, 0xFF))
txbox(s, 0.9, 1.75, 11.5, 1.1, "诗诵小检", 54, True, WHITE)
txbox(s, 0.9, 2.85, 11.5, 0.9, "古诗文背诵检查与问答助手", 26, False, RGBColor(0xFF, 0xD7, 0xE6))
txbox(s, 0.9, 3.55, 11.5, 0.5, "基于离线语音识别与加权对齐评分的双端系统", 15, False, RGBColor(0xE7, 0xDC, 0xFF))
txbox(s, 0.9, 4.7, 6.4, 1.6, "答辩人：邓显青（组长）\n学　　号：16127240205\n班　　级：24 人工智能 2 班\n指导教师：刘艳飞", 14, False, INK, line=1.45)
txbox(s, 8.4, 4.9, 4.2, 0.6, "2026 年 12 月", 16, True, PINK, PP_ALIGN.RIGHT)
txbox(s, 0.9, 6.6, 11.5, 0.5, "微信小程序（主交付）  ·  网页端（课堂演示 / 技术备选）  ·  全链路离线", 13, False, GREY)

# 2 目录
s = sl(); header(s, "汇报提纲", "CONTENTS")
items = [("01", "问题背景与目标"), ("02", "系统架构与技术选型"), ("03", "数据集建设"),
         ("04", "核心算法"), ("05", "双端实现与工程难点"), ("06", "测试、指标与交付")]
for i, (no, name) in enumerate(items):
    x = 0.9 + (i % 2) * 6.0
    y = 2.0 + (i // 2) * 1.6
    txbox(s, x, y, 1.0, 0.6, no, 26, True, RGBColor(0xD9, 0xCF, 0xF2))
    txbox(s, x + 1.1, y + 0.05, 4.6, 0.6, name, 20, True, INK)

# 3 背景
s = sl(); header(s, "背诵检查的三道坎", "01 问题背景")
card(s, 0.9, 2.0, 3.7, 2.5, "听不过来", "一个班 40+ 人，教师逐一听背，\n一节课只能覆盖少数学生；\n课后自测又缺少客观标准。")
card(s, 4.85, 2.0, 3.7, 2.5, "说不具体", "口头反馈多为「不熟」「漏了两句」，\n学生无法定位到第几句第几个字，\n改错靠猜。", accent=PINK)
card(s, 8.8, 2.0, 3.7, 2.5, "用不起来", "现成背诗 App 多为云端识别，\n教室网络差、额度用尽即失效，\n手机端还要装环境。")
txbox(s, 0.9, 5.0, 11.6, 0.5, "目标：把「听背 → 定位错误 → 给建议」这条链路做成可离线、可零安装、双端一致的完整系统", 16, True, PINK)

# 4 目标与交付形态
s = sl(); header(s, "交付形态与目标", "01 目标")
card(s, 0.9, 1.95, 5.5, 2.2, "微信小程序（主交付）", "竖屏适龄界面，手机随时背、随时录\n5 个 tab：背诵 / 诗库 / 问答 / 动态 / 我的\n真机录音 → 本机识别 → 逐字标记")
card(s, 6.7, 1.95, 5.5, 2.2, "网页端（演示与技术备选）", "浏览器打开即用，适合课堂投屏\n宽屏布局，与小程序共用同一后端与算法\n断网也能判分、朗读", accent=PINK)
card(s, 0.9, 4.35, 11.3, 2.0, "三条硬约束", "① 离线可用：识别与朗读都在本机 CPU 跑，不调付费接口、不需要密钥\n② 零安装：解压即用，内置运行时与模型\n③ 局域网可部署：一台笔记本当服务器，教室内多台手机同时访问")

# 5 架构
s = sl(); header(s, "四层架构：两端只做界面，逻辑全在服务端", "02 系统架构")
layers = [("表现层", "网页端 web/（原生 HTML/CSS/JS）　|　小程序 miniprogram/（WXML/WXSS/JS）", PURPLE),
          ("接口层", "app.py：47 个 /api 路由（判分 / 语音 / 诗库 / 问答 / 社区 / 个人数据 / 运维）", RGBColor(0x7A, 0x4B, 0xB8)),
          ("算法层", "core/：对齐评分 · 拼音容错 · 难字判定 · 检索问答 · 离线 ASR / TTS · OCR · TCP 桥接", PINK),
          ("数据层", "诗库 JSON（3340 篇）+ SQLite 业务库（16 张表：收藏 / 记录 / 计划 / 动态 / 成就 / 对局）", RGBColor(0xFF, 0x8A, 0xB0))]
for i, (name, desc, color) in enumerate(layers):
    y = 1.95 + i * 1.18
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(y), Inches(11.5), Inches(1.0))
    box.fill.solid(); box.fill.fore_color.rgb = WHITE
    box.line.color.rgb = color; box.line.width = Pt(1.25)
    txbox(s, 1.15, y + 0.26, 1.8, 0.5, name, 16, True, color)
    txbox(s, 3.0, y + 0.2, 9.2, 0.7, desc, 12.5, False, INK, line=1.25)
txbox(s, 0.9, 6.75, 11.5, 0.4, "两端不各自实现业务逻辑：判分、检索、语音换算统一调用同一套接口，保证手机与电脑结果一致", 12, False, GREY)

# 6 选型
s = sl(); header(s, "技术选型：三处主动偏差，都为了「解压即用」", "02 选型")
table(s, 0.9, 1.95, 11.5,
      [["任务书方案", "实际选型", "理由"],
       ["FastAPI + 依赖", "Python 标准库 HTTP 服务 + 自研路由", "交付要求零安装，避免把依赖复杂度转嫁给教师；单机几十并发足够"],
       ["百度 ASR + 插件", "sherpa-onnx 1.11.5 + Paraformer-zh-small int8 离线", "教室网络不稳、额度用尽即不可用；离线后断网仍可背诵"],
       ["SQLite 六表", "诗库 JSON + SQLite 16 表", "只读大数据放 JSON 便于版本管理，用户数据入库保证一致性"]],
      [3.0, 4.1, 4.4], size=11.5)
txbox(s, 0.9, 4.6, 11.5, 1.6, "代价与应对：\n· 标准库路由需自己实现参数解析与异常处理 → 统一封装，47 个路由共享同一套校验\n· 离线模型首次加载约 4 秒 → 启动时后台预加载，首屏不阻塞\n· 朗读改为离线合成 → 0.1–0.2 倍实时，整首《静夜思》约 0.8 秒", 13, False, INK, line=1.5)

# 7 数据规模
s = sl(); header(s, "数据规模：教材必背全覆盖 + 拓展名篇", "03 数据集")
kpi(s, 0.9, 1.9, 2.6, str(ds["poems"]), "古诗文篇")
kpi(s, 3.7, 1.9, 2.6, str(ds["authors"]), "作者小传")
kpi(s, 6.5, 1.9, 2.6, str(ds["quotes"]), "名言警句")
kpi(s, 9.3, 1.9, 2.6, str(ds["posts"]), "静态动态")
txbox(s, 0.9, 3.55, 11.4, 1.2, "小学 120 · 初中 117 · 高中 69（必背 306 篇）+ 拓展名篇 %d 篇；" % ds["stages"]["拓展"], 15, False, INK)
txbox(s, 0.9, 3.95, 11.4, 1.2, "「精选古诗文」%d 篇，共 %s 字；每篇均含逐字注音、译文、创作背景、赏析与重点 / 难点 / 易错点标注" % (ds["featured"], format(ds["chars"], ",")), 15, False, INK)
table(s, 0.9, 4.9, 11.4,
      [["清洗环节", "处理量", "结果"],
       ["重复篇目合并", "54 组重复 / 多出 56 条", "3396 → %d 篇，保留字段更全的一篇" % ds["poems"]],
       ["缺字与非 BMP 汉字", "53 字替换并补读音", "按 Unicode 码点渲染，注音不再错位"],
       ["校勘夹注 / 括号提示", "97 篇正文 + 80 条名言", "校验 0 残留"]],
      [3.6, 4.2, 3.6], size=11.5)

# 8 三份数据集
s = sl(); header(s, "任务书要求的三份数据集", "03 数据集")
card(s, 0.9, 1.95, 3.6, 3.6, "古诗文数据集", "%d 篇 / %d 位作者\n字段：标题、作者、朝代、体裁、\n情感、学段、原文、分句、\n重点句、译文、创作背景、\n逐字注音、赏析" % (ds["poems"], ds["authors"]), lsize=11.5)
card(s, 4.75, 1.95, 3.6, 3.6, "错误样本集", "560 条（四类各 140）\n字段：篇目、标准原文、错误文本、\n错误类型、错误位置、描述\n生成：脚本扰动 + 固定随机种子\n可完整复现", accent=PINK, lsize=11.5)
card(s, 8.6, 1.95, 3.6, 3.6, "问答对话集", "500 条（五类各 100）\n字段：篇目、问题、标准答案、\n溯源原文片段\n答案取自诗库字段，\n不生成虚构内容", lsize=11.5)
txbox(s, 0.9, 5.85, 11.4, 0.8, "另有：名言 2929 条、静态动态 2026 条、常用字表 3500 字（难字判定）；用户数据写入 SQLite 16 张表", 13, False, GREY)

# 9 算法1
s = sl(); header(s, "核心算法①：对齐 → 四类错误 → 逐字定位", "04 算法")
steps = [("1 预处理", "去空白 / 标点归一\n繁简与异体归一"),
         ("2 对齐", "Damerau-Levenshtein\n替换 / 删除 / 插入 / 换位"),
         ("3 分类", "错字·红 漏字·黄\n多字·蓝 换序·橙"),
         ("4 落位", "映射到句与字\n关联重点 / 难点 / 易错")]
for i, (t, d) in enumerate(steps):
    x = 0.9 + i * 3.0
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.0), Inches(2.6), Inches(2.3))
    box.fill.solid(); box.fill.fore_color.rgb = WHITE
    box.line.color.rgb = RGBColor(0xE4, 0xDD, 0xF7); box.line.width = Pt(1)
    txbox(s, x + 0.22, 2.25, 2.2, 0.5, t, 16, True, PURPLE)
    txbox(s, x + 0.22, 2.85, 2.2, 1.2, d, 11.5, False, INK, line=1.4)
card(s, 0.9, 4.75, 11.4, 1.9, "为什么用 Damerau 而不是普通编辑距离",
     "普通 Levenshtein 把「两个相邻字颠倒」看成两次替换，会报成两个错字；Damerau 增加「相邻换位」这一种操作，\n"
     "可正确识别换序，避免同一处错误被拆成两条。回溯时优先保留「同位置单点操作」，防止一次错字被拆成「删+插」。", lsize=12)

# 10 算法2
s = sl(); header(s, "核心算法②：加权评分与三段式评语", "04 算法")
table(s, 0.9, 1.95, 7.0,
      [["字类型", "权重", "教学含义"],
       ["普通字", "1.0", "读对即可"],
       ["难点字", "2.0", "生僻、易读错"],
       ["易错点", "3.0", "学生高频写错 / 背错"],
       ["既难又易错", "4.0", "最该盯住的字"]],
      [2.0, 1.4, 3.6], size=12)
txbox(s, 0.9, 4.4, 7.0, 1.1, "得分 = Σ(权重 × 正确) / Σ权重 × 100\n再与用时做 10% 小权重融合 → 0–100 综合分", 14, True, PINK, line=1.45)
card(s, 8.3, 1.95, 4.1, 3.5, "三段式评语", "① 鼓励语按分数档位\n　 ≥95 出口成章\n　 ≥85 渐入佳境\n② 错误点总结（类型 + 前 3 个位置）\n③ 改进建议按主导错误匹配", lsize=12)
txbox(s, 0.9, 5.75, 11.4, 0.9, "分组通过率：重点 / 难点 / 易错点分别统计对错，让「差在哪」可解释，而不是只给一个分数", 13, False, GREY)

# 11 离线语音
s = sl(); header(s, "全链路离线：识别与朗读都不出本机", "04 算法")
card(s, 0.9, 1.95, 5.5, 2.9, "语音识别 ASR",
     "sherpa-onnx 1.11.5（win-x64 动态库）\n+ Paraformer-zh-small int8\n16kHz 单声道，5 秒音频 0.1–0.2 秒\n首次加载约 4 秒（启动后台预加载）", lsize=12)
card(s, 6.6, 1.95, 5.5, 2.9, "语音合成 TTS",
     "Matcha-TTS 中文女声（icefall zh-baker）\n+ Vocos 22kHz 声码器\n22.05kHz 单声道 wav\n整首《静夜思》约 0.8 秒，按文本哈希缓存", accent=PINK, lsize=12)
txbox(s, 0.9, 5.05, 11.4, 1.5, "两条录音路径，同一个接口：\n· 真机：16k PCM 按帧上传 /api/asr，边说边出字，暂停即冻结计时\n· 开发者工具模拟器不回调录音帧 → 自动改录 mp3 整段上传 /api/transcribe\n· 不依赖微信同声传译插件，无需插件授权，真机与模拟器都可用", 13, False, INK, line=1.5)

# 12 网页端
s = sl(); header(s, "网页端：背诵 / 挖空 / 默写三态一体", "05 双端实现")
pic(s, os.path.join(W_WEB, "01-背诵页.png"), 1.2, 1.8, h=4.55)
pic(s, os.path.join(W_WEB, "02-语音背诵结果.png"), 8.2, 1.8, h=4.55)
txbox(s, 0.9, 6.55, 11.5, 0.6, "左：背诵页（名言轮播 + 原文分级展示）　右：语音背诵结果（加权得分 + 分组通过 + 逐字标记）", 12, False, GREY)

# 13 小程序端
s = sl(); header(s, "小程序端：手机竖屏，功能与网页端一致", "05 双端实现")
pic(s, os.path.join(W_MP, "01-背诵页.png"), 3.3, 1.7, w=2.0)
pic(s, os.path.join(W_MP, "03-诗库.png"), 5.6, 1.7, w=2.0)
pic(s, os.path.join(W_MP, "06-动态.png"), 7.9, 1.7, w=2.0)
txbox(s, 0.9, 6.55, 11.5, 0.6, "5 个 tab：背诵 / 诗库 / 问答 / 动态 / 我的；诗库支持多维筛选与批量操作，动态支持点赞回复", 12, False, GREY)

# 14 局域网
s = sl(); header(s, "工程难点①：微信不让访问局域网 HTTP", "05 工程难点")
txbox(s, 0.9, 1.75, 11.4, 1.1, "wx.request 必须 HTTPS + 已备案域名白名单，http://192.168.x.x:8000 会被直接拦截 —— 而课堂上只能跑局域网。", 14, True, PINK)
steps = [("① 地址自动同步", "后端每 8 秒探测网络，重写小程序 BASE_URL / BASE_URLS\n换 Wi-Fi 后手机不会再连旧 IP"),
         ("② TCP 直连兜底", "请求失败改走同 IP 的 8848 端口（wx.createTCPSocket 长连接，后端 tcp_bridge 转发）\n不依赖域名白名单、不需要调试模式"),
         ("③ 可视化自救", "错误页显示当前地址与网络，页面内「设置服务地址」直接改\n拒绝保存 127.0.0.1 这类回环地址")]
for i, (t, d) in enumerate(steps):
    y = 3.0 + i * 1.25
    txbox(s, 0.9, y, 3.2, 0.5, t, 15, True, PURPLE)
    txbox(s, 4.2, y - 0.05, 8.2, 1.0, d, 12, False, INK, line=1.35)

# 15 卡顿优化
s = sl(); header(s, "工程难点②：真机卡顿的四项定点优化", "05 工程难点")
table(s, 0.9, 1.95, 11.5,
      [["卡顿场景", "根因", "优化"],
       ["触摸 / 滑动掉帧", "每次轻触都初始化 Canvas，shadowBlur 重绘", "复用离屏画布、去掉 shadowBlur、限制帧率"],
       ["背诵页滚动发涩", "backdrop-filter 毛玻璃在手机 GPU 上合成代价高", "移除毛玻璃，改半透明纯色"],
       ["添加自背 / 开诗签卡顿", "多次 setData 触发渲染层通信", "合并为一次 setData，局部更新"],
       ["首屏白屏 1 秒+", "等接口全返回才渲染", "bootstrap 本地缓存秒开 + 后台刷新；诗签按天缓存"]],
      [3.2, 4.4, 3.9], size=11.5)
txbox(s, 0.9, 5.15, 11.4, 1.3, "结果：添加自背篇目、打开每日诗签、打开自选朗读 / 自选隐藏等操作不再明显掉帧；\n"
                                "优化后重新走了一遍真机回归（背诵 / 朗读 / 挖空 / 动态 / 我的），未引入功能回退。", 13, False, INK, line=1.5)

# 16 测试
s = sl(); header(s, "五层测试，全部脚本化可复现", "06 测试")
kpi(s, 0.9, 1.9, 2.6, "146", "单元测试")
kpi(s, 3.7, 1.9, 2.6, "176", "接口冒烟")
kpi(s, 6.5, 1.9, 2.6, "141", "小程序页面模拟")
kpi(s, 9.3, 1.9, 2.6, "0", "网页端控制台错误")
table(s, 0.9, 3.55, 11.4,
      [["层级", "覆盖内容", "结果"],
       ["单元测试", "对齐、评分、拼音容错、难字判定、字段校验", "146 / 146"],
       ["接口冒烟", "47 个路由的正常与异常入参", "176 / 176"],
       ["小程序页面模拟", "列表、筛选、计数、计时状态机、批量操作", "141 / 141"],
       ["网页端自动化", "背诵 / 默写 / 挖空 / 朗读自选 / 问答 / 动态 / 计划", "全流程通过，0 错误"],
       ["数据与网络", "字段一致性校验、TCP 直连桥接", "0 错误 / 通过"]],
      [3.0, 6.4, 2.0], size=11.5)

# 17 指标
s = sl(); header(s, "指标结果：两项门槛都远超要求", "06 指标")
table(s, 0.9, 1.95, 7.2,
      [["错误类型", "精确率", "召回率", "F1"],
       ["错字 wrong", "%.4f" % m["detail"]["wrong"]["precision"], "%.4f" % m["detail"]["wrong"]["recall"], "%.4f" % m["detail"]["wrong"]["f1"]],
       ["漏字 missing", "%.4f" % m["detail"]["missing"]["precision"], "%.4f" % m["detail"]["missing"]["recall"], "%.4f" % m["detail"]["missing"]["f1"]],
       ["多字 extra", "%.4f" % m["detail"]["extra"]["precision"], "%.4f" % m["detail"]["extra"]["recall"], "%.4f" % m["detail"]["extra"]["f1"]],
       ["换序 disorder", "—", "%.4f" % m["detail"]["reorder"]["recall"], "—"],
       ["宏平均", "—", "—", "%.4f" % m["macro_f1"]]],
      [2.4, 1.6, 1.6, 1.6], size=11.5)
txbox(s, 0.9, 4.75, 7.2, 0.9, "%d 条扰动样本；原文一致性 %.4f" % (m["samples"], m["original_exact"]), 12, False, GREY)
card(s, 8.4, 1.95, 4.0, 1.55, "问答准确率", "%.4f（%d 条，门槛 0.80）" % (m["qa_accuracy"], m["qa_total"]), lsize=12)
card(s, 8.4, 3.65, 4.0, 1.55, "语音同音容错", "通过率 %.4f（%d 段）\n误放行 %.2f%%（改进项）" % (m["voice"]["pass_rate"], m["voice"]["samples"], m["voice"]["false_accept"] * 100), accent=PINK, lsize=12)

# 18 交付
s = sl(); header(s, "交付物：一个包能跑，一套材料能交", "06 交付")
table(s, 0.9, 1.95, 11.4,
      [["类别", "内容", "说明"],
       ["可运行包", "诗诵小检-完整交付包.zip（285.9 MB / 645 文件）", "内置便携 Python、离线模型、ffmpeg，解压双击 启动.bat"],
       ["源码", "app.py、core/、web/、miniprogram/、scripts/", "含构建、校验、测试、打包脚本"],
       ["数据", "诗库 / 作者 / 名言 / 动态 + 错误样本集 560 + 问答集 500", "不含任何密钥；校验 0 错误"],
       ["离线模型", "Paraformer-zh-small、Matcha-TTS + Vocos、sherpa-onnx、ffmpeg", "约 320 MB，随包提供"],
       ["文档", "毕设报告、数据集说明、测试与指标报告、部署说明、提交清单", "见结题材料包"],
       ["演示材料", "答辩 PPT、答辩讲稿、运行截图 21 张", "小程序 7 张 / 网页 14 张"]],
      [2.4, 6.4, 2.6], size=11)

# 19 分工
s = sl(); header(s, "分工与贡献", "06 交付")
card(s, 0.9, 1.95, 3.6, 2.45, "邓显青 · 组长 / 算法 · 55%", "四类错误对齐、评分、离线语音\n诗库扩至 3340 篇、后端与界面重做\n性能优化、测试、全部结题材料\nGit 版本管理与交付打包", accent=PINK, lsize=11)
card(s, 4.75, 1.95, 3.6, 2.45, "唐家燚 · 应用工程师 · 25%", "小程序页面与交互开发\n双端联调、边界测试\n测试记录与演示素材整理\n后期配合字段核对与复测", lsize=11)
card(s, 8.6, 1.95, 3.6, 2.45, "黎子圯 · 数据工程师 · 20%", "诗库初版采集（数百篇）\n字段整理与校验辅助\n数据集说明初稿\n后期配合数据核对", lsize=11)
txbox(s, 0.9, 5.5, 11.4, 0.8, "前两周按角色并行推进；第 3 周起因诗库与两端需整体重做，由组长统筹接手，组员配合核对与测试", 13, False, GREY)

# 20 不足
s = sl(); header(s, "不足与改进", "06 反思")
table(s, 0.9, 1.95, 11.4,
      [["问题", "现状", "改进方向"],
       ["语音容错偏宽松", "非同音错字误放行 3.0%", "形近 + 同音联合判定，维护易混字对表"],
       ["原文一致性", "97.62%", "逐条校正异体字与教材读音"],
       ["连续多字错误", "位置提示偏起点", "对长删除做二次切分"],
       ["多用户数据", "单机 SQLite", "并发写入隔离与自动备份"],
       ["版本发布", "体验版受 HTTPS 域名限制", "完成域名备案与合法域名配置"]],
      [3.4, 4.0, 4.0], size=11.5)
txbox(s, 0.9, 5.35, 11.4, 1.0, "下一步：按教材版本区分读音与篇目 → 班级学情看板（高频易错字分布）→ 用教师评分校准判分模型", 13, False, INK)

# 21 结语
s = sl()
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid(); bg.fill.fore_color.rgb = PURPLE; bg.line.fill.background()
txbox(s, 1.0, 2.3, 11.3, 1.0, "谢谢各位老师", 40, True, WHITE)
txbox(s, 1.0, 3.4, 11.3, 0.8, "诗诵小检 · 古诗文背诵检查与问答助手", 18, False, RGBColor(0xE7, 0xDC, 0xFF))
txbox(s, 1.0, 4.2, 11.3, 0.6, "演示：双击 启动.bat → 浏览器 127.0.0.1:8000　|　小程序：开发者工具导入 miniprogram/ 后扫码预览", 13, False, RGBColor(0xFF, 0xD7, 0xE6))
txbox(s, 1.0, 6.2, 11.3, 0.5, "请批评指正", 14, False, RGBColor(0xE7, 0xDC, 0xFF))

path = os.path.join(OUT, "02-答辩演示-诗诵小检.pptx")
prs.save(path)
print(path, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))

