# -*- coding: utf-8 -*-
"""打包交付压缩包：python scripts/pack_release.py

语音识别 / 朗读的运行库（runtime/）与模型（models/，合计约 310 MB）默认不打进
压缩包，换机器部署时执行 python scripts/fetch_asr_model.py 与
python scripts/fetch_tts_model.py 一次性下载即可。
"""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "release")
OUT = os.path.join(OUT_DIR, "诗诵小检-背诵助手.zip")
TOP = "诗诵小检-背诵助手"

SKIP_DIRS = {".venv", ".idea", "shots", "release", "__pycache__", ".git", "logs",
             "downloads", "runtime", "models", "tts_cache"}
SKIP_FILES = {"app.db", "app.db-journal", "app.db-wal", "app.db-shm", ".DS_Store",
              "config.local.json", "server_test.pid", "server_test.out.log", "server_test.err.log",
              "server.out.log", "server.err.log",
              "enrich_cache.json", "author_bio_cache.json", "persona_cache.json",
              "translation_cache.json"}


def keep(rel, name):
    parts = rel.split(os.sep)
    if any(p in SKIP_DIRS for p in parts):
        return False
    if name in SKIP_FILES or name.endswith(".pyc") or ".bak" in name or name.endswith(".tmp"):
        return False
    if name.startswith("test_") and name.endswith(".py"):
        return False
    return True


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in files:
                path = os.path.join(base, name)
                rel = os.path.relpath(path, ROOT)
                if not keep(rel, name):
                    continue
                z.write(path, os.path.join(TOP, rel))
                count += 1
    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        size = os.path.getsize(OUT)
        print("条目：%d" % count)
        print("大小：%.1f MB" % (size / 1024 / 1024))
        print("完整性：%s" % ("通过" if bad is None else "损坏 " + str(bad)))
        print("路径：%s" % OUT)


if __name__ == "__main__":
    main()