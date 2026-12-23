# -*- coding: utf-8 -*-
"""sherpa-onnx 离线语音识别（本机运行，不联网、不调用任何付费接口）。

- 引擎：sherpa-onnx 1.11.5（k2-fsa 官方预编译 win-x64 动态库）
        runtime/sherpa-onnx-v1.11.5/lib/sherpa-onnx-c-api.dll
- 模型：Paraformer-zh-small（int8 量化）
        models/paraformer-zh-small/model.int8.onnx + tokens.txt

项目运行在 Python 3.15 上，sherpa-onnx 1.11.5 没有对应版本的 Python wheel，
因此这里用 ctypes 直接调用其 C API（动态库与 Python 版本无关）。结构体布局
与 1.11.5 的 include/sherpa-onnx/c-api/c-api.h 一一对应。
"""
import array
import ctypes
import os
import threading

SHERPA_VERSION = "1.11.5"
MODEL_NAME = "Paraformer-zh-small (int8)"
RECOMMENDED_LIB = os.path.join("runtime", "sherpa-onnx-v1.11.5", "lib")
RECOMMENDED_MODEL = os.path.join("models", "paraformer-zh-small")

c_int32 = ctypes.c_int32
c_float = ctypes.c_float
c_char_p = ctypes.c_char_p


class _FeatureConfig(ctypes.Structure):
    _fields_ = [("sample_rate", c_int32), ("feature_dim", c_int32)]


class _TransducerModelConfig(ctypes.Structure):
    _fields_ = [("encoder", c_char_p), ("decoder", c_char_p), ("joiner", c_char_p)]


class _ParaformerModelConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p)]


class _NemoEncDecCtcModelConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p)]


class _WhisperModelConfig(ctypes.Structure):
    _fields_ = [("encoder", c_char_p), ("decoder", c_char_p), ("language", c_char_p),
                ("task", c_char_p), ("tail_paddings", c_int32)]


class _TdnnModelConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p)]


class _OfflineLMConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p), ("scale", c_float)]


class _SenseVoiceModelConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p), ("language", c_char_p), ("use_itn", c_int32)]


class _MoonshineModelConfig(ctypes.Structure):
    _fields_ = [("preprocessor", c_char_p), ("encoder", c_char_p),
                ("uncached_decoder", c_char_p), ("cached_decoder", c_char_p)]


class _FireRedAsrModelConfig(ctypes.Structure):
    _fields_ = [("encoder", c_char_p), ("decoder", c_char_p)]


class _DolphinModelConfig(ctypes.Structure):
    _fields_ = [("model", c_char_p)]


class _OfflineModelConfig(ctypes.Structure):
    _fields_ = [
        ("transducer", _TransducerModelConfig),
        ("paraformer", _ParaformerModelConfig),
        ("nemo_ctc", _NemoEncDecCtcModelConfig),
        ("whisper", _WhisperModelConfig),
        ("tdnn", _TdnnModelConfig),
        ("tokens", c_char_p),
        ("num_threads", c_int32),
        ("debug", c_int32),
        ("provider", c_char_p),
        ("model_type", c_char_p),
        ("modeling_unit", c_char_p),
        ("bpe_vocab", c_char_p),
        ("telespeech_ctc", c_char_p),
        ("sense_voice", _SenseVoiceModelConfig),
        ("moonshine", _MoonshineModelConfig),
        ("fire_red_asr", _FireRedAsrModelConfig),
        ("dolphin", _DolphinModelConfig),
    ]


class _HomophoneReplacerConfig(ctypes.Structure):
    _fields_ = [("dict_dir", c_char_p), ("lexicon", c_char_p), ("rule_fsts", c_char_p)]


class _OfflineRecognizerConfig(ctypes.Structure):
    _fields_ = [
        ("feat_config", _FeatureConfig),
        ("model_config", _OfflineModelConfig),
        ("lm_config", _OfflineLMConfig),
        ("decoding_method", c_char_p),
        ("max_active_paths", c_int32),
        ("hotwords_file", c_char_p),
        ("hotwords_score", c_float),
        ("rule_fsts", c_char_p),
        ("rule_fars", c_char_p),
        ("blank_penalty", c_float),
        ("hr", _HomophoneReplacerConfig),
    ]


class _RecognizerResult(ctypes.Structure):
    _fields_ = [
        ("text", c_char_p),
        ("timestamps", ctypes.POINTER(c_float)),
        ("count", c_int32),
        ("tokens", c_char_p),
        ("tokens_arr", ctypes.POINTER(c_char_p)),
        ("json", c_char_p),
    ]


def _bind(dll):
    dll.SherpaOnnxCreateOfflineRecognizer.argtypes = [ctypes.POINTER(_OfflineRecognizerConfig)]
    dll.SherpaOnnxCreateOfflineRecognizer.restype = ctypes.c_void_p
    dll.SherpaOnnxDestroyOfflineRecognizer.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxDestroyOfflineRecognizer.restype = None
    dll.SherpaOnnxCreateOfflineStream.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxCreateOfflineStream.restype = ctypes.c_void_p
    dll.SherpaOnnxDestroyOfflineStream.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxDestroyOfflineStream.restype = None
    dll.SherpaOnnxAcceptWaveformOffline.argtypes = [ctypes.c_void_p, c_int32,
                                                     ctypes.POINTER(c_float), c_int32]
    dll.SherpaOnnxAcceptWaveformOffline.restype = None
    dll.SherpaOnnxDecodeOfflineStream.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    dll.SherpaOnnxDecodeOfflineStream.restype = None
    dll.SherpaOnnxGetOfflineStreamResult.argtypes = [ctypes.c_void_p]
    dll.SherpaOnnxGetOfflineStreamResult.restype = ctypes.POINTER(_RecognizerResult)
    dll.SherpaOnnxDestroyOfflineRecognizerResult.argtypes = [ctypes.POINTER(_RecognizerResult)]
    dll.SherpaOnnxDestroyOfflineRecognizerResult.restype = None
    return dll


def _narrow(path, short=False):
    """把路径转成传给 sherpa-onnx C 接口的窄字符串。

    sherpa-onnx 的 C 接口用 std::string 打开模型文件，Windows 上 MSVC 的
    std::ifstream 按系统 ANSI 代码页（中文系统为 GBK）解释，直接传 UTF-8 时
    含中文的路径（如 D:\\毕设-背诵助手\\...）会找不到文件，因此这里按 mbcs 编码。
    """
    p = os.path.abspath(path)
    if os.name == "nt" and short:
        p = _short_path(p)
    if os.name == "nt":
        try:
            return p.encode("mbcs", "replace")
        except Exception:
            return p.encode("gbk", "replace")
    return p.encode("utf-8")


def _short_path(path):
    """Windows 下把含中文的路径转成 8.3 短路径（纯 ASCII）。

    sherpa-onnx 的 C 接口用窄字符串（std::string）打开模型文件，Windows 上会按
    ANSI 代码页解释，含中文的路径（如 D:\\毕设-背诵助手\\...）会找不到文件；
    传入 8.3 短路径即可绕过。
    """
    if os.name != "nt":
        return path
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetShortPathNameW(os.path.abspath(path), buf, 1024)
        if n and buf.value:
            return buf.value
    except Exception:
        pass
    return path


class SherpaParaformer:
    """Paraformer-zh-small(int8) 离线识别器，线程安全（内部串行解码）。"""

    def __init__(self, lib_dir, model_dir, num_threads=2, debug=False):
        self.lib_dir = os.path.abspath(lib_dir)
        self.model_dir = os.path.abspath(model_dir)
        self.model_path = os.path.join(self.model_dir, "model.int8.onnx")
        self.tokens_path = os.path.join(self.model_dir, "tokens.txt")
        dll_path = os.path.join(self.lib_dir, "sherpa-onnx-c-api.dll")
        for p in (dll_path, self.model_path, self.tokens_path):
            if not os.path.isfile(p):
                raise RuntimeError("缺少语音识别模型文件：%s" % p)
        if os.name == "nt" and hasattr(os, "add_dll_directory"):
            # 让 sherpa-onnx-c-api.dll 能加载同目录的 onnxruntime.dll
            os.add_dll_directory(self.lib_dir)
        self._dll = _bind(ctypes.CDLL(dll_path))
        self._lock = threading.Lock()
        self._refs = []  # 保持传给 C 结构体的字符串常驻，防止被回收

        def keep(b):
            self._refs.append(b)
            return b

        cfg = _OfflineRecognizerConfig()
        cfg.feat_config.sample_rate = 16000
        cfg.feat_config.feature_dim = 80
        cfg.model_config.paraformer.model = keep(_narrow(self.model_path))
        cfg.model_config.tokens = keep(_narrow(self.tokens_path))
        cfg.model_config.num_threads = int(num_threads)
        cfg.model_config.debug = 1 if debug else 0
        cfg.model_config.provider = keep(b"cpu")
        cfg.model_config.model_type = keep(b"paraformer")
        cfg.lm_config.model = keep(b"")
        cfg.lm_config.scale = 1.0
        cfg.decoding_method = keep(b"greedy_search")
        cfg.max_active_paths = 4
        cfg.hotwords_file = keep(b"")
        cfg.hotwords_score = 1.5
        cfg.rule_fsts = keep(b"")
        cfg.rule_fars = keep(b"")
        cfg.blank_penalty = 0.0
        cfg.hr.dict_dir = keep(b"")
        cfg.hr.lexicon = keep(b"")
        cfg.hr.rule_fsts = keep(b"")
        self._cfg = cfg
        handle = self._dll.SherpaOnnxCreateOfflineRecognizer(ctypes.byref(cfg))
        if not handle:
            raise RuntimeError("sherpa-onnx 识别器初始化失败（模型文件可能损坏）")
        self._handle = handle

    def decode(self, samples, sample_rate=16000):
        """samples: array('f') / ctypes float 数组 / Python 浮点序列，范围 [-1, 1]。"""
        n = len(samples)
        if n <= 0:
            return ""
        if not isinstance(samples, ctypes.Array):
            buf = (c_float * n)(*samples)
        else:
            buf = samples
        dll = self._dll
        with self._lock:
            stream = dll.SherpaOnnxCreateOfflineStream(self._handle)
            if not stream:
                raise RuntimeError("创建音频流失败")
            try:
                dll.SherpaOnnxAcceptWaveformOffline(stream, int(sample_rate), buf, n)
                dll.SherpaOnnxDecodeOfflineStream(self._handle, stream)
                res = dll.SherpaOnnxGetOfflineStreamResult(stream)
                text = ""
                if res:
                    try:
                        raw = res.contents.text
                        text = raw.decode("utf-8", "replace").strip() if raw else ""
                    finally:
                        dll.SherpaOnnxDestroyOfflineRecognizerResult(res)
                return text
            finally:
                dll.SherpaOnnxDestroyOfflineStream(stream)

    def close(self):
        h = getattr(self, "_handle", None)
        if h:
            try:
                self._dll.SherpaOnnxDestroyOfflineRecognizer(h)
            except Exception:
                pass
            self._handle = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def pcm16_to_float(pcm_bytes):
    """16bit 小端单声道 PCM → array('f')（[-1, 1]）。"""
    pcm = array.array("h")
    pcm.frombytes(pcm_bytes[: len(pcm_bytes) // 2 * 2])
    return array.array("f", (v / 32768.0 for v in pcm))