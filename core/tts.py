# -*- coding: utf-8 -*-
"""语音朗读适配层（默认本机离线神经网络模型，免费、不联网）。

默认方案：
    sherpa-onnx 1.11.5 + Matcha-TTS 中文女声（icefall zh-baker）+ Vocos 22kHz 声码器，
    本机 CPU 直接合成 wav（约 22.05kHz 单声道），/api/tts 走这里。

可选方案：
    provider = "sapi" 时退回 Windows 自带 System.Speech 语音合成（离线，但非神经网络）；
    默认 fallback_sapi = true：模型缺失或合成失败时自动退回 SAPI，保证朗读可用。

配置项（data/config.json → tts）：
    provider      "sherpa"（默认）| "sapi"
    lib_dir       sherpa-onnx 动态库目录，默认 runtime/sherpa-onnx-v1.11.5/lib
    model_dir     Matcha-TTS 模型目录，默认 models/matcha-icefall-zh-baker
    vocoder       Vocos 声码器路径，默认 models/vocos-22khz-univ.onnx
    num_threads   推理线程数，默认 2
    speed         语速倍率（<1 更快，>1 更慢），默认 1.0
    fallback_sapi 模型不可用时是否退回系统语音，默认 true
"""
import base64
import hashlib
import os
import re
import subprocess
import threading
import wave

from core.config import load_config
from core.sherpa_tts import (
    MODEL_NAME,
    RECOMMENDED_LIB,
    RECOMMENDED_MODEL,
    RECOMMENDED_VOCODER,
    SHERPA_VERSION,
    SherpaTts,
)

MAX_TEXT = 800
TTS_DIR = os.path.join("data", "tts_cache")
CACHE_TAG = "sherpa-matcha-zh-baker-v1"

TEXT_NORM = [
    (re.compile(r"[《》〈〉「」『』【】\[\]“”‘’]"), ""),
    (re.compile(r"——|—|…+"), "，"),
]


def clean_text(text):
    """整理朗读稿：去空白、去模型词典没有的书名号/引号，截断到 800 字。"""
    s = str(text or "").replace("\u3000", " ")
    s = re.sub(r"\s+", " ", s).strip()
    for pat, rep in TEXT_NORM:
        s = pat.sub(rep, s)
    s = re.sub(r"[，,]{2,}", "，", s)
    return s[:MAX_TEXT].strip()


def _powershell_exe():
    ps = os.environ.get("SystemRoot") and os.path.join(
        os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if ps and os.path.isfile(ps):
        return ps
    import shutil
    return shutil.which("powershell") or "powershell"


class Tts:
    def __init__(self, root):
        cfg = load_config(root).get("tts") or {}
        self.root = root
        self.provider = (cfg.get("provider") or "sherpa").strip().lower()
        self.lib_dir = self._abs(cfg.get("lib_dir") or RECOMMENDED_LIB)
        self.model_dir = self._abs(cfg.get("model_dir") or RECOMMENDED_MODEL)
        self.vocoder_path = self._abs(cfg.get("vocoder") or RECOMMENDED_VOCODER)
        self.num_threads = int(cfg.get("num_threads") or 2)
        try:
            self.speed = float(cfg.get("speed") or 1.0)
        except (TypeError, ValueError):
            self.speed = 1.0
        self.speed = max(0.5, min(2.0, self.speed))
        self.sid = int(cfg.get("sid") or 0)
        self.fallback_sapi = bool(cfg.get("fallback_sapi", True))
        self.cache_dir = os.path.join(root, TTS_DIR)
        self._sherpa = None
        self._sherpa_error = ""
        self._load_lock = threading.Lock()
        self._gen_lock = threading.Lock()
        self.last_error = ""
        self.last_backend = ""

    def _abs(self, p):
        return p if os.path.isabs(p) else os.path.join(self.root, p)

    # ------------------------------------------------------------------ 状态
    @property
    def model_ready(self):
        md = self.model_dir
        return (os.path.isfile(os.path.join(self.lib_dir, "sherpa-onnx-c-api.dll"))
                and os.path.isfile(os.path.join(md, "model-steps-3.onnx"))
                and os.path.isfile(os.path.join(md, "lexicon.txt"))
                and os.path.isfile(os.path.join(md, "tokens.txt"))
                and os.path.isdir(os.path.join(md, "dict"))
                and os.path.isfile(self.vocoder_path))

    @property
    def enabled(self):
        if self.provider == "sherpa":
            return self.model_ready or (self.fallback_sapi and os.name == "nt")
        return os.name == "nt"

    def status(self):
        st = {"provider": self.provider, "enabled": self.enabled, "last_error": self.last_error,
              "offline": True, "speed": self.speed, "last_backend": self.last_backend}
        if self.provider == "sherpa":
            st.update({
                "engine": "sherpa-onnx %s" % SHERPA_VERSION,
                "model": MODEL_NAME,
                "model_ready": self.model_ready,
                "loaded": bool(self._sherpa),
                "sample_rate": self._sherpa.sample_rate if self._sherpa else None,
                "fallback": "sapi" if self.fallback_sapi and os.name == "nt" else "",
            })
        else:
            st.update({"engine": "Windows SAPI (System.Speech)", "model": "系统中文语音",
                       "loaded": True})
        return st

    # ------------------------------------------------------------------ sherpa-onnx
    def _get_sherpa(self):
        if self._sherpa is not None:
            return self._sherpa
        with self._load_lock:
            if self._sherpa is not None:
                return self._sherpa
            try:
                self._sherpa = SherpaTts(self.lib_dir, self.model_dir, self.vocoder_path,
                                         num_threads=self.num_threads)
                self._sherpa_error = ""
            except Exception as e:
                self._sherpa_error = str(e)[:200]
                raise
            return self._sherpa

    def warm(self):
        """预加载模型（后台线程调用，失败不抛异常）。"""
        if self.provider != "sherpa" or not self.model_ready:
            return False
        try:
            self._get_sherpa()
            return True
        except Exception as e:
            self.last_error = self._sherpa_error or str(e)[:160]
            return False

    # ------------------------------------------------------------------ 合成
    def synthesize(self, text, rate=0):
        """把文本合成为 wav 并写入磁盘缓存，返回 wav 路径；失败返回 None。"""
        text = clean_text(text)
        if not text:
            return None
        try:
            rate = int(rate or 0)
        except (TypeError, ValueError):
            rate = 0
        if rate:
            speed = max(0.6, min(1.8, self.speed * (1.0 + 0.08 * rate)))
        else:
            speed = self.speed
        os.makedirs(self.cache_dir, exist_ok=True)
        if self.provider == "sherpa" and self.model_ready:
            key = hashlib.sha256(("%s|%d|%.3f|%s" % (CACHE_TAG, self.sid, speed, text))
                                 .encode("utf-8")).hexdigest()[:32]
        else:
            key = hashlib.sha256(("sapi|%d|%s" % (rate, text)).encode("utf-8")).hexdigest()[:32]
        out = os.path.join(self.cache_dir, key + ".wav")
        if os.path.isfile(out) and os.path.getsize(out) > 100:
            return out
        with self._gen_lock:
            if os.path.isfile(out) and os.path.getsize(out) > 100:
                return out
            if self.provider == "sherpa":
                if self.model_ready:
                    try:
                        model = self._get_sherpa()
                        pcm, sr = model.generate(text, speed=speed, sid=self.sid)
                        if len(pcm) > 0 and sr > 0:
                            tmp = out + ".part"
                            with wave.open(tmp, "wb") as wf:
                                wf.setnchannels(1)
                                wf.setsampwidth(2)
                                wf.setframerate(sr)
                                wf.writeframes(pcm.tobytes())
                            os.replace(tmp, out)
                            self.last_error = ""
                            self.last_backend = "sherpa"
                            return out
                        self.last_error = "语音朗读合成结果为空"
                    except Exception as e:
                        self.last_error = str(e)[:160]
                else:
                    self.last_error = self._sherpa_error or "缺少语音朗读模型：请确认 runtime/sherpa-onnx-v1.11.5 与 models/matcha-icefall-zh-baker 存在"
                if not (self.fallback_sapi and os.name == "nt"):
                    return None
            if os.name == "nt" and self._synthesize_sapi(text, rate, out):
                self.last_backend = "sapi"
                return out
            return None
        return None

    def _synthesize_sapi(self, text, rate, out):
        """Windows 自带 System.Speech 兜底合成。"""
        out_b64 = base64.b64encode(out.encode("utf-8")).decode("ascii")
        txt_b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
        script = (
            "$out=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s'));"
            "$txt=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s'));"
            "Add-Type -AssemblyName System.Speech;"
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            "$v=$s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'zh-CN*' } | Select-Object -First 1;"
            "if($v){$s.SelectVoice($v.VoiceInfo.Name)};"
            "$s.Rate=%d;$s.SetOutputToWaveFile($out);$s.Speak($txt);$s.Dispose();"
        ) % (out_b64, txt_b64, max(-10, min(10, int(rate or 0))))
        try:
            kw = {}
            if os.name == "nt":
                kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.run(
                [_powershell_exe(), "-NoProfile", "-NonInteractive", "-Command", script],
                timeout=30, capture_output=True, **kw
            )
        except Exception as e:
            self.last_error = ("系统语音失败：" + str(e))[:160]
            return False
        if os.path.isfile(out) and os.path.getsize(out) > 100:
            return True
        self.last_error = self.last_error or "本机语音朗读暂不可用"
        return False