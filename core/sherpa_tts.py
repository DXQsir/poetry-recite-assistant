# -*- coding: utf-8 -*-
"""sherpa-onnx 离线语音朗读（本机运行，不联网、不调用任何付费接口）。

- 引擎：sherpa-onnx 1.11.5（k2-fsa 官方预编译 win-x64 动态库，含 TTS 能力）
        runtime/sherpa-onnx-v1.11.5/lib/sherpa-onnx-c-api.dll
- 模型：Matcha-TTS 中文女声（icefall zh-baker，flow-matching 声学模型）
        models/matcha-icefall-zh-baker/model-steps-3.onnx + lexicon.txt + tokens.txt + dict/
        声码器：models/vocos-22khz-univ.onnx（Vocos，22.05kHz）

与 core/sherpa_asr.py 一样，用 ctypes 直接调用 C API，结构体布局与
1.11.5 的 include/sherpa-onnx/c-api/c-api.h 一一对应。
"""
import array
import ctypes
import os
import threading

from core.sherpa_asr import _narrow

SHERPA_VERSION = "1.11.5"
MODEL_NAME = "Matcha-TTS zh-baker + Vocos 22kHz"
RECOMMENDED_LIB = os.path.join("runtime", "sherpa-onnx-v1.11.5", "lib")
RECOMMENDED_MODEL = os.path.join("models", "matcha-icefall-zh-baker")
RECOMMENDED_VOCODER = os.path.join("models", "vocos-22khz-univ.onnx")

c_int32 = ctypes.c_int32
c_float = ctypes.c_float
c_char_p = ctypes.c_char_p


class _VitsModelConfig(ctypes.Structure):
    _fields_ = [
        ("model", c_char_p), ("lexicon", c_char_p), ("tokens", c_char_p),
        ("data_dir", c_char_p),
        ("noise_scale", c_float), ("noise_scale_w", c_float), ("length_scale", c_float),
        ("dict_dir", c_char_p),
    ]


class _MatchaModelConfig(ctypes.Structure):
    _fields_ = [
        ("acoustic_model", c_char_p), ("vocoder", c_char_p), ("lexicon", c_char_p),
        ("tokens", c_char_p), ("data_dir", c_char_p),
        ("noise_scale", c_float), ("length_scale", c_float), ("dict_dir", c_char_p),
    ]


class _KokoroModelConfig(ctypes.Structure):
    _fields_ = [
        ("model", c_char_p), ("voices", c_char_p), ("tokens", c_char_p),
        ("data_dir", c_char_p), ("length_scale", c_float),
        ("dict_dir", c_char_p), ("lexicon", c_char_p),
    ]


class _TtsModelConfig(ctypes.Structure):
    _fields_ = [
        ("vits", _VitsModelConfig),
        ("num_threads", c_int32),
        ("debug", c_int32),
        ("provider", c_char_p),
        ("matcha", _MatchaModelConfig),
        ("kokoro", _KokoroModelConfig),
    ]


class _OfflineTtsConfig(ctypes.Structure):
    _fields_ = [
        ("model", _TtsModelConfig),
        ("rule_fsts", c_char_p),
        ("max_num_sentences", c_int32),
        ("rule_fars", c_char_p),
        ("silence_scale", c_float),
    ]


class _GeneratedAudio(ctypes.Structure):
    _fields_ = [
        ("samples", ctypes.POINTER(c_float)),
        ("n", c_int32),
        ("sample_rate", c_int32),
    ]


def _bind(dll):
    dll.SherpaOnnxCreateOfflineTts.argtypes = [ctypes.POINTER(_OfflineTtsConfig)]
    dll.SherpaOnnxCreateOfflineTts.restype = ctypes.c_void_p
    dll.SherpaOnnxDestroyOfflineTts.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxDestroyOfflineTts.restype = None
    dll.SherpaOnnxOfflineTtsSampleRate.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxOfflineTtsSampleRate.restype = c_int32
    dll.SherpaOnnxOfflineTtsNumSpeakers.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxOfflineTtsNumSpeakers.restype = c_int32
    dll.SherpaOnnxOfflineTtsGenerate.argtypes = [ctypes.c_void_p, c_char_p, c_int32, c_float]
    dll.SherpaOnnxOfflineTtsGenerate.restype = ctypes.POINTER(_GeneratedAudio)
    dll.SherpaOnnxDestroyOfflineTtsGeneratedAudio.argtypes = [ctypes.POINTER(_GeneratedAudio)]
    dll.SherpaOnnxDestroyOfflineTtsGeneratedAudio.restype = None
    return dll


class SherpaTts:
    """Matcha-TTS zh-baker 离线朗读器，线程安全（内部串行合成）。"""

    def __init__(self, lib_dir, model_dir, vocoder_path=None, num_threads=2,
                 rule_fsts=None, debug=False):
        self.lib_dir = os.path.abspath(lib_dir)
        self.model_dir = os.path.abspath(model_dir)
        self.vocoder_path = os.path.abspath(vocoder_path or os.path.join(
            os.path.dirname(self.model_dir), "vocos-22khz-univ.onnx"))
        self.model_path = os.path.join(self.model_dir, "model-steps-3.onnx")
        self.lexicon_path = os.path.join(self.model_dir, "lexicon.txt")
        self.tokens_path = os.path.join(self.model_dir, "tokens.txt")
        self.dict_dir = os.path.join(self.model_dir, "dict")
        dll_path = os.path.join(self.lib_dir, "sherpa-onnx-c-api.dll")
        for p in (dll_path, self.model_path, self.lexicon_path, self.tokens_path,
                  self.vocoder_path):
            if not os.path.isfile(p):
                raise RuntimeError("缺少语音朗读模型文件：%s" % p)
        if not os.path.isdir(self.dict_dir):
            raise RuntimeError("缺少语音朗读词典目录：%s" % self.dict_dir)
        if rule_fsts is None:
            rule_fsts = [os.path.join(self.model_dir, x)
                         for x in ("phone.fst", "date.fst", "number.fst")]
        self.rule_fsts = [os.path.abspath(p) for p in rule_fsts if p and os.path.isfile(p)]
        if os.name == "nt" and hasattr(os, "add_dll_directory"):
            os.add_dll_directory(self.lib_dir)
        self._dll = _bind(ctypes.CDLL(dll_path))
        self._lock = threading.Lock()
        self._refs = []

        def keep(b):
            self._refs.append(b)
            return b

        cfg = _OfflineTtsConfig()
        cfg.model.matcha.acoustic_model = keep(_narrow(self.model_path))
        cfg.model.matcha.vocoder = keep(_narrow(self.vocoder_path))
        cfg.model.matcha.lexicon = keep(_narrow(self.lexicon_path))
        cfg.model.matcha.tokens = keep(_narrow(self.tokens_path))
        cfg.model.matcha.data_dir = keep(b"")
        cfg.model.matcha.noise_scale = 0.667
        cfg.model.matcha.length_scale = 1.0
        cfg.model.matcha.dict_dir = keep(_narrow(self.dict_dir))
        # vits / kokoro 留空
        cfg.model.vits.model = keep(b"")
        cfg.model.vits.lexicon = keep(b"")
        cfg.model.vits.tokens = keep(b"")
        cfg.model.vits.data_dir = keep(b"")
        cfg.model.vits.noise_scale = 0.0
        cfg.model.vits.noise_scale_w = 0.0
        cfg.model.vits.length_scale = 0.0
        cfg.model.vits.dict_dir = keep(b"")
        cfg.model.kokoro.model = keep(b"")
        cfg.model.kokoro.voices = keep(b"")
        cfg.model.kokoro.tokens = keep(b"")
        cfg.model.kokoro.data_dir = keep(b"")
        cfg.model.kokoro.length_scale = 0.0
        cfg.model.kokoro.dict_dir = keep(b"")
        cfg.model.kokoro.lexicon = keep(b"")
        cfg.model.num_threads = int(num_threads)
        cfg.model.debug = 1 if debug else 0
        cfg.model.provider = keep(b"cpu")
        cfg.rule_fsts = keep(b",".join(_narrow(p) for p in self.rule_fsts))
        cfg.max_num_sentences = 1
        cfg.rule_fars = keep(b"")
        cfg.silence_scale = 0.2
        self._cfg = cfg
        handle = self._dll.SherpaOnnxCreateOfflineTts(ctypes.byref(cfg))
        if not handle:
            raise RuntimeError("sherpa-onnx 朗读模型初始化失败（模型文件可能损坏）")
        self._handle = handle
        self.sample_rate = int(self._dll.SherpaOnnxOfflineTtsSampleRate(handle))
        self.num_speakers = int(self._dll.SherpaOnnxOfflineTtsNumSpeakers(handle))

    def generate(self, text, speed=1.0, sid=0):
        """合成一段文本，返回 (array('h') 16bit 单声道 PCM, sample_rate)。"""
        text = str(text or "").strip()
        if not text:
            return array.array("h"), self.sample_rate
        dll = self._dll
        with self._lock:
            ptr = dll.SherpaOnnxOfflineTtsGenerate(
                self._handle, text.encode("utf-8"), int(sid), c_float(speed))
            if not ptr:
                raise RuntimeError("语音朗读合成失败")
            try:
                audio = ptr.contents
                n = int(audio.n)
                sr = int(audio.sample_rate)
                if n <= 0 or not audio.samples:
                    return array.array("h"), sr
                buf = ctypes.cast(audio.samples, ctypes.POINTER(c_float * n)).contents
                pcm = array.array("h", (
                    -32768 if v <= -1.0 else (32767 if v >= 1.0 else int(v * 32767.0))
                    for v in buf
                ))
                return pcm, sr
            finally:
                dll.SherpaOnnxDestroyOfflineTtsGeneratedAudio(ptr)

    def close(self):
        h = getattr(self, "_handle", None)
        if h:
            try:
                self._dll.SherpaOnnxDestroyOfflineTts(h)
            except Exception:
                pass
            self._handle = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass