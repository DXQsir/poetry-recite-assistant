# -*- coding: utf-8 -*-
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import enrich_poems as E
from core.llm import Ernie

poems = E.jload(E.POEMS, [])
pick = [p for p in poems if 34 <= p["id"] <= 37]
print([(p["id"], p["title"], len(p["content"])) for p in pick])
got, err = E.ask_batch(Ernie(E.ROOT), pick)
print("err", err)
print(json.dumps(got, ensure_ascii=False, indent=2)[:1500])