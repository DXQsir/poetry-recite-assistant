# -*- coding: utf-8 -*-
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import enrich_poems as E
from core.llm import Ernie

e = Ernie(ROOT)
poems = [p for p in E.jload(E.POEMS, []) if 34 <= p["id"] <= 37]
msgs = [{"role": "system", "content": E.SYSTEM},
        {"role": "user", "content": E.prompt_for(poems)}]

variants = [
    ("baseline", "ernie-5.5-flash-preview", {}),
    ("effort-minimal", "ernie-5.5-flash-preview", {"reasoning_effort": "minimal"}),
    ("thinking-budget0", "ernie-5.5-flash-preview", {"thinking_budget": 0}),
    ("enable-false", "ernie-5.5-flash-preview", {"enable_thinking": False}),
    ("extra-body", "ernie-5.5-flash-preview", {"extra_body": {"enable_thinking": False}}),
    ("ernie-5.1", "ernie-5.1", {"enable_thinking": False}),
    ("light-dt", "ernie-light-dt-1.0", {}),
]

for name, model, extra in variants:
    payload = {"model": model, "messages": msgs, "temperature": 0.4, "max_tokens": 8000}
    payload.update(extra)
    try:
        data = e._post(e.base_url + "/chat/completions", payload,
                       {"Authorization": "Bearer " + e.api_key}, 180)
    except Exception as ex:
        print(name, "ERR", str(ex)[:160])
        continue
    ch = (data.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    usage = data.get("usage") or {}
    rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    print(name, "|", model, "| finish", ch.get("finish_reason"),
          "| content", len(msg.get("content") or ""), "| reasoning", rt,
          "| usage", usage.get("completion_tokens"))
    print("   ", repr((msg.get("content") or "")[:80]))
    print("---")