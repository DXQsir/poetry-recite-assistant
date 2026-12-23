# -*- coding: utf-8 -*-
"""下载并解压离线语音朗读所需的 Matcha-TTS 中文模型与 Vocos 声码器。

用法（在项目根目录执行，只需联网一次）：
    .venv\\Scripts\\python.exe scripts\\fetch_tts_model.py

下载后的目录结构：
    models/matcha-icefall-zh-baker/        Matcha-TTS 中文女声（icefall zh-baker）
                                           model-steps-3.onnx + lexicon.txt + tokens.txt + dict/ + *.fst
    models/vocos-22khz-univ.onnx           Vocos 22.05kHz 声码器

合计约 125 MB 磁盘占用，打包脚本默认不把模型打进 release 压缩包；
运行库 runtime/sherpa-onnx-v1.11.5/ 由 scripts/fetch_asr_model.py 一并下载（完整版含 TTS）。
模型基于 DataBaker 开源数据集（仅限非商业用途，毕业论文 / 学习场景可用）。
"""
import os
import shutil
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOAD_DIR = os.path.join(ROOT, "downloads")
BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download"

ITEMS = [
    {
        "url": BASE + "/tts-models/matcha-icefall-zh-baker.tar.bz2",
        "name": "matcha-icefall-zh-baker.tar.bz2",
        "kind": "tar",
        "check": os.path.join(ROOT, "models", "matcha-icefall-zh-baker", "model-steps-3.onnx"),
    },
    {
        "url": BASE + "/vocoder-models/vocos-22khz-univ.onnx",
        "name": "vocos-22khz-univ.onnx",
        "kind": "file",
        "check": os.path.join(ROOT, "models", "vocos-22khz-univ.onnx"),
    },
]


def fetch(url, dst):
    print("下载：%s" % url)
    req = urllib.request.Request(url, headers={"User-Agent": "shisong-fetch-tts"})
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


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    for item in ITEMS:
        if os.path.isfile(item["check"]) and os.path.getsize(item["check"]) > 1024 * 1024:
            print("已存在，跳过：%s" % os.path.relpath(item["check"], ROOT))
            continue
        archive = os.path.join(DOWNLOAD_DIR, item["name"])
        if not os.path.isfile(archive) or os.path.getsize(archive) < 1024 * 1024:
            fetch(item["url"], archive)
        if item["kind"] == "tar":
            print("解压：%s" % item["name"])
            with tarfile.open(archive, "r:bz2") as tf:
                tf.extractall(ROOT)
        else:
            print("复制：%s" % item["name"])
            os.makedirs(os.path.dirname(item["check"]), exist_ok=True)
            shutil.copyfile(archive, item["check"])
        if not os.path.isfile(item["check"]):
            print("解压后仍找不到：%s" % item["check"])
            return 1
    print("完成：离线语音朗读模型与声码器已就绪")
    return 0


if __name__ == "__main__":
    sys.exit(main())