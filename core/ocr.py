# -*- coding: utf-8 -*-
"""文件/图片文字识别：图片走 Windows 自带中文 OCR，PDF / Word / 文本直接提取。"""
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OCR_SCRIPT = os.path.join(ROOT, "scripts", "win_ocr.ps1")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff", ".heic"}
CJK_GAP = re.compile(r"(?<=[\u4e00-\u9fa5])\s+(?=[\u4e00-\u9fa5])")


def _powershell():
    ps = shutil.which("powershell")
    if ps:
        return ps
    # PATH 被裁剪时回退到系统自带 PowerShell 绝对路径
    return r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def clean_ocr_text(text):
    """整理 OCR 结果：去掉中文字符间多余空格，保留换行。"""
    lines = []
    for raw in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        line = CJK_GAP.sub("", line)
        line = re.sub(r"(?<=[\u4e00-\u9fa5，。！？；：、])\s+(?=[\u4e00-\u9fa5，。！？；：、])", "", line)
        line = re.sub(r"[ \t]{2,}", " ", line)
        lines.append(line)
    return "\n".join(lines).strip()


def _run_ps_ocr(image_path):
    if not os.path.isfile(OCR_SCRIPT):
        raise RuntimeError("缺少 OCR 脚本")
    cmd = [_powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", OCR_SCRIPT, image_path]
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=60, **kw)
    except subprocess.TimeoutExpired:
        raise RuntimeError("图片识别超时，请换一张更清晰的图片")
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", errors="replace").strip() or r.stdout.decode("utf-8", errors="replace").strip()
        raise RuntimeError("图片识别失败：" + (err[:80] or "请确认图片清晰"))
    return r.stdout.decode("utf-8", errors="replace").strip()


def ocr_image_bytes(data, suffix=".png"):
    """把图片字节交给 Windows OCR（自动转成 PNG，过小的图放大有助于识别）。"""
    if not data:
        raise RuntimeError("图片为空")
    png = None
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        w, h = im.size
        if max(w, h) < 600:
            scale = min(3.0, 900.0 / max(1, max(w, h)))
            im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        png = buf.getvalue()
    except Exception:
        png = data
    fd, path = tempfile.mkstemp(suffix=".png" if png[:4] == b"\x89PNG" else (suffix or ".png"))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(png)
        return _run_ps_ocr(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _extract_pdf(data):
    try:
        import fitz  # PyMuPDF
    except Exception:
        fitz = None
    if fitz is not None:
        doc = fitz.open(stream=data, filetype="pdf")
        try:
            texts = []
            for i in range(min(len(doc), 20)):
                page = doc[i]
                txt = (page.get_text("text") or "").strip()
                if len(re.findall(r"[\u4e00-\u9fa5]", txt)) >= 8:
                    texts.append(txt)
                else:
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    png = pix.tobytes("png")
                    texts.append(ocr_image_bytes(png, ".png"))
            return "\n".join(t for t in texts if t)
        finally:
            doc.close()
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((pg.extract_text() or "") for pg in reader.pages[:20])
    except Exception as e:
        raise RuntimeError("PDF 读取失败：" + str(e)[:60])


def _extract_docx(data):
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        raise RuntimeError("Word 文件无法打开")
    with zf:
        try:
            xml = zf.read("word/document.xml")
        except KeyError:
            raise RuntimeError("不是有效的 Word 文档")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise RuntimeError("Word 文档内容解析失败")
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paras = []
    for p in root.iter(ns + "p"):
        parts = [t.text or "" for t in p.iter(ns + "t")]
        line = "".join(parts).strip()
        if line:
            paras.append(line)
    return "\n".join(paras)


def extract_text(filename, data):
    """按文件类型返回提取到的文字。"""
    ext = os.path.splitext(str(filename or ""))[1].lower()
    if not data:
        raise RuntimeError("文件内容为空")
    if ext in IMAGE_EXTS:
        text = ocr_image_bytes(data, ext)
    elif ext == ".pdf":
        text = _extract_pdf(data)
    elif ext == ".docx":
        text = _extract_docx(data)
    elif ext in (".txt", ".md", ".markdown", ".csv", ".text", ".log", ""):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = data.decode("gb18030")
            except UnicodeDecodeError:
                text = data.decode("utf-8", errors="ignore")
    else:
        # 未知类型：先尝试按图片 OCR，再尝试按文本读取
        try:
            text = ocr_image_bytes(data, ext or ".png")
        except Exception:
            try:
                text = data.decode("utf-8-sig")
            except Exception:
                raise RuntimeError("暂不支持该文件类型，请上传图片、PDF、Word 或 txt 文本")
        if not text.strip():
            raise RuntimeError("暂不支持该文件类型，请上传图片、PDF、Word 或 txt 文本")
    text = clean_ocr_text(text)
    if not text:
        raise RuntimeError("没有识别到文字，请换一张更清晰的文件或图片")
    return text[:8000]