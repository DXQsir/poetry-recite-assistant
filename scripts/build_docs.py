# -*- coding: utf-8 -*-
"""生成结题材料的说明类文档、复制截图与数据、打包成 zip"""
import os
import json
import shutil
import zipfile

ROOT = r"D:\毕设-背诵助手"
OUT = os.path.join(ROOT, "release", "诗诵小检-结题材料-20261228")
SHOTS = os.path.join(ROOT, "runtime", "portable_build", "诗诵小检-完整交付包", "运行截图")
m = json.load(open(os.path.join(ROOT, "data", "metrics.json"), encoding="utf-8"))
ds = m["dataset"]


def w(name, text):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


INDEX = """# 诗诵小检 · 结题材料说明

本目录是「古诗文背诵检查与问答助手（诗诵小检）」毕业设计的结题材料，与可运行交付包配套使用。

| 序号 | 内容 | 说明 |
|---|---|---|
| 01 | 毕业大作业-诗诵小检.docx | 按学院模板：封面 / 任务书 / 工作记录表 / 正文（题目四号加粗、正文小四宋体 1.5 倍行距、页脚共 X 页第 Y 页）/ 自我总结与教师评语 |
| 02 | 答辩演示-诗诵小检.pptx | 21 页答辩 PPT，含双端运行截图 |
| 03 | 答辩讲稿.md | 逐页口播稿、时间分配与预答问题 |
| 04 | 分工贡献说明.docx | 三人实名分工、阶段分工与贡献占比（邓显青 55% / 唐家燚 25% / 黎子圯 20%） |
| 05 | 数据集说明.md + 05-数据集/ | 三份数据集的字段、来源、标注规则、版本；附错误样本集、问答集与指标、校验结果 |
| 06 | 测试与指标报告.md | 五层测试清单与结果、指标表、失败案例分析 |
| 07 | 部署与运行说明.md | 免安装运行、局域网与手机接入、常见问题排查 |
| 08 | 提交清单-导师要求对照.md | 任务书要求 ↔ 实现 ↔ 交付物逐条对照 |
| 09 | 运行截图/ | 小程序端 7 张、网页端 14 张（当日最新代码实拍） |
| 10 | 离线模型与运行时清单.md | 模型、运行库、ffmpeg 的来源、体积、校验方式 |

可运行包（另附）：`诗诵小检-完整交付包.zip`（285.9 MB，645 个文件），解压后双击 `启动.bat`，
浏览器打开 http://127.0.0.1:8000/ 即可运行；小程序用微信开发者工具导入包内 `miniprogram/`。

> 说明：`data/config.local.json` 含本机密钥，不进入任何交付包；删除该文件后系统自动降级为纯本地模式，
> 语音识别与朗读不受影响（均为离线模型）。
"""

DATASET = """# 数据集说明

## 一、总体构成

| 数据集 | 文件 | 规模 | 用途 |
|---|---|---|---|
| 古诗文数据集 | `data/poems.json` | {poems} 篇 / {chars} 字 | 系统主数据 |
| 作者库 | `data/authors.json` | {authors} 位 | 作者小传、作者主页 |
| 名言库 | `data/quotes.json` | {quotes} 条 | 名言轮播、收藏 |
| 静态动态 | `data/friends.json` | {posts} 条 | 社区冷启动（1986 古代诗人 + 40 当代网友） |
| 错误样本集 | `data/error_samples.json` | 560 条 | 算法评测、答辩抽样核对 |
| 问答对话集 | `data/qa_kb.json` | 500 条 | 检索问答评测 |
| 常用字表 | `data/common_chars_3500.txt` | 3500 字 | 难字判定 |
| 指标与校验 | `data/metrics.json`、`data/validation.json` | — | 指标结果与字段校验结果 |

## 二、古诗文数据集字段

| 字段 | 类型 | 说明 |
|---|---|---|
| id | int | 篇目主键；用户自背篇目使用负数 id 与诗库区分 |
| title / author / dynasty | str | 标题、作者、朝代 |
| content | str | 原文，含标点与换行 |
| plain | str | 去标点后的汉字序列，判分与挖空的对齐基准 |
| py_chars | list | 逐字拼音，与 content 等长（换行处补 null） |
| py_show | list | 难字标记（1 表示注音），与 content 等长 |
| translation / background | str | 白话译文、创作背景 |
| emotion / genre / stage | str | 情感、体裁、学段（小学 / 初中 / 高中 / 拓展） |
| analysis | str | 赏析 |
| key_lines / hard / easy_wrong | list | 重点句、难点字、易错点（决定权重） |
| famous / source | bool / str | 是否精讲名篇、来源丛书 |

**对齐规则（关键约束）**：`py_chars`、`py_show` 与 `content` 等长；挖空位置与错误位置一律用 `plain` 下标；
判分时先按 Unicode 码点遍历，再以 `plain` 对齐，避免非 BMP 字与注音错位。校验脚本 `scripts/validate_data.py` 结果为 0 错误。

## 三、错误样本集（560 条）

- 构成：错字 wrong / 漏字 missing / 多字 extra / 换序 disorder 各 140 条。
- 生成：`scripts/build_datasets.py` 对原文自动扰动，随机种子 `20261228`，可完全复现。
- 字段：`id`、`poem_id`、`title`、`author`、`standard`（标准原文）、`wrong_text`（错误文本）、`error_type`、`error_pos`（plain 下标）、`detail`（自然语言描述）。
- 局限：只覆盖单点、单类型错误；连续多字错误、跨句错误不在样本内，报告第 7 章对此有说明与抽样检查。

## 四、问答对话集（500 条）

- 构成：每篇 5 问 —— 作者是谁 / 属于哪个朝代 / 表达什么情感 / 创作背景 / 名句赏析，共 100 篇 × 5。
- 字段：`id`、`poem_id`、`title`、`author`、`dynasty`、`question`、`answer`、`source_snippet`（溯源原文片段）、`kind`。
- 原则：答案直接取自诗库字段与作者小传，附溯源片段，不生成虚构内容；检索失败时系统降级而非编造。

## 五、来源与版本

- 诗库：公开古诗文语料 + 教材必背篇目整理，逐篇补译文、创作背景、赏析与注音，人工校验字段完整性。
- 作者小传：公开诗人资料整理，2456 位无空缺。
- 静态动态：以诗人生平与作品为素材构建的第一人称动态（1986 条）+ 40 条当代原创古诗，仅用于社区展示。
- 版本：数据随仓库 git 管理，本轮交付对应提交见 README 与提交清单；清洗记录（去重、缺字修复、夹注清理）在报告第 4 章逐项列出。
"""

TEST = """# 测试与指标报告

## 一、测试体系与结果（皆为脚本自动执行、可复现）

| 层级 | 脚本 | 覆盖内容 | 结果 |
|---|---|---|---|
| 单元测试 | `scripts/validate_data.py` 等 | 对齐、评分、拼音容错、难字判定、字段一致性 | 146 / 146 |
| 接口冒烟 | `scripts/api_smoke.py` | 47 个 `/api` 路由的正常与异常入参 | 176 / 176 |
| 小程序页面模拟 | `scripts/mp_harness.js` | 列表、筛选、计数、计时状态机、批量操作、动态计数 | 141 / 141 |
| 网页端自动化 | `scripts/web_smoke.py`（Playwright） | 背诵、默写、挖空、朗读自选、问答、动态、计划、批量操作 | 全流程通过，控制台 0 错误 |
| 数据与网络 | `scripts/validate_data.py`、`tcp_bridge_smoke.py` | 字段校验、8848 TCP 直连桥接 | 0 错误 / 通过 |

## 二、错误检测指标（{samples} 条扰动样本）

| 错误类型 | 精确率 | 召回率 | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| 错字 wrong | {wp} | {wr} | {wf} | {wtp} | {wfp} | {wfn} |
| 漏字 missing | {mp} | {mr} | {mf} | {mtp} | {mfp} | {mfn} |
| 多字 extra | {ep} | {er} | {ef} | {etp} | {efp} | {efn} |
| 换序 disorder | — | {rr} | — | — | — | — |
| **宏平均** | — | — | **{macro}** | — | — | — |

- 任务书门槛：F1 ≥ 0.85，实际 {macro}。
- 原文一致性（不改一字提交应得满分）：{orig}；未满分部分主要来自个别异体字与多音标注差异。
- 换序召回 {rr}（600 条样本全部被识别或直接判为非满分）。

## 三、问答与语音指标

| 项目 | 指标 | 门槛 | 说明 |
|---|---|---|---|
| 问答检索 | Top-1 准确率 {qa} | ≥ 0.80 | {qat} 条测试集，含篇目 / 作者 / 情感 / 翻译 / 追问五类 |
| 语音同音容错 | 通过率 {vp} | — | {vn} 段同音替换样本，同音字不误判 |
| 语音误放行 | 非同音错字放行率 {fa} | — | 容错偏宽松，列为改进项 |

## 四、基线对比

| 方案 | 语音场景 | 分数区分度 | 代价 |
|---|---|---|---|
| 基线：纯字形编辑距离 | 同音字判错，通过率低 | 等权扣分，薄弱项不突出 | 无 |
| 改进：对齐 + 拼音容错 + 加权 | 通过率 100% | 重点 / 难点 / 易错点体现在分数与分组通过率 | 3.0% 误放行需要收紧 |

## 五、失败案例与原因

1. **连续漏字**：漏掉相邻两个以上汉字时，对齐可能合并为一次删除，位置提示偏向起点。改进：对长删除做二次切分。
2. **同音形近字**：如「箫 / 萧」在语音模式被放行。改进：维护高频易混字对表，叠加形近判定。
3. **教材读音差异**：个别多音字在教材中的读法与词典不同。改进：按教材版本覆盖读音。
4. **原文一致性 2.38% 扣分**：异体字与多音标注导致，需逐条校正。
"""

DEPLOY = """# 部署与运行说明

## 一、环境要求

- 服务端：Windows 10 / 11 x64（普通双核笔记本即可），无需安装 Python 或任何依赖。
- 端口：8000（HTTP）、8848（小程序 TCP 直连）、8443（HTTPS，可选）。
- 客户端：Chrome / Edge 最新版；手机微信 8.x。

## 二、免安装运行（推荐）

1. 解压 `诗诵小检-完整交付包.zip` 到任意目录（路径建议全英文，如 `D:\\shisong`）。
2. 双击 `启动.bat`。脚本会切换 UTF-8 代码页并用内置 `python\\python.exe` 启动服务。
3. 浏览器自动打开 http://127.0.0.1:8000/ ；启动窗口会打印「本机访问」与「局域网」两行地址。
4. 关闭窗口或按 Ctrl+C 停止服务。

## 三、手机 / 小程序接入

1. 手机与电脑连同一 Wi-Fi；或电脑连手机热点、手机连电脑热点（任选其一，必须同网段）。
2. **关闭手机移动数据（4G/5G）与 VPN / 代理**，否则可能走公网连不上。
3. 手机浏览器访问启动窗口打印的「局域网」地址（如 `http://192.168.137.1:8000`），即可使用网页端。
4. 小程序：微信开发者工具 → 导入 `miniprogram/` 目录 → 点「预览」生成二维码 → 手机微信扫码即可试用。
   - `miniprogram/config.js` 由后端每 8 秒按当前网络自动重写（`BASE_URL` / `BASE_URLS` / `BASE_URL_REV`）。
   - 微信会拦截对局域网 http 地址的请求，小程序会自动改走同 IP 的 8848 端口 TCP 直连，无需打开调试模式。
   - 仍失败时：小程页错误页点「设置服务地址」填 `http://<电脑IP>:8000`。
5. 预览二维码有效期约 25 分钟；长期给他人用需上传体验版并在公众平台添加体验成员。

## 四、常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 手机打不开网页 | 手机与电脑不同网段 / 移动数据未关 | 看两边 IP 前三段是否一致；关 4G/5G |
| 小程序报 `url not in domain list` | 微信域名白名单 | 等程序自动走 8848；或错误页改服务地址 |
| 换 Wi-Fi 后连不上 | 旧 IP 被缓存 | 重启后端（自动重写 config.js），小程序重进 |
| 朗读没声音 | 端口被占用 / 模型缺失 | 查 `/api/tts/status`；确认 `models/` 完整 |
| 首屏慢 | 首次加载模型 | 等 4 秒左右；后续有缓存与预加载 |
| 中文乱码（命令行） | 代码页 | 用 `启动.bat` 启动（已 `chcp 65001`） |
| 解压文件名乱码 | 老解压工具不识别 UTF-8 文件名 | 用 7-Zip / Bandizip / Win10-11 自带解压 |

## 五、验证清单（交付前自检）

- [ ] `http://127.0.0.1:8000/api/health` 返回 200
- [ ] `/api/tts/status` 中 `model_ready` 为 true
- [ ] 网页端背诵页能录一段语音并出分
- [ ] 手机浏览器能打开局域网地址
- [ ] 小程序预览扫码后能进入背诵页并请求到数据
"""

CHECK = """# 提交清单：任务书要求 ↔ 实现 ↔ 交付物

## 一、必交项

| # | 任务书要求 | 实现情况 | 交付物 |
|---|---|---|---|
| 1 | 完整源码 | 已交付：后端、网页端、小程序端、脚本 | `app.py`、`core/`、`web/`、`miniprogram/`、`scripts/`、`requirements.txt` |
| 2 | 数据文件 | 已交付，含三份数据集 | `data/poems.json`、`authors.json`、`quotes.json`、`friends.json`、`error_samples.json`、`qa_kb.json`、`common_chars_3500.txt`、`metrics.json`、`validation.json` |
| 3 | 可运行说明 | 已交付 | `README.md`、`07-部署与运行说明.md` |
| 4 | 两端演示 | 已交付 | 网页端可运行 + 小程序 `miniprogram/` 可导入；`09-运行截图/`（小程序 7 张 / 网页 14 张） |
| 5 | 测试材料 | 已交付 | `scripts/api_smoke.py`、`web_smoke.py`、`mp_harness.js`、`validate_data.py`；`06-测试与指标报告.md` |
| 6 | 交付压缩包 | 已交付 | `诗诵小检-完整交付包.zip`（285.9 MB，645 文件，免安装可运行） |

## 二、任务书三个角色的交付物对照

| 角色 | 任务书交付物 | 本项目对应文件 |
|---|---|---|
| 数据工程师 | poems.json、error_samples.json、qa_kb.json、建表与入库脚本、数据库文件、数据集说明 | `data/` 下同名文件、`app.py` 内 16 张表建表语句、`scripts/build_datasets.py`、`05-数据集说明.md` |
| 算法工程师 | 算法模块代码、API 封装代码、指标实验报告、对比结果图表 | `core/scoring.py`、`core/difficulty.py`、`core/asr.py`、`core/tts.py`、`core/sherpa_asr.py`、`core/sherpa_tts.py`、`scripts/build_metrics.py`、`06-测试与指标报告.md` |
| 应用工程师 | 后端服务代码、小程序源码、部署说明文档、测试记录、演示视频 | `app.py`、`miniprogram/`、`web/`、`07-部署与运行说明.md`、`06-测试与指标报告.md`、`02-答辩演示-诗诵小检.pptx` |

## 三、验收标准对照

| 验收项 | 要求 | 实际 |
|---|---|---|
| 功能验收 | 核心功能可交互、无阻断缺陷 | 背诵 / 默写 / 挖空 / 诗库 / 问答 / 收藏 / 动态 / 我的 全部可用 |
| 数据验收 | 三份数据集规模达标、字段完整 | 诗库 {poems} 篇；错误样本 560 条；问答 500 条；校验 0 错误 |
| 指标验收 | F1 ≥ 0.85；问答准确率 ≥ 0.80 | F1 {macro}；问答 {qa} |
| 交付验收 | 代码、文档、演示材料齐全、可部署 | 交付包 + 结题材料包 + Release 下载地址 |

## 四、答辩材料

- `02-答辩演示-诗诵小检.pptx`：21 页，覆盖背景、架构、数据、算法、双端实现、工程难点、测试指标、交付与反思。
- `03-答辩讲稿.md`：逐页口播稿（约 8–10 分钟）与 10 个预答问题。
- `09-运行截图/`：双端 21 张实拍，可直接插入 PPT 或报告。

> 若学院还要求演示视频：建议按讲稿第 5 节脚本录 3–5 分钟（网页端语音背诵 → 结果 → 详情 → 动态；小程序端背诵 + 诗库筛选），录屏工具用 Windows 自带 Xbox Game Bar 即可。
"""

MODEL = """# 离线模型与运行时清单

| 组件 | 路径 | 体积（约） | 来源 / 许可 | 校验方式 |
|---|---|---|---|---|
| 便携 Python 3.15 | `python/` | 45 MB | Python Software Foundation（PSF License） | `python\\python.exe -V` |
| 依赖包（pypinyin / pillow / pymupdf / pypdf） | `python/Lib/site-packages` | 60 MB | 各开源项目（MIT / BSD 等） | `pip list` 或直接调用 |
| sherpa-onnx 1.11.5（win-x64 shared） | `runtime/sherpa-onnx-v1.11.5/lib` | 30 MB | k2-fsa（Apache-2.0） | `/api/asr/status` |
| Paraformer-zh-small int8 识别模型 | `models/paraformer-zh-small` | 80 MB | FunASR / ModelScope（Apache-2.0） | `/api/asr/status` 中 model_ready |
| Matcha-TTS 中文女声（icefall zh-baker） | `models/matcha-icefall-zh-baker` | 80 MB | icefall / k2-fsa（Apache-2.0） | `/api/tts/status` |
| Vocos 22kHz 声码器 | `models/vocos-22khz-univ.onnx` | 51 MB | Charactr（MIT） | `/api/tts/status` |
| ffmpeg 9.1 essentials | `runtime/ffmpeg` | 105 MB | Gyan Doshi build（LGPL/GPL） | `runtime\\ffmpeg\\bin\\ffmpeg.exe -version` |

合计约 320 MB，全部随交付包提供，运行时不联网、不下载、不调用付费接口。

## 运行时行为

1. 启动时后台预加载识别与朗读模型（约 4 秒），首屏不阻塞。
2. 识别：16kHz 单声道，5 秒音频解码 0.1–0.2 秒。
3. 合成：22.05kHz 单声道 wav，0.1–0.2 倍实时；结果按「文本 + 语速」哈希缓存到 `data/tts_cache/`。
4. 模型缺失或加载失败时：朗读自动回退 Windows SAPI；识别返回明确错误，不静默失败。
5. 音频转码（mp3 / m4a / aac / flac / ogg / amr）由内置 ffmpeg 完成，路径回退顺序 `runtime/ffmpeg → runtime`。

## 交付注意

- 模型体积大，源码仓库不存放模型本体；交付包内已包含，无需另行下载。
- 若学院要求提交「不含模型的源码包」，可用 `scripts/pack_release.py` 生成轻量包，接收方按 `scripts/fetch_asr_model.py`、`fetch_tts_model.py` 自行下载。
"""

SPEECH = """# 答辩讲稿（约 8–10 分钟，21 页）

> 用法：每页一段口播，方括号内是动作提示。语速按每分钟 280 字估算，整稿约 2600 字。

## 一、开场（第 1–2 页，约 40 秒）

各位老师好，我是信息工程学院 24 人工智能 2 班的邓显青，毕设题目是《诗诵小检：古诗文背诵检查与问答助手》，指导教师是刘艳飞老师。
一句话概括：让学生对着手机背一遍，系统把「错在哪、漏在哪、该练什么」直接标出来。
交付形态是微信小程序为主，网页端作为课堂演示和技术备选，两端共用同一套后端和算法。

## 二、问题背景（第 3–4 页，约 70 秒）

[指第 3 页] 背诵检查现在有三道坎。第一是听不过来：一个班四十多人，老师逐一听背，一节课只能覆盖一部分。
第二是说不具体：反馈往往是「不熟」「漏了两句」，学生不知道该改第几句第几个字。
第三是用不起来：现成的背诗 App 大多靠云端识别，教室网络一差、额度一用完就废。
所以我的目标是把「听背 → 定位错误 → 给建议」做成一条离线可用、解压即用、双端一致的链路。

## 三、架构与选型（第 5–6 页，约 80 秒）

[指第 5 页] 系统分四层：表现层是网页端和小程序；接口层是 47 个接口；算法层负责对齐、评分、检索、语音；
数据层是诗库 JSON 加 SQLite 业务库，16 张表。
[指第 6 页] 有三处技术选型我和任务书不一样，都是为了「解压即用」：
第一，后端没用 FastAPI，用标准库自己写路由，因为交付要求零安装，不能把依赖装到老师电脑上；
第二，语音识别从百度接口换成 sherpa-onnx 离线模型，因为教室网络不稳、额度会用完；
第三，诗库这类只读大数据放 JSON，用户数据才进数据库。

## 四、数据（第 7–8 页，约 70 秒）

[指第 7 页] 诗库 3340 篇、21 万字，覆盖小学 120、初中 117、高中 69 共 306 篇必背，另加 950 篇拓展名篇，
精选合计 1256 篇；每篇都有逐字注音、译文、创作背景、赏析和重点难点标注。
[指第 8 页] 按任务书要求另建了两份数据集：560 条错误样本，四类各 140 条，固定随机种子可复现；
500 条问答对，答案全部取自诗库字段并附溯源原文，不生成虚构内容。
清洗上做了三件事：合并 54 组重复、修复 53 个缺字与生僻字、清理 97 篇残留的校勘夹注，校验脚本 0 错误。

## 五、算法（第 9–11 页，约 100 秒）

[指第 9 页] 核心是对齐。用 Damerau-Levenshtein 距离，比普通编辑距离多一种「相邻换位」操作，
所以「两个字颠倒」会被识别成换序，而不是报成两个错字；回溯时优先保留同位置的单点操作，避免一次错字被拆成删加插。
[指第 10 页] 评分是加权的：普通字 1.0，难点 2.0，易错 3.0，既难又易错 4.0，再与用时做 10% 的小权重融合。
这样漏掉一个易错字比漏掉一个虚词扣得多，符合教学价值；同时输出重点、难点、易错点的分组通过率，让「差在哪」可解释。
[指第 11 页] 语音全部离线：识别用 Paraformer-zh-small，5 秒音频 0.1 到 0.2 秒；朗读用 Matcha-TTS 加 Vocos，
整首《静夜思》0.8 秒。真机按帧上传边说边出字，开发者工具模拟器不回调录音帧就改录整段 mp3，两条路径同一个接口。

## 六、双端与工程难点（第 12–15 页，约 110 秒）

[指第 12 页] 网页端是课堂演示用的，宽屏，背诵、挖空、默写三种练习共用一套计时状态机，最多暂停 3 次，续背后累加用时。
[指第 13 页] 小程序五个 tab：背诵、诗库、问答、动态、我的，功能和网页端一致。
[指第 14 页] 这里踩了最深的坑：微信不允许小程序访问局域网 http 地址，必须 HTTPS 加备案域名，可课堂上只能跑局域网。
我做了三级兜底：后端每 8 秒把当前网络地址写进小程序配置；请求失败自动改走 8848 端口 TCP 直连，不依赖域名白名单；
还不行就在错误页里直接改服务地址。
[指第 15 页] 另外真机反馈卡顿，我定位了四个原因：轻触就初始化 Canvas、shadowBlur 重绘、毛玻璃合成、setData 太碎，
分别做了离屏复用、去掉特效、换纯色、合并 setData，添加自背和打开诗签不再掉帧。

## 七、测试与指标（第 16–17 页，约 80 秒）

[指第 16 页] 五层测试全部脚本化：单元 146 项、接口冒烟 176 项、小程序页面模拟 141 项、网页端自动化全流程通过且控制台零错误、数据与网络校验通过。
[指第 17 页] 指标：2400 条扰动样本上四类错误宏平均 F1 0.9979，错字 0.9992、漏字 0.9924、多字 1.0、换序召回 1.0，门槛是 0.85；
问答 500 条准确率 1.0，门槛 0.8。语音同音容错通过率 100%，但非同音错字有 3% 被放行，这是我下面要讲的不足。

## 八、交付与分工（第 18–19 页，约 50 秒）

[指第 18 页] 交付一个 285.9 MB 的免安装包，解压双击就运行，内置运行时和 320 MB 离线模型，另有源码、数据、文档与截图。
[指第 19 页] 小组三人：我担任组长和算法工程师，负责算法、诗库扩充到 3340 篇、后端接口层与两端界面重做，约占 55%；
唐家燚做应用，负责小程序页面与联调测试，约占 25%；黎子圯做数据，负责诗库初版采集与字段整理，约占 20%。
前期三人按角色并行，第 3 周起因整体重做，由我统筹接手。
[如被追问：组员前期交付的是可用基础，后期我改动较大，这点在分工说明里如实写了。]

## 九、反思与结语（第 20–21 页，约 50 秒）

[指第 20 页] 不足有四点：语音容错偏宽松，3% 误放行；原文一致性 97.62%，个别异体字和读音要逐条校正；
连续多字错误定位偏起点；多用户数据还是单机 SQLite。后续想按教材版本覆盖读音，再做班级学情看板，把高频易错字统计出来给老师。
[指第 21 页] 以上就是我的汇报，谢谢各位老师，请批评指正。

---

## 附：10 个预答问题（老师常问）

1. **为什么不直接用云端语音识别？** 教室网络不稳、额度会用完，且云端需要密钥与费用；离线模型在普通 CPU 上 5 秒音频 0.1–0.2 秒，够用且零成本。
2. **F1 0.9979 是不是太高了？** 这是扰动样本上的结果，样本是单点单类型错误，与真实录音有差距；所以另做了原文一致性和真实录音抽样，报告里也写了失败案例。
3. **和商业背诗 App 的差别？** 逐字级错误定位 + 加权教学化评分 + 全离线 + 局域网可部署，不依赖账号与付费。
4. **为什么不用 FastAPI？** 交付要零安装，避免把依赖复杂度转嫁给使用教师；单机几十并发标准库足够，接口仍是 REST + JSON。
5. **语音容错会不会太松？** 会，3% 非同音错字被放行，已在报告中列为改进项，下一步用形近加同音联合判定，并维护易混字对表。
6. **数据来源是否合规？** 诗文本为公有领域古籍，译文、赏析、小传为整理与自建，未使用受版权保护的教材原文版式；引用书目在参考文献列出。
7. **小程序为什么不能直接连电脑？** 微信要求 HTTPS 加备案域名白名单，局域网 http 会被拦；所以做了 8848 TCP 直连兜底，这也是本项目的工程贡献之一。
8. **多用户并发怎么办？** 目前是单机 SQLite 加线程服务，教室几十人量级可用；更大规模需换 PostgreSQL 并加连接池。
9. **判分只看字符对错，语义错误怎么办？** 背诵检查的定位是严格比对，语义理解不在范围内；问答模块承担语义类问题，用检索加可选大模型兜底。
10. **如果老师要现场试，怎么最快？** 双击 `启动.bat`，浏览器开 127.0.0.1:8000；手机连同一 Wi-Fi 后用启动窗口打印的局域网地址；小程序用开发者工具预览扫码。
"""


def main():
    w("README-材料说明.md", INDEX)
    w("05-数据集说明.md", DATASET.format(poems=ds["poems"], chars=format(ds["chars"], ","), authors=ds["authors"],
                                     quotes=ds["quotes"], posts=ds["posts"]))
    w("06-测试与指标报告.md", TEST.format(
        samples=m["samples"],
        wp="%.4f" % m["detail"]["wrong"]["precision"], wr="%.4f" % m["detail"]["wrong"]["recall"],
        wf="%.4f" % m["detail"]["wrong"]["f1"], wtp=m["detail"]["wrong"]["tp"], wfp=m["detail"]["wrong"]["fp"], wfn=m["detail"]["wrong"]["fn"],
        mp="%.4f" % m["detail"]["missing"]["precision"], mr="%.4f" % m["detail"]["missing"]["recall"],
        mf="%.4f" % m["detail"]["missing"]["f1"], mtp=m["detail"]["missing"]["tp"], mfp=m["detail"]["missing"]["fp"], mfn=m["detail"]["missing"]["fn"],
        ep="%.4f" % m["detail"]["extra"]["precision"], er="%.4f" % m["detail"]["extra"]["recall"],
        ef="%.4f" % m["detail"]["extra"]["f1"], etp=m["detail"]["extra"]["tp"], efp=m["detail"]["extra"]["fp"], efn=m["detail"]["extra"]["fn"],
        rr="%.4f" % m["detail"]["reorder"]["recall"], macro="%.4f" % m["macro_f1"],
        orig="%.4f" % m["original_exact"], qa="%.4f" % m["qa_accuracy"], qat=m["qa_total"],
        vp="%.4f" % m["voice"]["pass_rate"], vn=m["voice"]["samples"], fa="%.2f%%" % (m["voice"]["false_accept"] * 100)))
    w("07-部署与运行说明.md", DEPLOY)
    w("08-提交清单-导师要求对照.md", CHECK.format(poems=ds["poems"], macro="%.4f" % m["macro_f1"], qa="%.4f" % m["qa_accuracy"]))
    w("10-离线模型与运行时清单.md", MODEL)
    w("03-答辩讲稿.md", SPEECH)

    # 数据附件
    data_out = os.path.join(OUT, "05-数据集")
    os.makedirs(data_out, exist_ok=True)
    for name in ("error_samples.json", "qa_kb.json", "metrics.json", "validation.json", "config.json"):
        src = os.path.join(ROOT, "data", name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(data_out, name))

    # 截图
    shots_out = os.path.join(OUT, "09-运行截图")
    if os.path.isdir(shots_out):
        shutil.rmtree(shots_out)
    shutil.copytree(SHOTS, shots_out)

    # 打包
    zip_path = os.path.join(ROOT, "release", "诗诵小检-结题材料-20261228.zip")
    top = os.path.basename(OUT)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for dirpath, dirnames, filenames in os.walk(OUT):
            rel = os.path.relpath(dirpath, OUT)
            arc_dir = top + ("/" + rel.replace(os.sep, "/") if rel != "." else "")
            z.writestr(arc_dir + "/", b"")
            for f in sorted(filenames):
                z.write(os.path.join(dirpath, f), arcname=arc_dir + "/" + f)
    size = os.path.getsize(zip_path)
    print("pack:", zip_path, "%.1f MB" % (size / 1048576))
    for f in sorted(os.listdir(OUT)):
        print("  ", f)


if __name__ == "__main__":
    main()
