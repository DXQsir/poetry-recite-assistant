# -*- coding: utf-8 -*-
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.llm import Ernie

e = Ernie(ROOT)
prompt = "把‘床前明月光’翻译成现代汉语，只输出 JSON：{\"t\":\"\"}"
variants = [
    ("plain", {}),
    ("enable_thinking", {"enable_thinking": False}),
    ("thinking", {"thinking": {"type": "disabled"}}),
]
for name, extra in variants:
    payload = {"model": e.model, "messages": [{"role": "user", "content": prompt}],
               "temperature": 0.2, "max_tokens": 800}
    payload.update(extra)
    try:
        data = e._post(e.base_url + "/chat/completions", payload,
                       {"Authorization": "Bearer " + e.api_key}, 60)
    except Exception as ex:
        print(name, "ERR", ex)
        continue
    ch = (data.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    usage = data.get("usage") or {}
    print(name, "finish", ch.get("finish_reason"),
          "content", repr(msg.get("content"))[:120],
          "reasoning_tokens", (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
    print("---")