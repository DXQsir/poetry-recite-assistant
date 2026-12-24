# -*- coding: utf-8 -*-
"""打包可直接发给别人的毕设资料包：python scripts/pack_materials.py

输出：release/诗诵小检-毕设资料包.zip
包含：使用说明、README / 提交清单、干净项目源码（不含本机密钥 / 数据库 / 日志 / 虚拟环境 / 大模型）、
      网页端桌面与手机视口运行截图。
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

SCREENSHOTS = [
    ("desktop_recite.png", "网页端-背诵页（桌面）"),
    ("desktop_blank.png", "网页端-挖空练习（桌面）"),
    ("desktop_blank_result.png", "网页端-挖空结果（桌面）"),
    ("desktop_write.png", "网页端-默写练习（桌面）"),
    ("desktop_write_result.png", "网页端-默写结果（桌面）"),
    ("desktop_library.png", "网页端-诗库筛选（桌面）"),
    ("desktop_detail.png", "网页端-诗文详情（桌面）"),
    ("desktop_circle.png", "网页端-动态（桌面）"),
    ("desktop_games.png", "网页端-小玩法（桌面）"),
    ("desktop_game_result.png", "网页端-小玩法结算（桌面）"),
    ("desktop_mine.png", "网页端-我的（桌面）"),
    ("mobile_recite.png", "手机视口-背诵页"),
    ("mobile_library.png", "手机视口-诗库"),
    ("mobile_qa.png", "手机视口-问答"),
]

INTRO = r"""# 诗诵小检 · 古诗文背诵检查助手｜资料包使用说明

欢迎使用「诗诵小检」毕设资料包。本包包含可直接运行的项目源码、项目文档（README / 提交清单）以及网页端运行截图，适合发给老师、同学或用于答辩演示。

## 一、包里有什么

- `00-先看这里.md`：本说明
- `README.md`：项目总说明（功能、架构、接口、部署、测试等）
- `提交清单.md`：需求与实现对照清单
- `01-项目源码/`：完整项目源码与数据（可直接运行）
  - `app.py`：本地服务入口（HTTP 8000 / TCP 直连 8848 / HTTPS 8443）
  - `core/`：判分、语音识别、语音朗读、OCR、问答、小玩法、TCP 桥接等模块
  - `web/`：网页端（原生 HTML / CSS / JS）
  - `miniprogram/`：微信小程序端
  - `data/`：诗库、作者、名言、动态、评测指标等干净数据
  - `scripts/`：数据校验、冒烟测试、模型下载与打包脚本
  - `start_web.bat`、`requirements.txt`、`.gitignore`
- `02-运行截图/`：网页端在桌面（1280×900）与手机视口下的运行截图（由自动化测试生成）

## 二、没有打包的内容（避免泄密与体积过大）

- `.venv/`：本机 Python 虚拟环境，请在自己电脑重新创建
- `models/`、`runtime/`：离线语音识别 / 朗读模型与运行库（约 310 MB），按下面步骤下载
- `data/config.local.json`：本机密钥（ERNIE 等），未打包含，缺失时自动降级为本地能力
- `data/app.db`：本机使用数据库（含个人记录），首次启动会自动新建
- `.git/`、`logs/`、缓存、数据备份与测试临时文件

## 三、怎么运行（Windows）

在 `01-项目源码` 目录打开 PowerShell / CMD，依次执行：

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py --no-browser --port 8000
```

然后浏览器打开：<http://127.0.0.1:8000/>

也可以安装完依赖后直接双击 `start_web.bat` 启动。启动窗口会打印本机访问地址、局域网地址和小程序配置。

### 可选：启用离线语音识别 / 朗读（约 310 MB）

```bat
.venv\Scripts\python.exe scripts\fetch_asr_model.py
.venv\Scripts\python.exe scripts\fetch_tts_model.py
```

不下载模型时，网页端仍可正常背诵、默写、挖空、诗库、问答、动态、小玩法等；语音能力会自动降级 / 提示不可用。

## 四、微信小程序端

1. 用微信开发者工具打开 `01-项目源码/miniprogram` 目录。
2. 电脑端先启动后端，保持启动窗口与电脑不休眠。
3. 开发者工具模拟器会自动访问 `http://127.0.0.1:8000`；手机真机预览需要手机和电脑连接同一个 Wi-Fi，`miniprogram/config.js` 会由后端自动同步当前电脑局域网地址。
4. 手机连不上时：关闭手机移动数据（5G/4G）与 VPN/代理，确认手机 Wi-Fi 与电脑在同一网段；错误页可点「设置服务地址」或「开启调试模式」。
5. 只做答辩演示时可上传体验版；正式公开发布需要把后端起在公网 HTTPS 域名并配置微信服务器域名白名单，详见 `README.md`。

## 五、验证项目是否正常

在 `01-项目源码` 目录执行（先保证后端已启动）：

```bat
.venv\Scripts\python.exe scripts\validate_data.py
.venv\Scripts\python.exe scripts\api_smoke.py 8000
node scripts\mp_harness.js 8000
.venv\Scripts\python.exe scripts\web_smoke.py 8000
.venv\Scripts\python.exe scripts\tcp_bridge_smoke.py 8000 8848
```

## 六、当前规模

- 诗文 3340 篇 / 作者 2456 位 / 名言 2929 条 / 静态动态 2026 条
- 网页端 + 微信小程序端双端同步：背诵、默写、挖空、诗库筛选与批量诗单、问答、动态、小玩法、计划、成就、互动设置等

> 说明：运行截图来自网页端自动化测试（桌面与手机视口）；如需小程序真机截图，可自行在微信开发者工具或手机预览后截取补充。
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
        for fname, label in SCREENSHOTS:
            path = os.path.join(shot_dir, fname)
            if os.path.isfile(path):
                z.write(path, TOP + "/02-运行截图/" + fname)
                count += 1

    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        names = z.namelist()
        size = os.path.getsize(OUT)
        leaked = [n for n in names if "config.local.json" in n or n.endswith("app.db") or "/.git/" in n or "/.venv/" in n]
        print("条目：%d" % count)
        print("大小：%.1f MB" % (size / 1024 / 1024))
        print("完整性：%s" % ("通过" if bad is None else "损坏 " + str(bad)))
        print("敏感文件检查：%s" % ("通过" if not leaked else "发现 " + ", ".join(leaked)))
        print("路径：%s" % OUT)


if __name__ == "__main__":
    main()