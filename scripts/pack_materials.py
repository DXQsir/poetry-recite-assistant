# -*- coding: utf-8 -*-
"""打包可直接发给导师的毕设资料包：python scripts/pack_materials.py

输出：release/诗诵小检-毕设资料包.zip
包含：使用说明、README / 提交清单、干净项目源码（不含本机密钥 / 数据库 / 日志 / 虚拟环境 / 离线模型）、
      微信小程序端与网页端运行截图（截图取自当日最新代码）。
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import pack_release as pr

OUT_DIR = os.path.join(ROOT, "release")
OUT = os.path.join(OUT_DIR, "诗诵小检-毕设资料包.zip")
TOP = "诗诵小检-毕设资料包"

# (截图文件名, 分组目录, 包内中文名)
SCREENSHOTS = [
    ("mp_recite.png", "小程序端", "01-背诵页"),
    ("mp_games.png", "小程序端", "02-小玩法"),
    ("mp_library.png", "小程序端", "03-诗库"),
    ("mp_detail.png", "小程序端", "04-诗文详情"),
    ("mp_qa.png", "小程序端", "05-问答"),
    ("mp_circle.png", "小程序端", "06-动态"),
    ("mp_mine.png", "小程序端", "07-我的"),
    ("desktop_recite.png", "网页端", "01-背诵页"),
    ("desktop_voice_result.png", "网页端", "02-语音背诵结果"),
    ("desktop_blank_result.png", "网页端", "03-挖空练习结果"),
    ("desktop_write_result.png", "网页端", "04-默写结果"),
    ("desktop_hide.png", "网页端", "05-隐藏菜单"),
    ("desktop_library.png", "网页端", "06-诗库筛选"),
    ("desktop_detail.png", "网页端", "07-诗文详情"),
    ("desktop_author.png", "网页端", "08-作者主页"),
    ("desktop_circle.png", "网页端", "09-动态"),
    ("desktop_games.png", "网页端", "10-小玩法"),
    ("desktop_mine.png", "网页端", "11-我的"),
    ("mobile_recite.png", "网页端", "12-手机视口背诵页"),
    ("mobile_library.png", "网页端", "13-手机视口诗库"),
    ("mobile_qa.png", "网页端", "14-手机视口问答"),
]

INTRO = r"""# 诗诵小检 · 古诗文背诵检查助手｜毕设资料包说明

本包是毕业设计「古诗文背诵检查与问答助手」的完整提交材料：可直接运行的源码、数据、文档、测试脚本，以及微信小程序端与网页端的实际运行截图。

> 交付形态说明：按任务书要求，**主交付为微信小程序端**（`miniprogram/`）；网页端（`web/`）是与小程序共用同一套后端、同一套诗库与判分规则的**技术备选与答辩演示端**，便于在电脑上完整演示而不依赖手机扫码。

> 想要「不用装环境、双击就能跑」的版本，下载 **全功能免安装版（约 280 MB）**：内置 Python 3.15、全部依赖、离线语音识别与朗读模型、sherpa-onnx 运行库与 ffmpeg，解压后双击 `启动.bat`，浏览器打开 <http://127.0.0.1:8000/> 即可。
> 下载：<https://github.com/DXQsir/poetry-recite-assistant/releases/download/v1.0.0/shisong-xiaojian-full-portable-20261227.zip>
> 本资料包下载：<https://github.com/DXQsir/poetry-recite-assistant/releases/download/v1.0.0/shisong-xiaojian-materials-20261227.zip>
> 发布页：<https://github.com/DXQsir/poetry-recite-assistant/releases/tag/v1.0.0>

## 一、包里有什么

```
00-先看这里.md        本说明
README.md             项目总说明（功能、架构、接口、部署、测试、数据来源）
提交清单.md            需求与实现对照清单
01-项目源码/
  app.py              本地服务入口（HTTP 8000 / TCP 直连 8848 / HTTPS 8443）
  core/               判分、语音识别、语音朗读、OCR、问答、小玩法、TCP 桥接等模块
  web/                网页端（原生 HTML / CSS / JS）
  miniprogram/        微信小程序端（WXML / WXSS / JS）
  data/               诗库、作者、名言、动态、评测指标等干净数据
  scripts/            数据校验、冒烟测试、模型下载、打包脚本
  requirements.txt、start_web.bat、.gitignore
02-运行截图/
  小程序端/            微信开发者工具模拟器实拍：背诵、小玩法、诗库、诗文详情、问答、动态、我的
  网页端/              自动化测试实拍：背诵、语音结果、挖空结果、默写结果、隐藏菜单、诗库、详情、
                       作者主页、动态、小玩法、我的，以及手机视口下的背诵 / 诗库 / 问答
```

## 二、当前规模与关键指标

- 诗文 **3340 篇**、作者 **2456 位**、名言 **2929 条**、静态动态 **2026 条**（用户发布的动态另计）
- 小学 120 / 初中 117 / 高中 69 篇课程必背，另含 950 篇拓展名篇，「精选古诗文」合计 1256 篇
- 每篇均具备：标题、朝代、作者、正文、逐字注音（只标难字）、译文、创作背景、情感、体裁、赏析、重点 / 难点 / 易错点
- 评测（`data/metrics.json`）：字级纠错宏平均 F1 **0.9979**（2400 条扰动样本）、问答 Top1 准确率 **0.992**（500 条用例）、语音同音容错通过率 **100%**

## 三、没有打包的内容（避免体积过大与泄露本机信息）

- `.venv/`：本机 Python 虚拟环境，请在自己电脑重新创建
- `models/`、`runtime/` 中的离线模型与运行库（约 310 MB），按第四节命令一次性下载
- `data/config.local.json`：本机密钥，缺失时自动降级为纯本地模式
- `data/app.db`：本机使用数据库（含个人记录），首次启动自动新建
- `.git/`、`logs/`、缓存、截图原始文件与数据备份

## 四、怎么运行（Windows）

在 `01-项目源码` 目录打开 PowerShell / CMD：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py --no-browser --port 8000
```

浏览器打开 <http://127.0.0.1:8000/>；也可安装依赖后直接双击 `start_web.bat`。

离线语音识别 / 朗读（可选，约 310 MB）：

```bat
.venv\Scripts\python.exe scripts\fetch_asr_model.py
.venv\Scripts\python.exe scripts\fetch_tts_model.py
```

不下载模型时，背诵、默写、挖空、诗库、问答、动态、小玩法都可正常使用，只是语音识别与朗读会提示不可用。

## 五、微信小程序端

1. 微信开发者工具「导入项目」，目录选 `01-项目源码/miniprogram`，填入自己的 AppID（演示可用测试号）。
2. 电脑端先启动后端并保持窗口开启、电脑不休眠。
3. 模拟器默认访问本机 `http://127.0.0.1:8000`；手机真机预览需与电脑连同一 Wi-Fi，`miniprogram/config.js` 会由后端自动同步当前电脑局域网地址。
4. 手机连不上时：关闭移动数据与 VPN，确认同网段；错误页可点「设置服务地址」，HTTP 被域名校验拦截时会自动切走 8848 端口 TCP 直连。

## 六、验证项目是否正常

在 `01-项目源码` 目录执行（先启动后端）：

```bat
.venv\Scripts\python.exe scripts\validate_data.py
.venv\Scripts\python.exe scripts\api_smoke.py 8000
node scripts\mp_harness.js 8000
.venv\Scripts\python.exe scripts\web_smoke.py 8000
.venv\Scripts\python.exe scripts\tcp_bridge_smoke.py 8000 8848
```

最近一次全量自测：数据校验 0 错误、接口冒烟 176/176、小程序页面模拟 146/146、网页端全流程 0 控制台错误。
"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr(TOP + "/00-先看这里.md", INTRO)
        count += 1

        for doc in ("README.md", "提交清单.md"):
            path = os.path.join(ROOT, doc)
            if os.path.isfile(path):
                z.write(path, TOP + "/" + doc)
                count += 1

        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in pr.SKIP_DIRS]
            for name in files:
                path = os.path.join(base, name)
                rel = os.path.relpath(path, ROOT)
                if name in ("README.md", "提交清单.md"):
                    continue
                if not pr.keep(rel, name):
                    continue
                z.write(path, TOP + "/01-项目源码/" + rel)
                count += 1

        shot_dir = os.path.join(ROOT, "shots")
        missing = []
        for fname, group, label in SCREENSHOTS:
            path = os.path.join(shot_dir, fname)
            if os.path.isfile(path):
                z.write(path, "%s/02-运行截图/%s/%s.png" % (TOP, group, label))
                count += 1
            else:
                missing.append(fname)

    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        names = z.namelist()
        size = os.path.getsize(OUT)
        leaked = [n for n in names if "config.local.json" in n or n.endswith("app.db")
                  or "/.git/" in n or "/.venv/" in n or "/models/" in n]
        print("条目：%d" % count)
        print("大小：%.1f MB" % (size / 1024 / 1024))
        print("完整性：%s" % ("通过" if bad is None else "损坏 " + str(bad)))
        print("敏感文件检查：%s" % ("通过" if not leaked else "发现 " + ", ".join(leaked)))
        print("缺截图：%s" % (", ".join(missing) if missing else "无"))
        print("路径：%s" % OUT)


if __name__ == "__main__":
    main()
