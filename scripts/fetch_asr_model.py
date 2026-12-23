# -*- coding: utf-8 -*-
"""下载并解压语音识别 / 朗读共用的 sherpa-onnx 运行库与 Paraformer-zh-small(int8) 识别模型。

用法（在项目根目录执行，只需联网一次）：
    .venv\\Scripts\\python.exe scripts\\fetch_asr_model.py

下载后的目录结构：
    runtime/sherpa-onnx-v1.11.5/lib/*.dll       sherpa-onnx 1.11.5 官方 win-x64 预编译动态库
                                               （完整版 shared：同时含 ASR 与 TTS 能力）
    models/paraformer-zh-small/model.int8.onnx  Paraformer-zh-small（int8 量化）模型 + tokens.txt

运行库与识别模型合计约 100 MB，打包脚本默认不把模型打进 release 压缩包，
换机器部署时跑一次本脚本即可。朗读模型另见 scripts/fetch_tts_model.py。
"""
import os
import shutil
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOAD_DIR = os.path.join(ROOT, "downloads")

ITEMS = [
    {
        "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/v1.11.5/"
               "sherpa-onnx-v1.11.5-win-x64-shared.tar.bz2",
        "name": "sherpa-onnx-v1.11.5-win-x64-shared.tar.bz2",
        "check": os.path.join(ROOT, "runtime", "sherpa-onnx-v1.11.5", "lib", "sherpa-onnx-c-api.dll"),
        # 旧版 no-tts 运行库同样有这个 dll，但没有 TTS 符号；解压完整版后写标记，缺标记则重新下载
        "marker": os.path.join(ROOT, "runtime", "sherpa-onnx-v1.11.5", ".with-tts"),
        "prune": [os.path.join(ROOT, "runtime", "sherpa-onnx-v1.11.5", "bin"),
                  os.path.join(ROOT, "runtime", "sherpa-onnx-v1.11.5", "include")],
    },
    {
        "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
               "sherpa-onnx-paraformer-zh-small-2024-03-09.tar.bz2",
        "name": "sherpa-onnx-paraformer-zh-small-2024-03-09.tar.bz2",
        "check": os.path.join(ROOT, "models", "paraformer-zh-small", "model.int8.onnx"),
        "prune": [],
    },
]


def fetch(url, dst):
    print("下载：%s" % url)
    req = urllib.request.Request(url, headers={"User-Agent": "shisong-fetch-asr"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(dst, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total:
                print("\r  %.1f / %.1f MB" % (done / 1048576, total / 1048576), end="")
        print("")


def ready(item):
    if not os.path.isfile(item["check"]):
        return False
    marker = item.get("marker")
    return (not marker) or os.path.isfile(marker)


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    for item in ITEMS:
        if ready(item):
            print("已存在，跳过：%s" % os.path.relpath(item["check"], ROOT))
            continue
        archive = os.path.join(DOWNLOAD_DIR, item["name"])
        if not os.path.isfile(archive) or os.path.getsize(archive) < 1024 * 1024:
            fetch(item["url"], archive)
        print("解压：%s" % item["name"])
        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(ROOT)
        for p in item["prune"]:
            shutil.rmtree(p, ignore_errors=True)
        if not os.path.isfile(item["check"]):
            print("解压后仍找不到：%s" % item["check"])
            return 1
        if item.get("marker"):
            with open(item["marker"], "w", encoding="utf-8") as f:
                f.write("sherpa-onnx-v1.11.5-win-x64-shared (ASR+TTS)\n")
    print("完成：语音运行库（含 TTS）与语音识别模型已就绪")
    return 0


if __name__ == "__main__":
    sys.exit(main())