# -*- coding: utf-8 -*-
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import enrich_poems as E
from core.llm import Ernie

e = Ernie(ROOT)
poems = [p for p in E.jload(E.POEMS, []) if 34 <= p["id"] <= 41]
for size in (2, 4, 8):
    batch = poems[:size]
    payload = {"model": e.model, "messages": [
        {"role": "system", "content": E.SYSTEM},
        {"role": "user", "content": E.prompt_for(batch)},
    ], "temperature": 0.4, "max_tokens": 12000}
    data = e._post(e.base_url + "/chat/completions", payload,
                   {"Authorization": "Bearer " + e.api_key}, 180)
    ch = data["choices"][0]
    msg = ch.get("message") or {}
    usage = data.get("usage") or {}
    print("size", size, "finish", ch.get("finish_reason"),
          "content_len", len(msg.get("content") or ""),
          "reasoning_len", len(msg.get("reasoning_content") or ""),
          "usage", usage.get("completion_tokens"), (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
    print(repr((msg.get("content") or "")[:100]))
    print("---")