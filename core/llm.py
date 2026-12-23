# -*- coding: utf-8 -*-
"""ERNIE（文心一言）兜底问答客户端（可选，默认关闭）。

未配置 api_key / ak+sk 时 enabled=False，问答自动降级为本地诗库检索，
不会发起任何网络请求、也不会产生费用。配置优先级：环境变量 > data/config.json
    ERNIE_API_KEY / ERNIE_BASE_URL / ERNIE_MODEL
    ERNIE_AK / ERNIE_SK（旧版千帆应用，走 access_token 鉴权）

支持两种接口：
    1. 千帆 v2 / 任意 OpenAI 兼容接口：{base_url}/chat/completions
    2. 旧版 wenxinworkshop：aip.baidubce.com/oauth/2.0/token + rpc/2.0/ai_custom/v1/wenxinworkshop/chat/{model}
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request

from core.config import load_config

DEFAULT_BASE = "https://qianfan.baidubce.com/v2"
DEFAULT_MODEL = "ernie-5.1"
SYSTEM_PROMPT = (
    "你是一名古诗文背诵助手，服务对象是中小学生和他们的老师。"
    "回答要准确、简练，控制在 180 字以内；需要分点时用短句。"
    "一般问题控制在 180 字以内；推荐类问题可以列举 4 到 5 首，每首一行，写清篇名、作者、朝代和一句理由。"
    "只使用纯文本，不要输出 Markdown 标记（不要用 #、**、>、---、代码块、分隔线）。"
    "涉及“还有哪些/是不是只有/比较/推荐”等追问时，要结合资料和文学常识完整列举，不能只重复一首。"
    "即使内容较多，也必须在结尾给出完整句子，不要留下未写完的编号或孤立的“五”“六”。"
    "如果给出的诗库资料里没有答案，可以直接用你的知识回答，但不要编造原文。"
)


class Ernie:
    def __init__(self, root):
        self.root = root
        self.lock = threading.Lock()
        self.token = ""
        self.token_expire = 0
        self.last_error = ""
        self.calls = 0
        self.day = ""
        self.day_calls = 0
        cfg = load_config(root)
        ernie = cfg.get("ernie") or {}
        self.api_key = os.environ.get("ERNIE_API_KEY") or ernie.get("api_key") or ""
        self.base_url = (os.environ.get("ERNIE_BASE_URL") or ernie.get("base_url") or DEFAULT_BASE).rstrip("/")
        self.model = os.environ.get("ERNIE_MODEL") or ernie.get("model") or DEFAULT_MODEL
        self.ak = os.environ.get("ERNIE_AK") or ernie.get("ak") or ""
        self.sk = os.environ.get("ERNIE_SK") or ernie.get("sk") or ""
        self.timeout = float(ernie.get("timeout") or 20)
        self.daily_limit = max(0, int(ernie.get("daily_limit") or 0))
        self.enabled = bool(self.api_key or (self.ak and self.sk))

    # ------------------------------------------------------------ 状态
    def status(self):
        self._roll_day()
        return {
            "enabled": self.enabled,
            "model": self.model,
            "mode": "openai" if self.api_key else ("legacy" if self.ak else "none"),
            "calls": self.calls,
            "used_today": self.day_calls,
            "daily_limit": self.daily_limit,
            "remaining_today": max(0, self.daily_limit - self.day_calls) if self.daily_limit else -1,
            "last_error": self.last_error,
        }

    def _roll_day(self):
        today = time.strftime("%Y-%m-%d")
        if today != self.day:
            self.day = today
            self.day_calls = 0

    # ------------------------------------------------------------ 请求
    def _post(self, url, payload, headers=None, timeout=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _access_token(self):
        if self.token and time.time() < self.token_expire:
            return self.token
        url = ("https://aip.baidubce.com/oauth/2.0/token?grant_type=client_credentials"
               "&client_id=%s&client_secret=%s" % (self.ak, self.sk))
        with urllib.request.urlopen(url, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        token = data.get("access_token") or ""
        if not token:
            raise RuntimeError(data.get("error_description") or "获取 access_token 失败")
        self.token = token
        self.token_expire = time.time() + int(data.get("expires_in") or 2592000) - 60
        return token

    def chat(self, messages, timeout=None, max_tokens=800, temperature=0.3, json_mode=False):
        """返回 (文本, 错误)。错误为 None 表示成功。"""
        if not self.enabled:
            return None, "ERNIE 未配置"
        self._roll_day()
        if self.daily_limit and self.day_calls >= self.daily_limit:
            self.last_error = "今日 AI 调用已达上限（%d 次）" % self.daily_limit
            return None, self.last_error
        try:
            with self.lock:
                self.calls += 1
                self.day_calls += 1
            if self.api_key:
                url = self.base_url + "/chat/completions"
                payload = {"model": self.model, "messages": messages,
                           "temperature": temperature, "max_tokens": max_tokens,
                           "enable_thinking": False}
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                data = self._post(url, payload, {"Authorization": "Bearer " + self.api_key}, timeout)
                text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            else:
                token = self._access_token()
                url = ("https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/%s?access_token=%s"
                       % (self.model, token))
                payload = {"messages": messages, "temperature": temperature, "max_output_tokens": max_tokens}
                data = self._post(url, payload, None, timeout)
                text = data.get("result") or ""
            if not text:
                raise RuntimeError(json.dumps(data, ensure_ascii=False)[:200])
            self.last_error = ""
            return text.strip(), None
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            self.last_error = "HTTP %s %s" % (e.code, detail)
            return None, self.last_error
        except Exception as e:  # 网络超时、鉴权失败等
            self.last_error = str(e)[:200]
            return None, self.last_error

    def ask(self, question, context=""):
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if context:
            messages.append({"role": "system", "content": "可参考的诗库资料：\n" + context[:1800]})
        messages.append({"role": "user", "content": question[:500]})
        return self.chat(messages, max_tokens=900)