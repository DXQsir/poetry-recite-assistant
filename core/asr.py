# -*- coding: utf-8 -*-
"""语音识别适配层。

默认方案（本地离线，免费，不联网）：
    sherpa-onnx 1.11.5 + Paraformer-zh-small（int8）离线模型，本机 CPU 直接识别，
    小程序端（/api/asr、/api/transcribe）与网页端 /api/asr 都走这里。

可选方案：
    provider = "baidu" 时仍可走百度短语音识别（需在 data/config.local.json 配 ak/sk）；
    provider = "browser" 时后端不启用识别（网页端用浏览器 Web Speech API）。

配置项（data/config.json → asr）：
    provider      "sherpa"（默认）| "baidu" | "browser"
    lib_dir       sherpa-onnx 动态库目录，默认 runtime/sherpa-onnx-v1.11.5/lib
    model_dir     Paraformer 模型目录，默认 models/paraformer-zh-small
    num_threads   解码线程数，默认 2
"""
import array
import base64
import io
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import wave

from core.config import load_config
from core.sherpa_asr import (
    MODEL_NAME,
    RECOMMENDED_LIB,
    RECOMMENDED_MODEL,
    SHERPA_VERSION,
    SherpaParaformer,
    pcm16_to_float,
)

TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
ASR_URL = "https://vop.baidu.com/server_api"


def _ffmpeg_to_wav(raw, fmt="bin"):
    """用 ffmpeg 把任意音频转成 16k 单声道 16bit wav 字节。"""
    from core.media import _ffmpeg  # 延迟导入，避免循环依赖

    ext = "." + str(fmt or "bin").strip(". ").lower()
    if ext not in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".amr",
                   ".opus", ".wma", ".mp4", ".pcm", ".silk", ".bin"):
        ext = ".bin"
    tmpdir = tempfile.mkdtemp(prefix="ss_asr_")
    try:
        src = os.path.join(tmpdir, "input" + ext)
        dst = os.path.join(tmpdir, "out.wav")
        with open(src, "wb") as f:
            f.write(raw)
        cmd = [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", src,
               "-vn", "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", dst]
        kw = {}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(cmd, capture_output=True, timeout=90, **kw)
        if r.returncode != 0 or not os.path.isfile(dst) or os.path.getsize(dst) < 44:
            err = r.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError("音频无法解析：" + (err[:80] or "格式不支持"))
        with open(dst, "rb") as f:
            return f.read()
    finally:
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass


def decode_audio(raw, fmt="wav", rate=16000):
    """音频字节 → (array('f') 浮点样本[-1,1], 采样率)。优先直接解析 WAV，其余走 ffmpeg。"""
    if raw[:4] == b"RIFF":
        try:
            with wave.open(io.BytesIO(raw), "rb") as wf:
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                sr = wf.getframerate() or rate
                frames = wf.readframes(wf.getnframes())
            if sw == 2 and ch == 1:
                return pcm16_to_float(frames), sr
            if sw == 2 and ch == 2:
                arr = array.array("h")
                arr.frombytes(frames[: len(frames) // 4 * 4])
                mono = array.array("h", ((arr[i] + arr[i + 1]) // 2 for i in range(0, len(arr), 2)))
                return pcm16_to_float(mono.tobytes()), sr
        except Exception:
            pass
    if fmt in ("pcm", "raw", "s16le"):
        return pcm16_to_float(raw), int(rate or 16000)
    wav = _ffmpeg_to_wav(raw, fmt)
    with wave.open(io.BytesIO(wav), "rb") as wf:
        sr = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    return pcm16_to_float(frames), sr


class Asr:
    def __init__(self, root):
        cfg = load_config(root)
        asr = cfg.get("asr") or {}
        self.root = root
        self.provider = (asr.get("provider") or "sherpa").strip().lower()
        # —— 百度短语音（可选，旧方案保留）——
        self.ak = os.environ.get("BAIDU_ASR_AK") or asr.get("ak") or ""
        self.sk = os.environ.get("BAIDU_ASR_SK") or asr.get("sk") or ""
        self.dev_pid = int(asr.get("dev_pid") or 1537)
        self.timeout = float(asr.get("timeout") or 20)
        self.token = ""
        self.token_expire = 0
        # —— sherpa-onnx 本地离线模型（默认）——
        lib_dir = asr.get("lib_dir") or RECOMMENDED_LIB
        model_dir = asr.get("model_dir") or RECOMMENDED_MODEL
        self.lib_dir = lib_dir if os.path.isabs(lib_dir) else os.path.join(root, lib_dir)
        self.model_dir = model_dir if os.path.isabs(model_dir) else os.path.join(root, model_dir)
        self.num_threads = int(asr.get("num_threads") or 2)
        self._sherpa = None
        self._sherpa_error = ""
        self._sherpa_lock = threading.Lock()

        self.last_error = ""
        self.lock = threading.Lock()

    # ------------------------------------------------------------------ 状态
    @property
    def enabled(self):
        if self.provider == "sherpa":
            return (os.path.isfile(os.path.join(self.lib_dir, "sherpa-onnx-c-api.dll"))
                    and os.path.isfile(os.path.join(self.model_dir, "model.int8.onnx"))
                    and os.path.isfile(os.path.join(self.model_dir, "tokens.txt")))
        if self.provider == "baidu":
            return bool(self.ak and self.sk)
        return False

    def status(self):
        st = {"provider": self.provider, "enabled": self.enabled, "last_error": self.last_error}
        if self.provider == "sherpa":
            st.update({
                "engine": "sherpa-onnx %s" % SHERPA_VERSION,
                "model": MODEL_NAME,
                "loaded": bool(self._sherpa),
                "offline": True,
            })
        elif self.provider == "baidu":
            st.update({"engine": "baidu short speech", "model": "dev_pid %d" % self.dev_pid,
                       "offline": False})
        return st

    # ------------------------------------------------------------------ sherpa-onnx
    def _get_sherpa(self):
        if self._sherpa is not None:
            return self._sherpa
        with self._sherpa_lock:
            if self._sherpa is not None:
                return self._sherpa
            try:
                self._sherpa = SherpaParaformer(self.lib_dir, self.model_dir, self.num_threads)
                self._sherpa_error = ""
            except Exception as e:
                self._sherpa_error = str(e)[:200]
                raise
            return self._sherpa

    def _recognize_sherpa(self, audio_base64, fmt="wav", rate=16000):
        if not self.enabled:
            return None, "语音识别模型缺失：请确认 runtime/sherpa-onnx-v1.11.5 与 models/paraformer-zh-small 存在"
        try:
            raw = base64.b64decode(audio_base64)
        except Exception:
            return None, "音频数据无效"
        if not raw:
            return None, "音频为空"
        try:
            samples, sr = decode_audio(raw, fmt, rate)
        except Exception as e:
            self.last_error = str(e)[:160]
            return None, self.last_error
        if len(samples) < int(sr or 16000) * 0.1:
            self.last_error = "音频太短了"
            return None, self.last_error
        try:
            model = self._get_sherpa()
            text = model.decode(samples, sr)
        except Exception as e:
            self.last_error = str(e)[:160]
            return None, self.last_error
        if not text:
            self.last_error = "没有识别到内容"
            return None, self.last_error
        self.last_error = ""
        return text, None

    # ------------------------------------------------------------------ 百度（可选）
    def _access_token(self):
        if self.token and time.time() < self.token_expire:
            return self.token
        query = urllib.parse.urlencode({"grant_type": "client_credentials",
                                        "client_id": self.ak, "client_secret": self.sk})
        with urllib.request.urlopen(TOKEN_URL + "?" + query, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        token = data.get("access_token")
        if not token:
            raise RuntimeError(data.get("error_description") or "获取语音识别 token 失败")
        self.token = token
        self.token_expire = time.time() + int(data.get("expires_in") or 2592000) - 60
        return token

    def _recognize_baidu(self, audio_base64, fmt="mp3", rate=16000):
        if not (self.ak and self.sk):
            return None, "未配置语音识别服务"
        try:
            with self.lock:
                token = self._access_token()
            payload = {
                "format": fmt, "rate": rate, "channel": 1, "cuid": "shisong-local",
                "dev_pid": self.dev_pid,
                "token": token, "speech": audio_base64, "len": len(base64.b64decode(audio_base64)),
            }
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(ASR_URL, data=body, method="POST")
            req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("err_no") not in (0, None):
                self.last_error = "识别失败：%s" % data.get("err_msg")
                return None, self.last_error
            text = "".join(data.get("result") or []).strip()
            if not text:
                self.last_error = "没有识别到内容"
                return None, self.last_error
            self.last_error = ""
            return text, None
        except Exception as e:
            self.last_error = str(e)[:160]
            return None, self.last_error

    # ------------------------------------------------------------------ 统一入口
    def recognize(self, audio_base64, fmt="mp3", rate=16000):
        """返回 (文本, 错误)。"""
        if self.provider == "sherpa":
            return self._recognize_sherpa(audio_base64, fmt, rate)
        if self.provider == "baidu":
            return self._recognize_baidu(audio_base64, fmt, rate)
        return None, "未配置语音识别服务"