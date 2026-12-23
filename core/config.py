# -*- coding: utf-8 -*-
"""配置读取：data/config.json 为基础配置，data/config.local.json 覆盖敏感项。

config.local.json 只保存在本机、不随压缩包交付，避免把个人 API 密钥
带进提交材料；没有该文件时自动退回基础配置（全部为免费本地能力）。
"""
import copy
import json
import os


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(root):
    base = _read(os.path.join(root, "data", "config.json"))
    local = _read(os.path.join(root, "data", "config.local.json"))
    return _merge(base, local)