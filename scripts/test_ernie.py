# -*- coding: utf-8 -*-
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.llm import Ernie

e = Ernie(".")
print(e.status())
t = time.time()
prompt = (
    "为《静夜思》生成：translation（白话翻译，60字内）、analysis（赏析，80字内）、"
    "background（创作背景，50字内）。只输出 JSON："
    '{"translation":"","analysis":"","background":""}'
)
text, err = e.chat(
    [
        {"role": "system", "content": "你是古诗文教学助手，只输出 JSON，不要解释。"},
        {"role": "user", "content": prompt},
    ]
)
print("err", err)
print("sec", round(time.time() - t, 2))
print(text)