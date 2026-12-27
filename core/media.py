# -*- coding: utf-8 -*-
"""上传音频转文字：ffmpeg 统一转 16k 单声道 WAV，再分段送本地离线语音识别（sherpa-onnx Paraformer）。"""
import base64
import glob
import io
import os
import shutil
import subprocess
import tempfile
import wave

CHUNK_SECONDS = 55
MAX_SECONDS = 300


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    # 隐藏后台 / 服务方式启动时 PATH 可能被裁剪，回退到常见安装位置
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(ROOT, "runtime", "ffmpeg"),
        os.path.join(ROOT, "runtime"),
        os.path.join(local, "Microsoft", "WinGet", "Packages"),
        r"C:\Program Files\ffmpeg\bin",
        r"C:\ffmpeg\bin",
    ]
    for base in candidates:
        if not base or not os.path.isdir(base):
            continue
        hits = glob.glob(os.path.join(base, "**", "ffmpeg.exe"), recursive=True)
        if hits:
            return hits[0]
    raise RuntimeError("本机未安装 ffmpeg，无法转换音频文件")


def _write_wav_bytes(frames, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(frames)
    return buf.getvalue()


def transcribe_audio(raw, filename, asr):
    """返回 (text, duration_seconds, error)。"""
    if not raw:
        return None, 0, "音频为空"
    if not asr or not asr.enabled:
        return None, 0, "未配置语音识别服务，无法识别上传的音频"
    ext = os.path.splitext(str(filename or ""))[1].lower()
    if ext not in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".amr", ".opus", ".wma", ".mp4"):
        ext = ".bin"
    tmpdir = tempfile.mkdtemp(prefix="ss_audio_")
    src = os.path.join(tmpdir, "input" + ext)
    dst = os.path.join(tmpdir, "out.wav")
    try:
        with open(src, "wb") as f:
            f.write(raw)
        cmd = [_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", src,
               "-vn", "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", dst]
        kw = {}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=90, **kw)
        except subprocess.TimeoutExpired:
            return None, 0, "音频转换超时，请换一个更短的音频"
        if r.returncode != 0 or not os.path.isfile(dst) or os.path.getsize(dst) < 100:
            err = r.stderr.decode("utf-8", errors="replace").strip()
            return None, 0, "音频无法解析：" + (err[:70] or "请确认文件是常见音频格式")
        with wave.open(dst, "rb") as wf:
            rate = wf.getframerate()
            channels = wf.getnchannels()
            frames = wf.readframes(wf.getnframes())
        if channels != 1 or rate != 16000:
            rate = rate or 16000
        duration = round(len(frames) / 2 / float(rate or 16000), 1)
        if duration < 0.3:
            return None, duration, "音频太短了，请上传至少 1 秒的背诵音频"
        if duration > MAX_SECONDS:
            return None, duration, "音频最长支持 5 分钟，请裁剪后再上传"
        # 按 55 秒切片，逐段识别（短段解码更快，长音频也不会爆内存）
        chunk_bytes = CHUNK_SECONDS * rate * 2
        pieces = [frames[i:i + chunk_bytes] for i in range(0, len(frames), chunk_bytes)] or [frames]
        texts = []
        for piece in pieces:
            buf = _write_wav_bytes(piece, rate)
            b64 = base64.b64encode(buf).decode("ascii")
            text, err = asr.recognize(b64, "wav", rate)
            if err:
                if texts:
                    break
                return None, duration, err
            if text:
                texts.append(text.strip())
        full = "".join(texts).strip()
        if not full:
            return None, duration, "没有识别到内容，请确认音频清晰"
        return full, duration, None
    except Exception as e:
        return None, 0, str(e)[:100]
    finally:
        try:
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass