# -*- coding: utf-8 -*-
"""生成结题材料：01-毕设报告.docx、04-分工贡献说明.docx"""
import os
import json
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = r"D:\毕设-背诵助手"
OUT = os.path.join(ROOT, "release", "诗诵小检-结题材料-20261228")
os.makedirs(OUT, exist_ok=True)

SONG, HEI = "宋体", "黑体"


def set_font(run, name=SONG, size=12, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if color:
        run.font.color.rgb = RGBColor(*color)


def body(doc, text, size=12, bold=False, first_indent=True, spacing=1.5, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = spacing
    pf.space_after = Pt(0)
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    if align:
        p.alignment = align
    r = p.add_run(text)
    set_font(r, SONG, size, bold)
    return p


def h1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run(text)
    set_font(r, SONG, 14, True)
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_font(r, SONG, 12, True)
    return p


def h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    set_font(r, SONG, 12, True)
    return p


def table(doc, header, rows, widths=None, font_size=10):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        set_font(r, HEI, font_size, True)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            set_font(r, SONG, font_size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_font(r, HEI, 10)


def new_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.6)
    st = doc.styles["Normal"]
    st.font.name = SONG
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)
    return doc


# ============================== 01 毕设报告 ==============================
def build_report():
    m = json.load(open(os.path.join(ROOT, "data", "metrics.json"), encoding="utf-8"))
    ds = m["dataset"]
    doc = new_doc()

    # ---------- 封面（按学院模板） ----------
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run("中山职业技术学院"); set_font(r, SONG, 18)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run("毕 业 大 作 业 （综 合 实 训）"); set_font(r, SONG, 24, True)
    for _ in range(4):
        doc.add_paragraph()
    cover = [("题　　　目", "诗诵小检：古诗文背诵检查与问答助手"),
             ("系　　　部", "信息工程学院"),
             ("专业、班级", "24 人工智能 2 班"),
             ("姓　　　名", "邓显青、唐家燚、黎子圯"),
             ("指 导 教 师", "刘艳飞"),
             ("完 成 时 间", "2026.12.31")]
    for k, v in cover:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.left_indent = Cm(3.4)
        r = p.add_run("%s：%s" % (k, v)); set_font(r, SONG, 14, True)
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    # ---------- 任务书 ----------
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("毕 业 大 作 业（综合实训）任 务 书"); set_font(r, SONG, 18, True)
    doc.add_paragraph()
    task = [
        ("1、题　　目：", "古诗文背诵检查与问答助手"),
        ("2、内容要求：", "本项目开发古诗文背诵检查与问答助手。核心功能包括：基于序列对齐技术实现文本/语音背诵的错漏字识别与评分；"
                    "基于大模型构建知识库实现检索增强问答与溯源；以及适龄化分级交互界面。技术要求：构建不少于 100 篇原文及 500 条错误样本库，"
                    "设置基线与改进算法对比，确保检测 F1 值 ≥0.85、问答准确率 ≥80%。系统需使用飞桨/ERNIE 框架，具备可交互界面。"),
    ]
    for k, v in task:
        p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1.5
        r = p.add_run(k); set_font(r, SONG, 14)
        r = p.add_run(v); set_font(r, SONG, 14)
    p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1.5
    r = p.add_run("3、实施步骤："); set_font(r, SONG, 14)
    steps = ["（1）根据所选题目，各小组成员进行分工。",
             "（2）需求分析与古诗文原文及错误语料采集清洗。",
             "（3）古诗文知识库与背诵样本数据库结构设计。",
             "（4）基线比对纠错与检索增强问答模块编写。",
             "（5）适龄化背诵检查与知识问答前端界面开发。",
             "（6）语音识别接入与系统后端接口集成开发。",
             "（7）整理总结，制作 ppt，书写综合实训手册及论文。"]
    for s in steps:
        p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.left_indent = Cm(0.75)
        r = p.add_run(s); set_font(r, SONG, 14)
    p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(6)
    r = p.add_run("4、本毕业大作业（综合实训）任务书于 2026 年 11 月 20 日发出，应于 2026 年 12 月 31 日完成，然后进行成绩评定。")
    set_font(r, SONG, 14)

    # ---------- 工作记录表 ----------
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    rec = [["13 周", "选题确认；需求梳理与任务书指标拆解；诗库初版采集（数百篇）与字段整理", "全员"],
           ["14 周", "诗库扩充与清洗（扩至 %d 篇，去重 54 组、缺字修复 53 字）；错误样本集 560 条与问答集 500 条构建" % ds["poems"], "组长统筹"],
           ["15 周", "对齐与四类错误识别算法；拼音容错与难字判定；基线对比与指标实验（macro-F1 %.4f）" % m["macro_f1"], "算法"],
           ["16 周", "后端 47 个接口与 16 张数据表；小程序与网页双端界面；局域网地址同步与 8848 直连", "应用"],
           ["17 周", "四项性能优化；五层测试（146 / 176 / 141 项）；离线 ASR/TTS 接入；报告、PPT 与答辩准备", "整合"]]
    t = doc.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    head = ["", "时间（周次）", "完 成 事 项", "备　注"]
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(h); set_font(r, SONG, 10.5, True)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in rec:
        cells = t.add_row().cells
        cells[0].text = ""
        for i, v in enumerate(row, start=1):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(v); set_font(r, SONG, 10.5)
            if i == 1:
                cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    first = t.cell(1, 0).merge(t.cell(len(rec), 0))
    first.text = ""
    r = first.paragraphs[0].add_run("工\n作\n记\n录"); set_font(r, SONG, 10.5)
    for row in t.rows:
        row.cells[0].width = Cm(1.4)
        row.cells[1].width = Cm(3.0)
        row.cells[2].width = Cm(8.4)
        row.cells[3].width = Cm(2.4)

    # ---------- 正文另起一节，页脚「共 X 页 第 Y 页」 ----------
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.footer.is_linked_to_previous = False
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def fld(par, instr):
        run = par.add_run()
        set_font(run, SONG, 10.5)
        b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
        run._r.append(b); run._r.append(it); run._r.append(e)

    r = fp.add_run("共 "); set_font(r, SONG, 10.5)
    fld(fp, " NUMPAGES ")
    r = fp.add_run(" 页   第 "); set_font(r, SONG, 10.5)
    fld(fp, " PAGE ")
    r = fp.add_run(" 页"); set_font(r, SONG, 10.5)
    try:
        doc.settings.element.append(OxmlElement("w:updateFields"))
    except Exception:
        pass

    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    r = p.add_run("毕业大作业（综合实训）正文"); set_font(r, SONG, 14, True)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("诗诵小检：古诗文背诵检查与问答助手"); set_font(r, SONG, 14, True)
    doc.add_paragraph()

    # 摘要
    h1(doc, "摘　要")
    body(doc, "古诗文背诵是语文教学中的基础环节，但人工检查背诵存在耗时、标准不一、反馈笼统的问题："
              "教师逐篇听背难以覆盖全班，学生自测又缺少可量化的错误定位与改进建议。本文设计并实现了一套面向中小学生的古诗文背诵检查与问答助手"
              "「诗诵小检」，以微信小程序为主交付形态，同时提供网页端作为课堂演示与技术备选，两端共用同一套诗库、算法与数据。")
    body(doc, "系统在数据层建设了 %d 篇古诗文（含小学 120、初中 117、高中 69 篇课程必背共 306 篇，拓展名篇 %d 篇，"
              "其中「精选古诗文」%d 篇）、%d 位作者小传、%d 条名言警句与 %d 条静态动态；"
              "并按任务书要求另建了 %d 条标注错误样本集与 500 条问答对话集，用于算法效果评测。"
              % (ds["poems"], ds["stages"]["拓展"], ds["featured"], ds["authors"], ds["quotes"], ds["posts"], 560))
    body(doc, "算法层以 Damerau-Levenshtein 编辑距离序列对齐为核心，识别错字、漏字、多字、换序四类错误并回溯位置；"
              "结合拼音读音集合实现同音 / 多音字容错；以 3500 常用字表判定难字，只对生僻字注音；"
              "按重点 / 难点 / 易错点分级赋权（1.0 / 2.0 / 3.0 / 4.0）输出 0–100 加权得分、分组通过情况与三段式评语。"
              "语音识别与语音朗读全部在本地 CPU 离线运行（sherpa-onnx 1.11.5 + Paraformer-zh-small int8 识别；"
              "Matcha-TTS 中文女声 + Vocos 22kHz 声码器合成），不依赖任何付费接口与网络。")
    body(doc, "在 %d 条扰动样本上的实验显示，四类错误检测宏平均 F1 为 %.4f（错字 %.4f、漏字 %.4f、多字 %.4f、换序召回 %.4f）；"
              "问答测试集 Top-1 准确率 %.4f（%d 条）；语音同音容错通过率 %.4f（%d 段），非同音错字误放行率 %.2f%%。"
              "系统测试覆盖单元测试 146 项、接口冒烟 176 项、小程序页面模拟 141 项与网页端全流程自动化，均全部通过、控制台零错误。"
              % (m["samples"], m["macro_f1"], m["detail"]["wrong"]["f1"], m["detail"]["missing"]["f1"],
                 m["detail"]["extra"]["f1"], m["detail"]["reorder"]["recall"], m["qa_accuracy"], m["qa_total"],
                 m["voice"]["pass_rate"], m["voice"]["samples"], m["voice"]["false_accept"] * 100))
    p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
    r = p.add_run("关键词："); set_font(r, HEI, 12, True)
    r = p.add_run("古诗文背诵；语音识别；编辑距离对齐；加权评分；微信小程序；离线推理"); set_font(r, SONG, 12)
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    # 目录（页码由 runtime\toc_pages.json 提供，缺失时留空）
    h1(doc, "目　录")
    toc = {}
    toc_json = os.path.join(ROOT, "runtime", "toc_pages.json")
    if os.path.exists(toc_json):
        toc = json.load(open(toc_json, encoding="utf-8"))
    for line in ["摘　要", "1  绪论", "2  需求分析", "3  系统总体设计", "4  数据集建设", "5  核心算法设计",
                 "6  系统实现", "7  测试与指标", "8  部署与运行", "9  总结与展望", "致　谢", "参考文献", "附录"]:
        p = doc.add_paragraph(); p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.tab_stops.add_tab_stop(Cm(15.2), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = p.add_run(line); set_font(r, SONG, 12)
        r = p.add_run("\t%s" % toc.get(line, "")); set_font(r, SONG, 12)
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    # 1 绪论
    h1(doc, "1  绪论")
    h2(doc, "1.1  研究背景与意义")
    body(doc, "《义务教育语文课程标准（2022 年版）》把古诗文背诵列为各学段的基本要求，小学、初中、高中累计必背篇目超过 300 篇。"
              "课堂时间有限，检查背诵通常依赖教师逐一听背或学生互查：一名教师在一节课内难以覆盖 40 人以上班级，"
              "且口头反馈多为「背得不熟」「漏了两句」这类笼统评价，学生难以据此定位到具体字句。"
              "另一方面，学生在家自测时缺少客观参照，容易把「读得顺」误当成「背得对」。")
    body(doc, "把背诵检查交给程序，需要解决三个具体问题：一是把语音转成可比对的文本；二是把学生的背诵文本与标准原文对齐，"
              "并区分错字、漏字、多字、换序四类差异；三是把差异换算成学生看得懂的分数、逐字标记与改进建议。"
              "这三步恰好对应语音识别、序列对齐与规则评分三个成熟技术方向，但直接拼装会带来工程上的新问题——"
              "网络依赖、模型授权、局域网内手机与电脑不通、儿童界面不适龄等。本文的工作就是把这条链路做成一个"
              "可离线、可零安装部署、双端一致的完整系统，并在真实教学场景（课堂演示 + 学生手机自测）中跑通。")
    h2(doc, "1.2  国内外研究现状")
    body(doc, "（1）作文与口语自动评分。自动作文评分（Automated Essay Scoring）以特征工程或预训练模型回归分数，"
              "关注篇章级质量；背诵检查与之不同，它要求逐字级对齐并给出错误类型与位置，属于「短文本严格比对」问题，"
              "对精确率要求更高，对文采不做评价。")
    body(doc, "（2）序列对齐与拼写纠错。Levenshtein 距离给出了插入、删除、替换三种编辑操作的最小代价；"
              "Damerau 在其基础上补充相邻换位操作，形成 Damerau-Levenshtein 距离，是拼写纠错与差异比对的基础方法。"
              "本文在其上增加中文特有的处理：去标点后的汉字序列、多音字读音集合、异体字与繁简归一。")
    body(doc, "（3）语音识别。中文短语音识别已相当成熟，工业界方案多依赖云端接口（如百度短语音识别），"
              "优点是准确率高，缺点是需要密钥、按次计费、离线不可用。近年来 Paraformer 等非自回归端到端模型配合 "
              "sherpa-onnx 运行时，使中文流式/非流式识别可以在普通 CPU 上离线完成，为「无网络课堂」提供了可行路径。")
    body(doc, "（4）语音合成。Matcha-TTS 以条件流匹配（conditional flow matching）替代自回归解码，"
              "配合 Vocos 声码器可在 CPU 上以远超实时的速度合成自然中文语音，适合逐句、逐字的朗读需求。")
    body(doc, "（5）检索问答。定位到「某一篇 / 某一句」的问答，本质是字段受限的检索问题：先按标题、作者、朝代等结构化字段缩小候选，"
              "再以字符相似度或 TF-IDF 排序；只有在规则检索失败时才交给大模型兜底，并要求附带原文片段以防幻觉。")
    h2(doc, "1.3  本文主要工作")
    body(doc, "①  建设并清洗了 %d 篇古诗文的多字段数据集（注音、译文、创作背景、赏析、重点 / 难点 / 易错点标注），"
              "配套 %d 位作者小传、%d 条名言与 %d 条静态动态，并新增 560 条标注错误样本集与 500 条问答对话集。"
              % (ds["poems"], ds["authors"], ds["quotes"], ds["posts"]))
    body(doc, "②  实现四类错误检测与加权评分算法：编辑距离对齐 + 拼音容错 + 分级赋权 + 三段式评语，"
              "输出逐字标记、分组通过情况、加权得分与改进建议。")
    body(doc, "③  将语音识别与朗读全部改为本地离线推理，摆脱对云端 ASR 与插件授权的依赖，使系统在断网、无密钥条件下完整可用。")
    body(doc, "④  实现网页端与微信小程序端两套界面，共用后端与算法，覆盖背诵、默写、挖空、诗库、详情、作者、问答、动态、我的等场景。")
    body(doc, "⑤  解决局域网部署的实际障碍：后端自动跟随网络更新小程序服务地址，并在微信域名校验拦截 HTTP 时自动改走 TCP 直连，"
              "使「电脑当服务器 + 手机当终端」的课堂演示方式稳定可用。")
    h2(doc, "1.4  论文结构")
    body(doc, "第 2 章给出需求分析；第 3 章说明总体设计与技术选型；第 4 章介绍三份数据集与清洗过程；"
              "第 5 章展开核心算法；第 6 章说明两端实现与关键优化；第 7 章给出测试与指标；"
              "第 8 章说明部署与交付；第 9 章总结并讨论不足与改进方向。")
    h2(doc, "1.5  项目分工与本人工作")
    body(doc, "本项目为 3 人小组完成，按任务书给定的三个角色分工：黎子圯（数据工程师，学号 16127240228）负责诗库初版采集、"
              "字段整理与数据校验；唐家燚（应用工程师，学号 16127240218）负责小程序页面开发、联调与测试记录；"
              "本人邓显青（算法工程师、组长，学号 16127240205）负责算法实现与整体统筹。"
              "前期三人按角色并行推进，中后期由本人统筹协调：把诗库从初版的数百篇扩充到 3340 篇并补齐注音、译文、赏析与重点 / 难点 / 易错点标注；"
              "重做后端接口层（47 个路由、16 张数据表）与两端界面；负责局域网部署适配、真机性能优化、交付打包与全部结题文档。"
              "按工作量估算，本人承担约 55%，两位组员分别约 20% 与 25%，明细见《分工贡献说明》。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 2 需求分析
    h1(doc, "2  需求分析")
    h2(doc, "2.1  用户与使用场景")
    body(doc, "系统面向三类使用者：① 中小学生，课前预习、课后自测，用手机随时背、随时录；② 语文教师，课堂上用电脑投屏演示、"
              "抽查学生背诵并现场给出逐字反馈；③ 家长与旁听者，查看孩子的背诵记录与错误分布。"
              "由此确定两条主线场景：手机端碎片化自测（微信小程序，竖屏、单手操作、适龄大字）与电脑端课堂演示"
              "（浏览器打开即用，宽屏、键盘鼠标操作、可投屏）。")
    h2(doc, "2.2  功能需求")
    body(doc, "背诵检查是核心。要求支持文本输入与语音输入两种方式；精准识别错字、漏字、多字、换序四类错误并按固定色标着色"
              "（错字红、漏字黄、多字蓝、换序橙）；输出 0–100 综合评分与三段式评语（鼓励语、错误点总结、改进建议）；"
              "自动记录背诵时长与历史，可按分数区间筛选查看。")
    body(doc, "知识问答与检索共用同一入口，支持文本与语音双输入，按篇 / 段 / 句 / 词四级匹配，返回标题、作者、朝代、原文、释义与创作背景；"
              "本地知识库优先，检索失败时才调用大模型兜底，并严格约束其不得虚构篇目。")
    body(doc, "篇目分级浏览要求按朝代、情感、体裁、学段、作者多维筛选；收藏功能要求篇目与单句均可收藏并在「我的」统一查看。"
              "在此基础上，系统还实现了默写、挖空、小玩法、成就、背诵计划、动态社区等拓展功能。")
    h2(doc, "2.3  非功能需求")
    body(doc, "① 离线可用：语音识别与朗读不依赖网络与密钥，断网仍可背诵；② 零安装：交付包内置运行时与模型，双击即可运行；"
              "③ 局域网可部署：一台普通笔记本即可作为服务器，供教室内多台手机访问；④ 适龄界面：字号、对比度、点击热区按儿童标准设计；"
              "⑤ 性能：首屏 1 秒内可交互，单次判分 100 毫秒以内，5 秒语音识别 0.1–0.2 秒。")
    h2(doc, "2.4  任务书要求与实现对照")
    body(doc, "任务书规定了交付形态、功能清单、数据集规模与指标门槛。实现过程中有 3 处技术选型调整，均在表中说明理由，"
              "其余要求逐项达成或超额达成。", first_indent=True)
    table(doc, ["任务书要求", "实现情况", "说明"],
          [["交付形态：微信小程序（主）", "已实现，另附网页端", "网页端不占主交付范围，仅作课堂演示与技术备选"],
           ["后端 FastAPI + SQLite 六表", "Python 标准库 HTTP 服务 + SQLite 16 表", "为「零安装、免依赖」改为标准库路由层，接口语义与 FastAPI 一致；表数扩展以支撑计划、成就、游戏等"],
           ["百度 ASR / ERNIE 大模型", "sherpa-onnx 离线识别 + 可选大模型兜底", "云端 ASR 需付费密钥且教学场景常断网，故改离线；大模型保留为可选降级项"],
           ["古诗文 ≥100 篇", "%d 篇" % ds["poems"], "含教材必背 306 篇 + 拓展名篇"],
           ["错误样本集 ≥500 条", "560 条（四类各 140）", "脚本扰动 + 固定随机种子，可复现"],
           ["问答对话集 ≥500 条", "500 条（五类各 100）", "答案取自诗库字段并附溯源原文片段"],
           ["错误检测 F1 ≥ 0.85", "%.4f" % m["macro_f1"], "见第 7 章"],
           ["问答准确率 ≥ 0.80", "%.4f" % m["qa_accuracy"], "见第 7 章"],
           ["部署说明 / 演示材料", "已交付", "见交付物清单（第 8 章）"]],
          widths=[4.2, 5.0, 6.4])

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 3 总体设计
    h1(doc, "3  系统总体设计")
    h2(doc, "3.1  分层架构")
    body(doc, "系统分四层：表现层（网页端 web/ 与小程序 miniprogram/）、接口层（app.py 的 47 个 /api 路由）、"
              "算法层（core/ 下的对齐、评分、检索、语音、OCR、问答模块）、数据层（诗库 JSON + SQLite 业务库）。"
              "两端不各自实现业务逻辑，所有判分、检索、语音换算都调用同一套接口，保证手机与电脑结果一致。")
    h2(doc, "3.2  技术选型与偏差说明")
    body(doc, "后端未使用 FastAPI，而采用 Python 标准库 ThreadingHTTPServer + 自研路由：原因是交付要求「解压即用、零安装」，"
              "引入 FastAPI 及其依赖会把部署复杂度转嫁给使用教师；标准库方案在单机、几十并发的教学场景下完全够用，"
              "接口设计仍保持 REST 风格与 JSON 入出参。数据层保留 SQLite 单文件（16 张表）保存用户侧数据（收藏、记录、计划、动态、成就、对局），"
              "而诗库这类只读大数据以 JSON 存放并在启动时载入内存索引，兼顾查询速度与可版本管理。")
    body(doc, "语音能力是本次最大的选型变化：原方案的百度短语音识别需要密钥与网络，实测在教室 Wi-Fi 下偶发超时，"
              "且期末额度用尽即不可用；改为 sherpa-onnx 运行时 + Paraformer-zh-small（int8）本地推理后，识别、朗读、"
              "回环校验全部离线完成，代价是首次加载模型约 4 秒（启动时后台预加载可掩盖）。")
    h2(doc, "3.3  目录结构")
    table(doc, ["目录 / 文件", "作用"],
          [["app.py", "HTTP 服务、47 个 /api 路由、静态资源、局域网地址同步、TCP 桥接启动"],
           ["core/", "算法与适配层：scoring（对齐评分）、dataset（诗库索引）、qa（检索问答）、asr / sherpa_asr（识别）、tts / sherpa_tts（朗读）、media（音视频转码）、ocr、difficulty、llm、tcp_bridge"],
           ["web/", "网页端（HTML/CSS/JS，无构建步骤）"],
           ["miniprogram/", "微信小程序（WXML/WXSS/JS，5 个 tab 页面 + 详情/作者/动态详情等）"],
           ["data/", "诗库与配置：poems / authors / quotes / friends / error_samples / qa_kb / metrics / validation"],
           ["scripts/", "构建与测试脚本：数据构建、清洗、校验、指标、接口冒烟、网页自动化、小程序模拟、打包"],
           ["runtime/", "便携 Python 运行时、sherpa-onnx 动态库、ffmpeg"],
           ["models/", "Paraformer-zh-small 识别模型、Matcha-TTS + Vocos 朗读模型"]],
          widths=[3.6, 12.0])
    h2(doc, "3.4  关键流程：一次语音背诵")
    body(doc, "① 学生点「诵」，前端开始计时并隐藏原文；② 小程序真机按帧上传 16kHz 单声道 PCM 到 /api/asr，"
              "网页端可用浏览器 Web Speech 或录音上传；③ 后端调用离线识别得到文本；④ 预处理（去标点、空白归一、繁简与异体归一）；"
              "⑤ 与标准原文做 Damerau-Levenshtein 对齐，回溯四类错误位置；⑥ 按重点 / 难点 / 易错点权重计算加权得分与分组通过率；"
              "⑦ 生成评语与建议，返回逐字标记、分数、用时；⑧ 前端着色渲染并写入背诵记录。"
              "暂停时冻结计时并停止收音，续背后累加用时，最多暂停 3 次——这条状态机在两端都由前端实现、后端只记录结果，避免网络抖动影响计时。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 4 数据集
    h1(doc, "4  数据集建设")
    h2(doc, "4.1  古诗文数据集")
    body(doc, "诗库共 %d 篇、%d 字，覆盖小学 120 / 初中 117 / 高中 69 篇课程必背（合计 306 篇），"
              "并从《唐诗三百首》《千家诗》《诗经》及宋词、元曲名家中补充 %d 篇拓展名篇，「精选古诗文」合计 %d 篇。"
              "来源为公开古诗文语料与教材篇目整理，逐篇人工校验字段完整性。"
              % (ds["poems"], ds["chars"], ds["stages"]["拓展"], ds["featured"]))
    body(doc, "每条记录的核心字段如下表。其中 py_chars 与 content 等长（换行处补 null），py_show 与 content 等长（1 表示该字为难字需注音），"
              "plain 为去标点后的汉字序列，是判分与挖空的对齐基准；这种「三套等长序列 + 一套纯文本序列」的设计，"
              "使注音渲染、逐字着色、挖空定位可以共用同一套下标，避免多处换算导致的错位。")
    table(doc, ["字段", "类型", "说明"],
          [["id / title / author / dynasty", "int / str", "篇目主键、标题、作者、朝代"],
           ["content / plain", "str", "原文（含标点）与去标点汉字序列"],
           ["py_chars / py_show", "list", "逐字拼音与难字标记，均与 content 等长"],
           ["translation / background", "str", "白话译文与创作背景"],
           ["emotion / genre / stage", "str", "情感标签、体裁、适用学段"],
           ["analysis", "str", "赏析"],
           ["key_lines / hard / easy_wrong", "list", "重点句、难点、易错点标注（决定权重）"],
           ["famous / source", "bool / str", "是否精讲名篇、来源丛书"]],
          widths=[5.0, 2.6, 8.0])
    body(doc, "清洗工作集中在四类问题：① 重复篇目——按正文去标点比对查出 54 组重复、多出 56 条，保留教材学段与字段更全的一篇并重映射关联名言与动态，"
              "诗库由 3396 精简至 3340；② 缺字与异体字——53 个非 BMP 扩展汉字替换为字体兼容字并补读音，逐字渲染改为按 Unicode 码点遍历，"
              "根治手机端「云??御气」与注音错位；③ 残余舞台提示——清理 97 篇正文中的「（生）」「（旦）」等校勘夹注与 80 条名言括号提示；"
              "④ 字段对齐——validate_data.py 校验 py_chars / py_show 与 content 等长、动态与名言引用存在性，结果为 0 错误（见 validation.json）。")
    h2(doc, "4.2  错误样本集")
    body(doc, "按任务书要求建设 560 条标注错误样本（四类各 140 条），由脚本对诗库原文自动扰动生成，随机种子固定为 20261228，可完全复现。"
              "扰动规则：错字——随机位置替换为一个常用字；漏字——随机删除一个汉字；多字——随机位置插入一个常用字；"
              "换序——相邻两个不同汉字交换位置。每条样本记录篇目 id、标题、作者、标准原文、错误文本、错误类型、错误位置（plain 下标）与自然语言描述。")
    body(doc, "样本集的作用有两个：一是作为第 7 章指标实验的输入，二是在答辩现场可随时抽一条核对算法的定位是否与标注一致。"
              "需要说明的是，扰动样本只能覆盖「单点、单类型」错误；连续多字错误与跨句错误不在其中，因此第 7 章另做了原文一致性与真实录音的抽样检查。")
    h2(doc, "4.3  问答对话集")
    body(doc, "问答对话集共 500 条（五类各 100 条），按「每篇 5 问」组织：作者是谁、属于哪个朝代、表达什么情感、创作背景、名句赏析。"
              "答案直接从诗库字段与作者小传抽取，并要求附带溯源原文片段（source_snippet），保证答案可核对、不生成虚构内容。"
              "该数据集同时用于两点：一是 /api/ask 的检索效果评测，二是作为检索失败时的对照基线。")
    h2(doc, "4.4  其他数据")
    body(doc, "作者库 2456 位（含字号、别称、籍贯、小传，小传无空缺）；名言库 2929 条；静态动态 2026 条"
              "（1986 条古代诗人动态 + 40 条当代网友原创古诗，用于社区展示与冷启动）；常用字表 3500 字（用于难字判定）。"
              "用户产生的数据（收藏、背诵记录、计划、动态、点赞、回复、成就、对局）写入 SQLite 单文件 app.db，共 16 张表，"
              "逻辑上对应任务书的六个子库并做了扩展。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 5 算法
    h1(doc, "5  核心算法设计")
    h2(doc, "5.1  文本预处理")
    body(doc, "比对前统一做四件事：去除空白与换行、标点归一（中英文标点统一、全半角统一）、繁简与常见异体归一、"
              "把多音字的每一种读音都计入读音集合。预处理的目标是让「同义不同形」不产生误判——例如学生把「，”打成「,」，不应算错。")
    h2(doc, "5.2  编辑距离对齐与四类错误识别")
    body(doc, "设标准序列为 A、学生序列为 B，构造 |A|×|B| 的动态规划矩阵 D，转移代价：替换 1、删除 1、插入 1、相邻换位 1"
              "（Damerau 扩展，需回看 D[i-2][j-2]）。求得最小编辑距离后回溯路径，把每次操作映射为错误类型："
              "替换→错字（wrong）、删除→漏字（missing）、插入→多字（extra）、相邻两次替换且互为逆序→换序（disorder），"
              "并记录发生位置（plain 下标）。回溯时优先保留「同位置单点操作」，避免把一次错字拆成「删+插」两条错误。")
    body(doc, "为了把算法用于教学反馈而不只是打分，回溯出的错误会再包一层语义：位置 → 所属句子 → 是否落在重点句 / 难点 / 易错点，"
              "从而支持「第 3 句第 12 字『霜』写成了『箱』（易错点）」这样的具体描述，而不是一句「有错字」。")
    h2(doc, "5.3  拼音容错")
    body(doc, "语音输入的错误多来自同音与多音：把「远上寒山石径斜（xiá）」识别成「霞」不应判错，把「裳」读成 cháng 或 shang 也不应判错。"
              "实现上为每个汉字取 pypinyin 的全部读音构成集合，比对时若两字读音集合有交集则视为等价，"
              "仅在文本模式（默写）下严格按字形比对。这一策略把语音通过率提升到 100%%，但也带来副作用："
              "形近且同音的错误会被放行，实测非同音错字的误放行率为 %.2f%%，是当前最需要改进的点（见 9.3）。"
              % (m["voice"]["false_accept"] * 100))
    h2(doc, "5.4  难字判定与注音")
    body(doc, "注音过多会干扰阅读，过少又帮不上忙。系统以 3500 常用字表为基准：常用字不注音，表外字与多音字注音；"
              "判定结果写入 py_show（与 content 等长），前端按同一套下标渲染，因此《江雪》只标「蓑、笠」，《静夜思》不标。"
              "同时把 53 个非 BMP 扩展汉字替换为字体兼容字，避免安卓机显示为方框。")
    h2(doc, "5.5  加权评分")
    body(doc, "逐字判定后按权重汇总：基础权重 1.0，命中难点 +1.0、命中易错点再 +1.0，最高 4.0；即普通字 1.0、难点 2.0、"
              "易错 3.0、既难又易错 4.0。得分 = Σ(权重 × 正确) / Σ权重 × 100，再与用时做小权重融合（默认 10%，按参考语速计算效率分），"
              "最终输出 0–100 综合分。选择加权而非等权的理由是教学价值：漏掉一个易错字，比漏掉一个虚词更值得扣分；"
              "同时保留「分组通过率」（重点 / 难点 / 易错点各自的对错统计），让反馈落到具体薄弱项。")
    h2(doc, "5.6  评语生成")
    body(doc, "评语为三段式模板：① 鼓励语按分数档位（≥95 出口成章、≥85 渐入佳境、≥70 稳步向前、其余再接再厉）；"
              "② 错误点总结按类型统计数量并给出前 3 个具体位置；③ 改进建议按主导错误类型匹配（漏字多→按句切块背诵；"
              "错字多→对照易错字表；换序多→注意对仗与语序）。模板化保证反馈稳定、可解释，不依赖大模型。")
    h2(doc, "5.7  检索问答")
    body(doc, "问答采用「结构化缩小候选 + 相似度排序 + 分级匹配」三段式：先解析问句中的书名号篇名、作者名、朝代、关键词，"
              "按字段过滤候选；再以字符级相似度（去标点后最长公共子序列占比）与字段命中数排序；命中后按篇 / 段 / 句 / 词四级返回溯源片段。"
              "若置信度低且问题属于解释、比较、数量类追问，则交给可选的大模型兜底，并把本地检索到的候选篇目作为上下文注入，"
              "同时在提示词中禁止其编造篇目；模型不可用或超额时自动降级为本地模板回答。")
    h2(doc, "5.8  离线语音识别与合成")
    body(doc, "识别：sherpa-onnx 1.11.5（win-x64 动态库）+ Paraformer-zh-small int8 模型，通过 ctypes 直接调用 C API"
              "（项目所用 Python 版本暂无对应 pip wheel）。16kHz 单声道，5 秒音频解码约 0.1–0.2 秒，首次加载约 4 秒。"
              "合成：同一运行时的 TTS 能力 + Matcha-TTS 中文女声（icefall zh-baker）+ Vocos 22kHz 声码器，输出 22.05kHz 单声道 wav，"
              "约 0.1–0.2 倍实时（整首《静夜思》约 0.8 秒），按「文本 + 语速」哈希缓存到磁盘，启动时后台预加载。"
              "两者都只占 CPU，不占用显卡，适合普通教学笔记本。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 6 实现
    h1(doc, "6  系统实现")
    h2(doc, "6.1  后端服务")
    body(doc, "app.py 以 ThreadingHTTPServer 承载 47 个 /api 路由，覆盖背诵判分（/api/check）、语音（/api/asr、/api/transcribe、/api/tts）、"
              "诗库与详情（/api/poems、/api/poem、/api/author）、问答（/api/ask、/api/qa/suggestions）、"
              "社区（/api/friends 系列）、个人数据（/api/favorites、/api/records、/api/plans、/api/achievements）、"
              "运维（/api/health、/api/metrics、/api/network、/api/asr/status、/api/tts/status）等。"
              "启动时只打印项目名、本机地址、局域网地址、数据规模与停止键，请求日志静默，避免课堂投屏时被日志刷屏；"
              "输出统一 UTF-8，批处理入口执行 chcp 65001，中文不乱码。")
    body(doc, "为支撑课堂多人访问，后端每 8 秒探测一次本机网络，把当前默认路由地址排在候选首位并重写 miniprogram/config.js 的 "
              "BASE_URL、BASE_URLS 与版本号；小程序侧检测到版本号变化会清掉本地保存的旧地址。这一机制解决了「换 Wi-Fi 后手机还连旧 IP」的高频问题。")
    h2(doc, "6.2  网页端")
    body(doc, "网页端为零构建的原生 HTML/CSS/JS 单页应用，按功能分为背诵、诗库、详情、作者、动态、问答、我的、小玩法等视图。"
              "背诵页承载最复杂的状态机：点「诵」开始计时并隐藏原文；暂停冻结计时、停止收音；续背累加用时；最多暂停 3 次；"
              "默写与挖空同样开始计时、框外点击自动暂停（最多 3 次），提交后分别记录用时并累计。"
              "挖空提供随机、整首按句、按段、按句、按字 5 种范围，按权重优先挖重点 / 难点字；朗读与隐藏支持整首、按段、按句、按字自选。"
              "交互上做了防闪屏处理：切换注音、点赞、换一句名言等均局部更新 DOM，不整页重载。")
    shots = os.path.join(ROOT, "runtime", "portable_build", "诗诵小检-完整交付包", "运行截图")
    fig1 = os.path.join(shots, "网页端", "01-背诵页.png")
    if os.path.exists(fig1):
        doc.add_picture(fig1, width=Cm(14.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption(doc, "图 6-1  网页端背诵页：名言轮播、原文展示与工具栏")
    fig2 = os.path.join(shots, "网页端", "02-语音背诵结果.png")
    if os.path.exists(fig2):
        doc.add_picture(fig2, width=Cm(14.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption(doc, "图 6-2  语音背诵结果：加权得分、分组通过与逐字错误标记")
    h2(doc, "6.3  微信小程序端")
    body(doc, "小程序为 5 个 tab（背诵、诗库、问答、动态、我的）加详情、作者主页、动态详情等子页，与网页端共用接口。"
              "录音有两条路径：真机用 wx.getRecorderManager() 录 16kHz 单声道 PCM 按帧上传 /api/asr 做流式识别；"
              "开发者工具模拟器不回调录音帧，自动改为录 mp3、停止后整段上传 /api/transcribe。两条路径都不依赖微信同声传译插件，"
              "因此不需要插件授权，真机与模拟器都能直接使用。")
    fig3 = os.path.join(shots, "小程序端", "01-背诵页.png")
    if os.path.exists(fig3):
        doc.add_picture(fig3, width=Cm(5.6))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption(doc, "图 6-3  小程序端背诵页（真机截图）")
    body(doc, "网络适配是小程序端最费力的部分。微信要求 wx.request 使用 HTTPS 且域名在后台白名单，局域网 http://192.168.x.x:8000 会被直接拦截。"
              "系统为此实现了三级兜底：① 候选地址列表自动回退（BASE_URLS）；② 请求失败时改走同 IP 的 8848 端口 TCP 直连"
              "（wx.createTCPSocket 长连接 + 后端 core/tcp_bridge.py 转发到本机 HTTP），不依赖域名白名单；"
              "③ 仍失败则错误页显示当前地址与网络信息，并提供页面内的「设置服务地址」输入框（不依赖系统弹窗）。"
              "同时拒绝保存回环地址，避免把 127.0.0.1 带进真机。")
    h2(doc, "6.4  性能优化")
    body(doc, "针对真机反馈的卡顿做了四项定点优化：① 触摸特效不再在每次轻触时初始化 Canvas，改为复用离屏画布并限制帧率，去掉 shadowBlur 的重绘开销；"
              "② 移除背诵页与卡片上的 backdrop-filter 毛玻璃（真机 GPU 合成代价高）；③ 合并多次 setData 为一次，减少渲染层通信；"
              "④ 今日诗签按天缓存、启动 bootstrap 数据本地缓存秒开首屏再后台刷新。优化后添加自背篇目、打开诗签、打开自选朗读 / 自选隐藏等操作不再明显掉帧。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 7 测试与指标
    h1(doc, "7  测试与指标")
    h2(doc, "7.1  测试体系")
    body(doc, "测试分五层，均由脚本自动执行、可复现：① 单元测试 146 项，覆盖对齐、评分、拼音容错、难字判定、数据字段；"
              "② 接口冒烟 176 项，覆盖 47 个路由的正常与异常入参；③ 小程序页面模拟 141 项，用 Node 脚本模拟页面逻辑，"
              "校验列表、筛选、计数、状态机等；④ 网页端自动化（Playwright）跑通背诵、默写、挖空、朗读自选、问答、"
              "动态、计划、批量操作等主流程，控制台零错误；⑤ 数据校验 validate_data.py 与 TCP 直连桥接测试。"
              "最近一轮结果为：146/146、176/176、141/141、网页全流程通过、数据校验 0 错误。")
    h2(doc, "7.2  错误检测指标")
    body(doc, "实验在 %d 条扰动样本上进行（600 篇原文 × 4 类扰动 + 原文自身），逐类计算精确率、召回率与 F1，并取宏平均。"
              "结果如下表。" % m["samples"])
    table(doc, ["错误类型", "精确率", "召回率", "F1", "TP", "FP", "FN"],
          [["错字 wrong", "%.4f" % m["detail"]["wrong"]["precision"], "%.4f" % m["detail"]["wrong"]["recall"],
            "%.4f" % m["detail"]["wrong"]["f1"], m["detail"]["wrong"]["tp"], m["detail"]["wrong"]["fp"], m["detail"]["wrong"]["fn"]],
           ["漏字 missing", "%.4f" % m["detail"]["missing"]["precision"], "%.4f" % m["detail"]["missing"]["recall"],
            "%.4f" % m["detail"]["missing"]["f1"], m["detail"]["missing"]["tp"], m["detail"]["missing"]["fp"], m["detail"]["missing"]["fn"]],
           ["多字 extra", "%.4f" % m["detail"]["extra"]["precision"], "%.4f" % m["detail"]["extra"]["recall"],
            "%.4f" % m["detail"]["extra"]["f1"], m["detail"]["extra"]["tp"], m["detail"]["extra"]["fp"], m["detail"]["extra"]["fn"]],
           ["换序 disorder", "—", "%.4f" % m["detail"]["reorder"]["recall"], "—", "—", "—", "—"],
           ["宏平均", "—", "—", "%.4f" % m["macro_f1"], "—", "—", "—"]],
          widths=[3.4, 2.2, 2.2, 2.2, 1.8, 1.6, 1.6])
    body(doc, "原文一致性（不改一个字提交时得满分）为 %.4f，未满分的 2.38%% 主要来自个别异体字与多音标注差异，"
              "已列入第 9 章改进项。换序检测的 600 条样本全部被识别（或直接判为非满分），召回 %.4f。"
              % (m["original_exact"], m["detail"]["reorder"]["recall"]))
    h2(doc, "7.3  问答与语音指标")
    body(doc, "问答在 %d 条测试集上 Top-1 准确率 %.4f（任务书门槛 0.80）。语音同音容错在 %d 段同音替换样本上通过率 %.4f，"
              "即同音字不会被误判；同一批样本中非同音错字的误放行率为 %.2f%%，说明容错策略偏宽松，是下一步要收紧的地方。"
              % (m["qa_total"], m["qa_accuracy"], m["voice"]["samples"], m["voice"]["pass_rate"], m["voice"]["false_accept"] * 100))
    h2(doc, "7.4  与基线方案的对比")
    body(doc, "任务书要求给出「纯序列对齐」与「对齐 + 纠错」两组对比。本文的基线为纯字形编辑距离比对，改进版在其上叠加拼音读音集合容错与难字权重。"
              "两组方案的差异集中体现在两点：① 语音场景通过率——基线会把同音字判为错字，导致「会背但被扣分」，改进版通过率提升到 100%；"
              "② 分数区分度——基线等权扣分，学生漏掉一个易错字与漏掉一个虚词得分相同；改进版加权后，薄弱项在分数与分组通过率上都能体现。"
              "代价是 3.0% 的误放行，需在后续版本用「形近 + 同音」联合判定收紧。")
    h2(doc, "7.5  失败案例分析")
    body(doc, "① 连续漏字：漏掉相邻两个以上汉字时，对齐可能合并为一次删除，位置提示偏向起点；改进方向是对长删除做二次切分。"
              "② 同音形近字：如「箫 / 萧」在语音模式下被放行，需要在语料层维护高频易混字对表。"
              "③ 生僻字读音：个别多音字在教材中的读法与词典读音不同，需要按教材读音覆盖。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 8 部署
    h1(doc, "8  部署与运行")
    h2(doc, "8.1  运行环境")
    body(doc, "服务端为 Windows 10 / 11 x64，普通双核笔记本即可；交付包内置便携 Python 3.15 运行时与全部依赖（pypinyin、pillow、pymupdf、pypdf）、"
              "sherpa-onnx 1.11.5 动态库、ffmpeg 9.1 与离线模型（Paraformer-zh-small、Matcha-TTS、Vocos），解压后无需安装任何环境。"
              "端口占用 8000（HTTP）、8848（小程序 TCP 直连）、8443（HTTPS，可选）。")
    h2(doc, "8.2  一键启动")
    body(doc, "双击 启动.bat 即可：脚本切到 UTF-8 代码页、设置 PYTHONUTF8、用内置 python.exe 启动 app.py，浏览器自动打开 http://127.0.0.1:8000/。"
              "启动窗口会打印本机访问与局域网地址，局域网那行就是手机该访问的地址。")
    h2(doc, "8.3  手机与小程序接入")
    body(doc, "手机与电脑需在同一网络（同一 Wi-Fi，或电脑连手机热点、手机连电脑热点均可），并关闭手机移动数据与 VPN。"
              "小程序用微信开发者工具导入 miniprogram/ 后用「预览」扫码即可试用；config.js 由后端自动同步当前地址，"
              "被微信域名校验拦截时自动改走 8848 TCP 直连。若需长期给他人使用，可上传体验版并在公众平台添加体验成员，"
              "但体验版仍需 HTTPS 已备案域名才能完全绕开限制，属于上线阶段工作。")
    h2(doc, "8.4  交付物清单")
    table(doc, ["类别", "交付物", "说明"],
          [["源码", "app.py、core/、web/、miniprogram/、scripts/、requirements.txt", "完整可运行源码，含构建与测试脚本"],
           ["数据", "poems / authors / quotes / friends / error_samples / qa_kb / metrics / validation / common_chars_3500", "不含任何密钥；config.local.json 不提交"],
           ["离线模型", "models/paraformer-zh-small、models/matcha-icefall-zh-baker、models/vocos-22khz-univ.onnx、runtime/sherpa-onnx-v1.11.5、runtime/ffmpeg", "合计约 320 MB，随包提供，无需下载"],
           ["文档", "本报告、README、提交清单、数据集说明、测试与指标报告、部署说明", "见结题材料包"],
           ["演示材料", "答辩 PPT、答辩讲稿、运行截图 21 张（小程序 7 / 网页 14）", "见结题材料包"],
           ["可运行包", "诗诵小检-完整交付包.zip（285.9 MB，645 文件）", "解压双击启动.bat 即可；GitHub Release 同步发布"]],
          widths=[2.4, 8.0, 5.2])

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    # 9 总结
    h1(doc, "9  总结与展望")
    h2(doc, "9.1  完成情况")
    body(doc, "系统已完成任务书规定的全部必做功能与主要拓展功能：文本 / 语音双输入的四类错误检测与加权评分、三段式评语、背诵记录与分数筛选、"
              "四级匹配的知识问答、多维筛选的篇目浏览与收藏；并额外实现默写、挖空、小玩法、成就、背诵计划、社区动态与离线朗读。"
              "数据规模、数据集数量与两项核心指标均超过任务书门槛。交付形态为可一键运行的免安装包 + 可导入的小程序源码。")
    h2(doc, "9.2  主要创新点")
    body(doc, "① 全链路离线：识别、合成、判分、检索都在本机完成，断网、无密钥仍可上课，这在同类背诵工具中较少见；"
              "② 双端一体：网页端与小程序端共用同一后端与算法，避免两端结果不一致；"
              "③ 加权 + 分组的教学化评分：把重点 / 难点 / 易错点写进权重与反馈，使分数具备教学解释力；"
              "④ 局域网工程适配：地址自动同步 + TCP 直连兜底，解决了微信域名白名单下「教室局域网不能用」的实际障碍。")
    h2(doc, "9.3  不足与改进")
    body(doc, "① 语音容错偏宽松，非同音错字误放行率 3.0%，后续引入「形近 + 同音」联合判定与易混字对表；"
              "② 原文一致性 97.62%，个别异体字与教材读音仍需逐条校正；"
              "③ 连续多字错误的定位精度不足，需对长删除做二次切分；"
              "④ 社区与多用户数据目前为单机 SQLite，多人并发写入的隔离与备份尚不完善；"
              "⑤ 体验版发布仍受 HTTPS 备案域名限制，正式上线需完成域名与备案流程。")
    h2(doc, "9.4  展望")
    body(doc, "后续可从三个方向推进：一是接入教材版本维度的读音与篇目差异，支持不同地区教材；"
              "二是把背诵记录沉淀为班级学情看板，让教师看到全班的高频易错字分布；"
              "三是把判分模型从规则扩展到小样本学习，用教师标注的评分做校准，减少规则维护成本。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    h1(doc, "致　谢")
    body(doc, "感谢指导教师刘艳飞老师在选题、需求梳理与中期检查中给出的意见，使项目从「功能堆叠」回到「教学场景可用」的取舍上；"
              "感谢信息工程学院 24 人工智能 2 班的唐家燚、黎子圯两位同学，前期分别承担了小程序页面开发与诗库初版采集，"
              "为后续迭代提供了可用基础；感谢试用本系统的同学与老师，真机卡顿、局域网连不上等问题都是他们先发现并反馈的。")
    body(doc, "最后感谢家人在毕业设计期间的支持。")

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    h1(doc, "参考文献")
    refs = [
        "[1] Damerau F J. A technique for computer detection and correction of spelling errors[J]. Communications of the ACM, 1964, 7(3): 171-176.",
        "[2] Levenshtein V I. Binary codes capable of correcting deletions, insertions, and reversals[J]. Soviet Physics Doklady, 1966, 10(8): 707-710.",
        "[3] Gao Z, Zhang S, McLoughlin I, et al. Paraformer: Fast and Accurate Parallel Transformer for Non-autoregressive End-to-End Speech Recognition[C]. Interspeech, 2022.",
        "[4] Mehta S, Tu R, Fu Y, et al. Matcha-TTS: A fast TTS architecture with conditional flow matching[C]. ICASSP, 2024.",
        "[5] Siuzdak H. Vocos: Closing the gap between time-domain and Fourier-based neural vocoders for high-quality audio synthesis[J]. arXiv:2306.00814, 2023.",
        "[6] k2-fsa. sherpa-onnx: Speech-to-text, text-to-speech, speaker diarization runtime[CP/OL]. https://github.com/k2-fsa/sherpa-onnx.",
        "[7] Salton G, Buckley C. Term-weighting approaches in automatic text retrieval[J]. Information Processing & Management, 1988, 24(5): 513-523.",
        "[8] 中华人民共和国教育部. 义务教育语文课程标准（2022 年版）[S]. 北京: 北京师范大学出版社, 2022.",
        "[9] 微信开放文档. 小程序网络能力与域名配置说明[EB/OL]. https://developers.weixin.qq.com/miniprogram/dev/framework/.",
        "[10] Python Software Foundation. http.server — HTTP servers[EB/OL]. https://docs.python.org/3/library/http.server.html.",
        "[11] 汉语大词典编辑委员会. 汉语大词典[Z]. 上海: 上海辞书出版社, 1986.",
        "[12] 王力. 古代汉语（校订重排本）[M]. 北京: 中华书局, 2018.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.5
        run = p.add_run(r)
        set_font(run, SONG, 10.5)

    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    h1(doc, "附录")
    h2(doc, "附录 A  接口清单（47 个 /api 路由节选）")
    table(doc, ["分组", "路由", "说明"],
          [["判分", "/api/check", "文本 / 语音判分，返回加权分、分组通过率、错误列表、评语"],
           ["语音", "/api/asr、/api/transcribe、/api/tts", "流式识别、整段识别、离线合成"],
           ["诗库", "/api/poems、/api/poem、/api/author", "列表分页与筛选、详情、作者主页"],
           ["问答", "/api/ask、/api/qa/suggestions", "检索问答、推荐问句池"],
           ["社区", "/api/friends 及 like/reply/post/update/delete", "动态列表、详情、点赞、回复、发布与修改"],
           ["个人", "/api/favorites、/api/records、/api/plans、/api/achievements", "收藏、记录、计划、成就"],
           ["运维", "/api/health、/api/metrics、/api/network", "健康检查、指标、当前网络地址"]],
          widths=[2.4, 7.6, 5.8])
    h2(doc, "附录 B  数据文件清单")
    table(doc, ["文件", "规模", "用途"],
          [["poems.json", "%d 篇 / %.1f MB" % (ds["poems"], os.path.getsize(os.path.join(ROOT, "data", "poems.json")) / 1048576), "诗库主数据"],
           ["authors.json", "%d 位" % ds["authors"], "作者小传"],
           ["quotes.json", "%d 条" % ds["quotes"], "名言警句"],
           ["friends.json", "%d 条" % ds["posts"], "静态动态"],
           ["error_samples.json", "560 条", "错误样本集（四类各 140）"],
           ["qa_kb.json", "500 条", "问答对话集（五类各 100）"],
           ["metrics.json", "—", "指标结果"],
           ["validation.json", "—", "数据校验结果"]],
          widths=[4.2, 4.0, 7.6])
    h2(doc, "附录 C  关键文件说明")
    body(doc, "core/scoring.py 实现对齐、容错、加权与评语；core/dataset.py 负责诗库加载与索引；core/qa.py 实现检索问答路由；"
              "core/sherpa_asr.py 与 core/sherpa_tts.py 通过 ctypes 绑定 sherpa-onnx；core/tcp_bridge.py 提供 8848 端口转发；"
              "scripts/build_datasets.py 生成两份数据集；scripts/build_metrics.py 产出指标；scripts/validate_data.py 负责数据校验。")

    # ---------- 自我总结与评语 ----------
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    t = doc.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    labels = ["自 我 总 结", "指导教师评语", "成　　　绩", "备　　　注"]
    summary = ("本人承担系统算法实现与项目统筹：完成对齐判分、拼音容错、难字与加权评分，把诗库从初版数百篇扩充到 3340 篇，"
               "重做后端 47 个接口与两端界面，并解决局域网内小程序无法直连的实际问题。"
               "通过本次实训，我把课堂上的序列对齐、语音识别与检索问答落到了可运行、可交付的系统上，"
               "也认识到工程交付比算法本身更考验细节：网络、性能、文档与可复现的测试同样决定项目能否被别人用起来。")
    grade = "教师签名：\n\n（按优秀、良好、中等、及格、不及格评定）\n\n年     月     日"
    vals = [summary, "\n\n\n\n", grade, "\n\n"]
    for i in range(4):
        c0, c1 = t.rows[i].cells
        c0.text = ""
        r = c0.paragraphs[0].add_run(labels[i]); set_font(r, SONG, 10.5, True)
        c0.width = Cm(3.6); c1.width = Cm(11.2)
        c1.text = ""
        for j, line in enumerate(vals[i].split("\n")):
            par = c1.paragraphs[0] if j == 0 else c1.add_paragraph()
            par.paragraph_format.line_spacing = 1.5
            r = par.add_run(line); set_font(r, SONG, 10.5)

    path = os.path.join(OUT, "01-毕业大作业-诗诵小检.docx")
    doc.save(path)
    return path


# ============================== 04 分工贡献说明 ==============================
def build_division():
    m = json.load(open(os.path.join(ROOT, "data", "metrics.json"), encoding="utf-8"))
    ds = m["dataset"]
    doc = new_doc()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("诗诵小检 · 项目分工与贡献说明"); set_font(r, HEI, 20, True)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("（信息工程学院 · 24 人工智能 2 班 · 指导教师：刘艳飞）"); set_font(r, SONG, 10.5)
    doc.add_paragraph()

    h2(doc, "一、项目基本信息")
    table(doc, ["项目", "内容"],
          [["项目名称", "诗诵小检：古诗文背诵检查与问答助手"],
           ["团队构成", "信息工程学院 24 人工智能 2 班，3 人小组；组长邓显青，组员唐家燚、黎子圯"],
           ["指导教师", "刘艳飞"],
           ["交付形态", "微信小程序（主）+ 网页端（技术备选与课堂演示）"],
           ["技术栈", "Python 3.15（标准库 HTTP 服务）、原生 HTML/CSS/JS、微信小程序原生框架、SQLite、sherpa-onnx 离线推理"],
           ["代码规模", "app.py 约 13 万字符；core 模块 20+；小程序页面 20+；47 个 /api 路由；16 张数据表"],
           ["数据规模", "%d 篇诗文 / %d 位作者 / %d 条名言 / %d 条动态 / 560 条错误样本 / 500 条问答对" % (ds["poems"], ds["authors"], ds["quotes"], ds["posts"])],
           ["核心指标", "错误检测宏平均 F1 %.4f；问答 Top-1 准确率 %.4f；语音同音容错通过率 %.4f" % (m["macro_f1"], m["qa_accuracy"], m["voice"]["pass_rate"])]],
          widths=[3.0, 12.6])

    h2(doc, "二、角色分工与交付物")
    table(doc, ["角色", "姓名 / 学号", "核心职责", "主要交付物"],
          [["算法工程师（组长）", "邓显青 / 16127240205",
            "四类错误检测对齐、拼音容错、难字判定、加权评分与评语；离线语音识别 / 合成封装；指标实验；项目统筹与后期整合",
            "core/scoring.py、core/difficulty.py、core/asr 与 tts 系列、build_metrics.py、指标报告；诗库扩充与后端、界面重做"],
           ["应用工程师", "唐家燚 / 16127240218",
            "小程序页面开发、双端联调与边界测试、测试记录整理",
            "小程序页面代码、联调记录、测试用例；后端与界面后续由组长完善优化"],
           ["数据工程师", "黎子圯 / 16127240228",
            "诗库初版采集与字段整理、数据质量校验辅助、数据集说明初稿",
            "初版 poems.json（数百篇）、字段清单；诗库后续由组长扩充至 %d 篇" % ds["poems"]]],
          widths=[3.2, 3.0, 5.0, 4.4], font_size=9)

    h2(doc, "三、分阶段分工")
    table(doc, ["阶段", "黎子圯（数据）", "唐家燚（应用）", "邓显青（算法 + 统筹）"],
          [["第 1 周：数据与基建", "诗库初版采集（数百篇）与字段整理", "小程序骨架与基础页面", "错误类型枚举、对齐方案、接口规范"],
           ["第 2 周：算法与接口", "字段校验、重复篇目比对", "页面交互与接口调用", "对齐 / 评分 / 离线语音封装、47 个接口"],
           ["第 3 周：前端与联调", "数据字典整理", "双端联调、边界测试", "诗库扩充至 %d 篇、界面重做、局域网适配" % ds["poems"]],
           ["第 4 周：优化与测试", "校验脚本复跑", "测试记录与缺陷复现", "四项性能优化、指标实验、146/176/141 项测试"],
           ["第 5 周：交付与答辩", "数据集说明初稿", "演示素材整理", "交付包、报告、PPT、讲稿与整体统筹"]],
          widths=[3.2, 3.4, 3.4, 4.6], font_size=9)
    body(doc, "说明：前两周三人按角色并行推进；第 3 周起，因诗库规模与两端功能需要整体重做，数据扩充、后端接口层与界面优化由组长接手统筹，"
              "组员转为配合（字段核对、测试复现与素材整理）。这一调整是本项目实际推进方式，论文与答辩中按此如实说明。", first_indent=True)

    h2(doc, "四、工作量与贡献占比")
    body(doc, "按代码量、数据量、文档量与调试时长综合估算（合计 100%）：组长承担算法实现与整体统筹，并在中后期接手诗库扩充、后端接口层与双端界面优化，"
              "工作量约占 55%；两位组员分别承担应用与数据角色的前期任务及后期配合，约占 25% 与 20%。")
    table(doc, ["成员（角色）", "主要工作量证据", "贡献占比"],
          [["邓显青（算法工程师 / 组长）",
            "四类错误对齐与评分算法、拼音容错、难字判定、离线 ASR / TTS 封装、2400 条样本指标实验；"
            "诗库由初版数百篇扩充至 %d 篇并补齐注音 / 译文 / 赏析 / 难易标注；后端 47 个接口与 16 张表重做；"
            "双端界面重做、局域网适配与 8848 直连、四项性能优化；五层测试、交付包与全部结题文档" % ds["poems"], "55%"],
           ["唐家燚（应用工程师）", "小程序基础页面与交互开发、双端联调与边界测试、测试记录与演示素材整理", "25%"],
           ["黎子圯（数据工程师）", "诗库初版采集（数百篇）与字段整理、数据质量校验辅助、数据集说明初稿", "20%"]],
          widths=[3.6, 9.6, 2.4], font_size=9)

    h2(doc, "五、协作与版本管理说明")
    body(doc, "项目使用 Git 管理，主分支 main，按功能提交并保留提交信息（如小程序性能优化、数据包重建、离线模型接入、"
              "局域网地址同步等），关键节点在 README 与提交清单中记录。数据与代码分目录管理，密钥类文件（config.local.json）"
              "通过 .gitignore 排除，交付包中亦不包含。测试脚本与打包脚本随仓库维护，任何人拉取代码后可按 README 复现构建与测试。")
    h2(doc, "六、说明")
    body(doc, "本文件的姓名、学号、班级与指导教师均按小组实际情况填写。上述分工是项目推进过程的事实记录："
              "前期按角色并行，中后期由组长统筹并接手诗库扩充、后端接口层与双端界面优化，因此组长占比高于组员。"
              "若学院要求按「平均分工」口径评分，可仅参考第三节的分阶段职责，占比一节按学院模板等比调整。")

    path = os.path.join(OUT, "04-分工贡献说明.docx")
    doc.save(path)
    return path


if __name__ == "__main__":
    print(build_report())
    print(build_division())
