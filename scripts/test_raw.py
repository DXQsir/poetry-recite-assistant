# -*- coding: utf-8 -*-
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.llm import Ernie

e = Ernie(ROOT)
prompt = (
    '为《静夜思》（唐·李白，床前明月光，疑是地上霜，举头望明月，低头思故乡）生成 translation、'
    'analysis、background。只输出 JSON：{"items":[{"id":1,"translation":"","analysis":"","background":""}]}'
)
for json_mode in (False, True):
    payload = {"model": e.model, "messages": [
        {"role": "system", "content": "只输出 JSON。"},
        {"role": "user", "content": prompt},
    ], "temperature": 0.3, "max_tokens": 4000}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    data = e._post(e.base_url + "/chat/completions", payload,
                   {"Authorization": "Bearer " + e.api_key}, 120)
    msg = data["choices"][0].get("message") or {}
    print("json_mode", json_mode, "finish", data["choices"][0].get("finish_reason"))
    print("content:", repr(msg.get("content"))[:300])
    print("reasoning:", repr(msg.get("reasoning_content"))[:300])
    print("usage", data.get("usage"))
    print("---")