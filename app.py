# -*- coding: utf-8 -*-
"""诗诵小检 · 本地服务（网页端 + 小程序端共用）

运行：.venv\\Scripts\\python.exe app.py
"""
import argparse
import base64
import datetime
import gzip
import hashlib
import io
import json
import mimetypes
import os
import random
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import wave
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core import achievements as achmod
from core import games as gamemod
from core.asr import Asr
from core.dataset import Dataset, public_author
from core.llm import Ernie
from core.media import transcribe_audio
from core.ocr import extract_text
from core.qa import QA, SUGGESTIONS, pick_suggestions
from core.scoring import check_blank, check_blank_sentences, check_text, check_voice, norm_chars
from core.tcp_bridge import TcpBridge
from core.tts import Tts

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(ROOT, "web")
DB = os.path.join(ROOT, "data", "app.db")
CERT_DIR = os.path.join(ROOT, "data", "certs")
RUNTIME_PORTS = {"http": 8000, "tcp": 8848, "https": 8443}


def now_iso():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


DEMO_USERS = [
    ("demo:qinglian", "青莲客", "QL-1024"),
    ("demo:changan", "长安小月", "CA-2077"),
    ("demo:tingyu", "听雨眠", "TY-3316"),
    ("demo:nanshan", "南山种菊", "NS-4088"),
    ("demo:yanchi", "砚池书生", "YC-5120"),
    ("demo:wanzhou", "晚舟", "WZ-6039"),
]
DEMO_UID_MAP = {oid: uid for oid, _nick, uid in DEMO_USERS}
DEMO_POSTS = [
    ("demo:qinglian", "青莲客", "今晚又把《静夜思》背了三遍，闭上眼全是月光。", 1, 13),
    ("demo:changan", "长安小月", "《水调歌头》背到“但愿人长久”总卡壳，你们都用什么办法记上下阕？", 24, 26),
    ("demo:tingyu", "听雨眠", "早读打卡：第一次挑战整篇默写，手心都是汗，还好最后稳住了。", 0, 41),
    ("demo:nanshan", "南山种菊", "分享一个笨办法：先大声读五遍，再合上书挖空，记得特别牢。", 0, 64),
    ("demo:yanchi", "砚池书生", "今天的飞花令终于要自己写诗句了，想到“春风又绿江南岸”才勉强过关。", 0, 95),
    ("demo:wanzhou", "晚舟", "把《木兰诗》加进计划表了，每天一段，争取一周拿下。", 3290, 132),
]


def public_uid(openid):
    """给每位诗友一个稳定、可展示的短 ID，不同设备/账号互不相同。"""
    oid = str(openid or "").strip()
    if oid in DEMO_UID_MAP:
        return DEMO_UID_MAP[oid]
    return "SY-" + hashlib.sha1(oid.encode("utf-8")).hexdigest()[:6].upper()


def ensure_cert(host_ip=""):
    """为局域网网页语音生成自签名 HTTPS 证书（SAN 含 localhost 与当前局域网 IP）。"""
    os.makedirs(CERT_DIR, exist_ok=True)
    cert_path = os.path.join(CERT_DIR, "server.crt")
    key_path = os.path.join(CERT_DIR, "server.key")
    meta_path = os.path.join(CERT_DIR, "san.txt")
    names = sorted({"localhost", "127.0.0.1", host_ip} - {""})
    try:
        if os.path.isfile(cert_path) and os.path.isfile(key_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                old = [x.strip() for x in f.read().split(",") if x.strip()]
            if set(old) == set(names):
                return cert_path, key_path
    except Exception:
        pass
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
        import ipaddress

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, "诗诵小检本地服务"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ShiSongXiaoJian"),
        ])
        sans = [x509.DNSName("localhost")]
        for n in names:
            try:
                sans.append(x509.IPAddress(ipaddress.ip_address(n)))
            except ValueError:
                if n != "localhost":
                    sans.append(x509.DNSName(n))
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.SubjectAlternativeName(sans), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256())
        )
        with open(key_path, "wb") as f:
            f.write(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            ))
        with open(cert_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        with open(meta_path, "w", encoding="utf-8") as f:
            f.write(",".join(names))
        return cert_path, key_path
    except Exception:
        return None, None


def plain_llm_text(text):
    """去掉拓展回答偶尔输出的 Markdown 符号，适合纯文本气泡展示。"""
    s = str(text or "").strip()
    s = re.sub(r"^#{1,6}\s*", "", s, flags=re.M)
    s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    s = s.replace("###", "").replace("**", "").replace("`", "")
    s = re.sub(r"^\s*[-*_]{3,}\s*$", "", s, flags=re.M)
    s = re.sub(r"^\s*>\s?", "", s, flags=re.M)
    s = re.sub(r"\n{3,}", "\n\n", s)
    # 去掉模型被截断时残留在末尾的孤立序号（如单独一行“五”）
    s = re.sub(r"\n+\s*(?:[一二三四五六七八九十]+|[0-9]+[.、]?)\s*$", "", s.strip())
    return s.strip()


class App:
    def __init__(self):
        self.ds = Dataset(ROOT)
        self.qa = QA(self.ds)
        self.llm = Ernie(ROOT)
        self.asr = Asr(ROOT)
        self.tts = Tts(ROOT)
        self.init_db()
        # 后台预加载离线朗读模型，首次点击朗读不用等模型加载
        try:
            threading.Thread(target=self.tts.warm, name="tts-warm", daemon=True).start()
        except Exception:
            pass

    # ------------------------------------------------------------ 数据库
    def conn(self):
        c = sqlite3.connect(DB, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def init_db(self):
        os.makedirs(os.path.dirname(DB), exist_ok=True)
        with self.conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS favorites(
                openid TEXT NOT NULL, poem_id INTEGER NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY(openid, poem_id))""")
            c.execute("""CREATE TABLE IF NOT EXISTS records(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL, poem_id INTEGER NOT NULL,
                mode TEXT NOT NULL, score INTEGER NOT NULL, accuracy REAL NOT NULL,
                seconds INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_records_openid ON records(openid, id DESC)")
            c.execute("""CREATE TABLE IF NOT EXISTS user_quotes(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL, text TEXT NOT NULL,
                author TEXT DEFAULT '', source TEXT DEFAULT '', created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS quote_favorites(
                openid TEXT NOT NULL, quote_key TEXT NOT NULL, text TEXT NOT NULL,
                author TEXT DEFAULT '', source TEXT DEFAULT '', poem_id INTEGER DEFAULT 0,
                created_at TEXT NOT NULL, PRIMARY KEY(openid, quote_key))""")
            c.execute("""CREATE TABLE IF NOT EXISTS line_favorites(
                openid TEXT NOT NULL, poem_id INTEGER NOT NULL, line_index INTEGER NOT NULL,
                line_text TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY(openid, poem_id, line_index))""")
            c.execute("""CREATE TABLE IF NOT EXISTS likes(
                post_id TEXT NOT NULL, openid TEXT NOT NULL, created_at TEXT NOT NULL,
                PRIMARY KEY(post_id, openid))""")
            c.execute("""CREATE TABLE IF NOT EXISTS replies(
                id INTEGER PRIMARY KEY AUTOINCREMENT, post_id TEXT NOT NULL, openid TEXT NOT NULL,
                nick TEXT DEFAULT '', text TEXT NOT NULL, created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS user_posts(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL, nick TEXT DEFAULT '',
                text TEXT NOT NULL, poem_id INTEGER DEFAULT 0, created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS profile(
                openid TEXT PRIMARY KEY, nick TEXT DEFAULT '', updated_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS auto_replies(
                id INTEGER PRIMARY KEY AUTOINCREMENT, post_id TEXT NOT NULL, who TEXT NOT NULL,
                text TEXT NOT NULL, visible_at TEXT NOT NULL, created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS study_plans(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL,
                title TEXT NOT NULL, target_count INTEGER NOT NULL DEFAULT 10,
                deadline TEXT DEFAULT '', note TEXT DEFAULT '', done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_plans_openid ON study_plans(openid, id DESC)")
            c.execute("""CREATE TABLE IF NOT EXISTS custom_poems(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL,
                title TEXT NOT NULL, author TEXT DEFAULT '', dynasty TEXT DEFAULT '自选',
                content TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_custom_openid ON custom_poems(openid, id DESC)")
            c.execute("""CREATE TABLE IF NOT EXISTS game_sessions(
                id TEXT PRIMARY KEY, openid TEXT NOT NULL, kind TEXT NOT NULL,
                payload TEXT NOT NULL, idx INTEGER NOT NULL DEFAULT 0, score INTEGER NOT NULL DEFAULT 0,
                total INTEGER NOT NULL DEFAULT 5, done INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS game_records(
                id INTEGER PRIMARY KEY AUTOINCREMENT, openid TEXT NOT NULL, kind TEXT NOT NULL,
                score INTEGER NOT NULL, total INTEGER NOT NULL, created_at TEXT NOT NULL)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_games_openid ON game_records(openid, id DESC)")
            c.execute("""CREATE TABLE IF NOT EXISTS achievements(
                openid TEXT NOT NULL, key TEXT NOT NULL, earned_at TEXT NOT NULL,
                PRIMARY KEY(openid, key))""")
            c.execute("""CREATE TABLE IF NOT EXISTS plan_poems(
                id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INTEGER NOT NULL, openid TEXT NOT NULL,
                poem_id INTEGER NOT NULL, added_at TEXT NOT NULL, UNIQUE(plan_id, poem_id))""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_plan_poems_plan ON plan_poems(plan_id, id)")
            # 预置几位不同诗友的示范动态（各有独立 openid / 诗友号），让诗友圈不只有自己
            has_demo = c.execute("SELECT 1 FROM user_posts WHERE openid LIKE 'demo:%' LIMIT 1").fetchone()
            if not has_demo:
                base = datetime.datetime.now()
                for oid, nick, text, poem_id, minutes in DEMO_POSTS:
                    ts = (base - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")
                    c.execute("INSERT INTO user_posts(openid,nick,text,poem_id,created_at) VALUES(?,?,?,?,?)",
                              (oid, nick, text, int(poem_id), ts))

    # ------------------------------------------------------------ 自定义篇目
    @staticmethod
    def clean_content(text):
        text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
        lines = [re.sub(r"[ \t\u3000]+$", "", ln) for ln in text.split("\n")]
        out = []
        blank_run = 0
        for ln in lines:
            if not ln.strip():
                blank_run += 1
                if blank_run <= 1 and out:
                    out.append("")
            else:
                blank_run = 0
                out.append(ln.strip())
        return "\n".join(out).strip()

    def custom_row(self, openid, cid):
        try:
            cid = int(cid)
        except (TypeError, ValueError):
            return None
        if cid <= 0:
            return None
        with self.conn() as c:
            return c.execute("SELECT * FROM custom_poems WHERE id=? AND openid=?", (cid, openid)).fetchone()

    def custom_to_poem(self, row):
        content = self.clean_content(row["content"])
        plain = "".join(norm_chars(content)[0])
        return {
            "id": -int(row["id"]), "title": row["title"] or "我的自背篇目",
            "author": (row["author"] or "自选"), "dynasty": (row["dynasty"] or "自选"),
            "stage": "自背", "genre": "自选", "emotion": "自选",
            "featured": False, "famous": False, "source": "自背篇目", "custom": True,
            "content": content, "plain": plain, "py_chars": [],
            "notes": [], "lines": [], "translation": "", "background": "", "analysis": "",
            "appreciation": "", "key_lines": [], "hard_lines": [],
        }

    def resolve_poem(self, poem_id, openid=""):
        if isinstance(poem_id, str) and poem_id.strip().startswith("c"):
            try:
                poem_id = -int(poem_id.strip()[1:])
            except ValueError:
                return None
        try:
            pid = int(poem_id or 0)
        except (TypeError, ValueError):
            return None
        if pid < 0:
            row = self.custom_row(openid, -pid)
            return self.custom_to_poem(row) if row else None
        return self.ds.get(pid)

    def custom_list(self, openid):
        with self.conn() as c:
            rows = c.execute("SELECT * FROM custom_poems WHERE openid=? ORDER BY updated_at DESC, id DESC",
                             (openid,)).fetchall()
        out = []
        for r in rows:
            p = self.custom_to_poem(r)
            sents = self.ds.sentences(p)
            out.append({
                "id": r["id"], "poem_id": p["id"], "title": p["title"], "author": p["author"],
                "dynasty": p["dynasty"], "content": p["content"], "chars": len(p["plain"]),
                "sentence_count": len(sents), "created_at": r["created_at"], "updated_at": r["updated_at"],
            })
        return out

    def save_custom(self, openid, body):
        action = str(body.get("action") or "create")
        try:
            cid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            cid = 0
        if action == "delete":
            with self.conn() as c:
                c.execute("DELETE FROM custom_poems WHERE id=? AND openid=?", (cid, openid))
            self.ds._diff_cache.pop(-cid, None)
            return {"ok": True, "deleted": cid, "items": self.custom_list(openid)}
        if action == "batch_delete":
            raw_ids = body.get("ids") or body.get("id_list") or []
            if not isinstance(raw_ids, list):
                raw_ids = [raw_ids]
            ids = []
            for x in raw_ids:
                try:
                    n = int(x)
                except (TypeError, ValueError):
                    continue
                if n > 0 and n not in ids:
                    ids.append(n)
            if not ids:
                return {"ok": False, "error": "请先选择要删除的篇目"}
            marks = ",".join("?" for _ in ids)
            with self.conn() as c:
                cur = c.execute("DELETE FROM custom_poems WHERE openid=? AND id IN (%s)" % marks,
                                [openid] + ids)
                deleted = cur.rowcount
            for n in ids:
                self.ds._diff_cache.pop(-n, None)
            return {"ok": True, "deleted": deleted, "items": self.custom_list(openid)}
        content = self.clean_content(body.get("content"))
        if len(norm_chars(content)[0]) < 1:
            return {"ok": False, "error": "请填写要背诵的正文"}
        if len(content) > 5000:
            return {"ok": False, "error": "正文最多 5000 字，请精简后再保存"}
        first_line = next((ln.strip() for ln in content.split("\n") if ln.strip()), "")
        title = str(body.get("title") or "").strip()[:30]
        if not title:
            title = re.sub(r"[，。！？；、,.!?;：\s]+", " ", first_line).strip()[:12] or "我的自背篇目"
        author = str(body.get("author") or "").strip()[:20]
        dynasty = str(body.get("dynasty") or "").strip()[:10] or "自选"
        now = now_iso()
        with self.conn() as c:
            if action == "update" and cid:
                cur = c.execute("""UPDATE custom_poems SET title=?,author=?,dynasty=?,content=?,updated_at=?
                                   WHERE id=? AND openid=?""",
                                (title, author, dynasty, content, now, cid, openid))
                if not cur.rowcount:
                    return {"ok": False, "error": "自背篇目不存在"}
                new_id = cid
            else:
                cur = c.execute("""INSERT INTO custom_poems(openid,title,author,dynasty,content,created_at,updated_at)
                                   VALUES(?,?,?,?,?,?,?)""",
                                (openid, title, author, dynasty, content, now, now))
                new_id = cur.lastrowid
        self.ds._diff_cache.pop(-int(new_id), None)
        ach = self.evaluate_achievements(openid)
        row = self.custom_row(openid, new_id)
        return {"ok": True, "id": new_id, "poem_id": -int(new_id),
                "items": self.custom_list(openid), "new_achievements": ach["newly"]}

    # ------------------------------------------------------------ 成就与勋章
    def achievement_metrics(self, openid):
        with self.conn() as c:
            agg = c.execute("""SELECT COUNT(*) AS total,
                                      SUM(CASE WHEN mode='voice' THEN 1 ELSE 0 END) AS voice_n,
                                      SUM(CASE WHEN mode='text' THEN 1 ELSE 0 END) AS text_n,
                                      SUM(CASE WHEN mode='blank' THEN 1 ELSE 0 END) AS blank_n,
                                      MAX(score) AS max_score,
                                      COUNT(DISTINCT poem_id) AS distinct_poems
                               FROM records WHERE openid=?""", (openid,)).fetchone()
            days = [str(r["created_at"] or "")[:10] for r in c.execute(
                "SELECT DISTINCT substr(created_at,1,10) AS created_at FROM records WHERE openid=?", (openid,)).fetchall()]
            fav_n = c.execute("SELECT COUNT(*) AS n FROM favorites WHERE openid=?", (openid,)).fetchone()["n"]
            qfav_n = c.execute("SELECT COUNT(*) AS n FROM quote_favorites WHERE openid=?", (openid,)).fetchone()["n"]
            lfav_n = c.execute("SELECT COUNT(*) AS n FROM line_favorites WHERE openid=?", (openid,)).fetchone()["n"]
            plan_n = c.execute("SELECT COUNT(*) AS n FROM study_plans WHERE openid=?", (openid,)).fetchone()["n"]
            plan_done = c.execute("SELECT COUNT(*) AS n FROM study_plans WHERE openid=? AND done=1", (openid,)).fetchone()["n"]
            custom_n = c.execute("SELECT COUNT(*) AS n FROM custom_poems WHERE openid=?", (openid,)).fetchone()["n"]
            grows = c.execute("SELECT kind, score, total FROM game_records WHERE openid=?", (openid,)).fetchall()
        day_set = set(d for d in days if d)
        streak = 0
        cur = datetime.date.today()
        if cur.isoformat() not in day_set and (cur - datetime.timedelta(days=1)).isoformat() in day_set:
            cur = cur - datetime.timedelta(days=1)
        while cur.isoformat() in day_set:
            streak += 1
            cur = cur - datetime.timedelta(days=1)
        best = {"chain": 0, "feihua": 0, "guess_poem": 0, "guess_author": 0}
        played = set()
        perfect = 0
        for g in grows:
            k = g["kind"]
            played.add(k)
            if k in best:
                best[k] = max(best[k], int(g["score"] or 0))
            if int(g["total"] or 0) > 0 and int(g["score"] or 0) >= int(g["total"] or 0):
                perfect += 1
        return {
            "total": int(agg["total"] or 0), "voice_n": int(agg["voice_n"] or 0),
            "text_n": int(agg["text_n"] or 0), "blank_n": int(agg["blank_n"] or 0),
            "max_score": int(agg["max_score"] or 0), "distinct_poems": int(agg["distinct_poems"] or 0),
            "fav_total": int((fav_n or 0) + (qfav_n or 0) + (lfav_n or 0)),
            "plan_count": int(plan_n or 0), "plan_done": int(plan_done or 0),
            "custom_count": int(custom_n or 0), "streak": streak,
            "games": len(grows), "game_perfect": perfect,
            "game_kinds": len(played & set(best.keys())),
            "chain_best": best["chain"], "feihua_best": best["feihua"],
            "guess_poem_best": best["guess_poem"], "guess_author_best": best["guess_author"],
        }

    def evaluate_achievements(self, openid):
        metrics = self.achievement_metrics(openid)
        with self.conn() as c:
            rows = c.execute("SELECT key, earned_at FROM achievements WHERE openid=?", (openid,)).fetchall()
            earned = {r["key"]: r["earned_at"] for r in rows}
            newly = []
            now = now_iso()
            for d in achmod.DEFS:
                if d["key"] in earned:
                    continue
                try:
                    cur = int(d["cur"](metrics) or 0)
                except Exception:
                    cur = 0
                if cur >= int(d["goal"]):
                    c.execute("INSERT OR IGNORE INTO achievements(openid,key,earned_at) VALUES(?,?,?)",
                              (openid, d["key"], now))
                    earned[d["key"]] = now
                    newly.append({"key": d["key"], "name": d["name"], "icon": d["icon"], "desc": d["desc"]})
        items = achmod.build_items(metrics, earned)
        return {
            "items": items, "groups": achmod.GROUPS,
            "earned_count": sum(1 for x in items if x["earned"]), "total": len(items),
            "newly": newly,
        }

    # ------------------------------------------------------------ 小玩法
    def game_start(self, openid, kind, stage=None):
        if kind not in gamemod.KIND_MAP:
            return {"ok": False, "error": "玩法不存在"}
        stage = gamemod.norm_stage(stage)
        questions = gamemod.build_round(self.ds, kind, stage=stage)
        if len(questions) < 3:
            return {"ok": False, "error": "题库暂时不足，请稍后再试"}
        sid = secrets.token_hex(10)
        now = now_iso()
        with self.conn() as c:
            c.execute("INSERT INTO game_sessions(id,openid,kind,payload,idx,score,total,done,created_at) VALUES(?,?,?,?,0,0,?,0,?)",
                      (sid, openid, kind, json.dumps(questions, ensure_ascii=False), len(questions), now))
        public_qs = []
        for q in questions:
            item = {"type": q.get("type") or "choice", "prompt": q["prompt"], "ask": q["ask"],
                    "options": q.get("options") or []}
            for k in ("hint1", "hint2", "char"):
                if q.get(k):
                    item[k] = q[k]
            public_qs.append(item)
        meta = dict(gamemod.KIND_MAP[kind])
        meta["stage"] = stage
        meta["stage_name"] = stage or "全部学段"
        return {"ok": True, "session_id": sid, "kind": kind, "total": len(questions),
                "questions": public_qs, "meta": meta}

    def game_answer(self, openid, body):
        sid = str(body.get("session_id") or "").strip()
        with self.conn() as c:
            row = c.execute("SELECT * FROM game_sessions WHERE id=? AND openid=?", (sid, openid)).fetchone()
            if not row:
                return {"ok": False, "error": "这局游戏已失效，请重新开始"}
            if row["done"]:
                return {"ok": False, "error": "这局已经结束了"}
            idx = int(row["idx"])
            questions = json.loads(row["payload"])
            if idx < 0 or idx >= len(questions):
                return {"ok": False, "error": "题目序号异常"}
            q = questions[idx]
            kind = row["kind"]
            text_out = ""
            if q.get("type") == "text":
                text_out = str(body.get("text") or "").strip()[:80]
                if not text_out:
                    return {"ok": False, "error": "请先写出诗句再提交"}
                match, why = gamemod.feihua_match(self.ds, q.get("char") or "", text_out)
                correct = match is not None
                if correct:
                    p = match["poem"]
                    explain = "你写出的「%s」匹配到诗库原文：%s《%s》%s。" % (
                        text_out, match["sentence"], p["title"], p["author"])
                    source = {"poem_id": p["id"], "title": p["title"], "author": p["author"]}
                    ans_idx = -1
                else:
                    explain = "没接上：%s。\n%s" % (why, q.get("explain", ""))
                    source = q.get("source") or {}
                    ans_idx = -1
            else:
                try:
                    choice = int(body.get("choice"))
                except (TypeError, ValueError):
                    return {"ok": False, "error": "请选择一个答案"}
                if choice < 0 or choice >= len(q["options"]):
                    return {"ok": False, "error": "选项不存在"}
                correct = int(choice) == int(q["answer"])
                ans_idx = int(q["answer"])
                explain = q.get("explain", "")
                source = q.get("source") or {}
            score = int(row["score"] or 0) + (1 if correct else 0)
            next_idx = idx + 1
            total = int(row["total"] or len(questions))
            done = 1 if next_idx >= total else 0
            c.execute("UPDATE game_sessions SET idx=?, score=?, done=? WHERE id=?",
                      (next_idx, score, done, sid))
            if done:
                c.execute("INSERT INTO game_records(openid,kind,score,total,created_at) VALUES(?,?,?,?,?)",
                          (openid, kind, score, total, now_iso()))
        out = {
            "ok": True, "correct": correct, "answer": ans_idx, "explain": explain,
            "source": source, "index": next_idx, "total": total, "type": q.get("type") or "choice",
            "score": score, "finished": bool(done),
        }
        if q.get("type") == "text":
            out["reference"] = q.get("reference", "")
            out["reference_source"] = q.get("reference_source", "")
            out["submitted"] = text_out
        if idx + 1 < len(questions):
            nq = questions[idx + 1]
            nq_pub = {"type": nq.get("type") or "choice", "prompt": nq["prompt"], "ask": nq["ask"],
                      "options": nq.get("options") or []}
            for k in ("hint1", "hint2", "char"):
                if nq.get(k):
                    nq_pub[k] = nq[k]
            out["next_question"] = nq_pub
        if done:
            out["grade"] = ("诗词状元" if score >= total else ("才思敏捷" if score >= total - 1 else ("渐入佳境" if score >= max(1, total // 2) else "再接再厉")))
            ach = self.evaluate_achievements(openid)
            out["new_achievements"] = ach["newly"]
            out["achievements"] = {"earned_count": ach["earned_count"], "total": ach["total"]}
        return out

    def game_stats(self, openid):
        with self.conn() as c:
            rows = c.execute("SELECT kind, score, total, created_at FROM game_records WHERE openid=? ORDER BY id DESC",
                             (openid,)).fetchall()
        per = {k["kind"]: {"plays": 0, "best": 0, "last": "", "avg": 0} for k in gamemod.KINDS}
        sums = Counter()
        for r in rows:
            k = r["kind"]
            if k not in per:
                continue
            per[k]["plays"] += 1
            per[k]["best"] = max(per[k]["best"], int(r["score"] or 0))
            if not per[k]["last"]:
                per[k]["last"] = r["created_at"]
            sums[k] += int(r["score"] or 0)
        for k, v in per.items():
            if v["plays"]:
                v["avg"] = round(sums[k] / v["plays"], 1)
        recent = [{"kind": r["kind"], "name": gamemod.KIND_MAP.get(r["kind"], {}).get("name", r["kind"]),
                   "score": r["score"], "total": r["total"], "created_at": r["created_at"]} for r in rows[:8]]
        return {"ok": True, "kinds": gamemod.KINDS, "stats": per, "recent": recent,
                "total_plays": len(rows)}

    # ------------------------------------------------------------ 收藏 / 记录
    def favorites(self, openid):
        with self.conn() as c:
            rows = c.execute("SELECT poem_id FROM favorites WHERE openid=? ORDER BY created_at DESC",
                             (openid,)).fetchall()
        return [r["poem_id"] for r in rows]

    def toggle_favorite(self, openid, poem_id, action="toggle"):
        if not self.ds.get(poem_id):
            return {"ok": False, "error": "诗文不存在"}
        pid = int(poem_id)
        with self.conn() as c:
            exists = c.execute("SELECT 1 FROM favorites WHERE openid=? AND poem_id=?",
                               (openid, pid)).fetchone()
            if action == "remove" or (action == "toggle" and exists):
                c.execute("DELETE FROM favorites WHERE openid=? AND poem_id=?", (openid, pid))
                state = False
            else:
                c.execute("INSERT OR IGNORE INTO favorites(openid,poem_id,created_at) VALUES(?,?,?)",
                          (openid, pid, now_iso()))
                state = True
        return {"ok": True, "favorite": state, "poem_id": pid}

    def batch_favorite(self, openid, poem_ids, action="add"):
        """批量收藏 / 取消收藏：只处理诗库中存在的篇目。"""
        if not isinstance(poem_ids, list):
            poem_ids = []
        clean = []
        for x in poem_ids:
            try:
                pid = int(x)
            except (TypeError, ValueError):
                continue
            if pid > 0 and pid not in clean and self.ds.get(pid):
                clean.append(pid)
        if not clean:
            return {"ok": False, "error": "请先选择要操作的古诗文"}
        action = "remove" if str(action) == "remove" else "add"
        now = now_iso()
        with self.conn() as c:
            if action == "remove":
                c.executemany("DELETE FROM favorites WHERE openid=? AND poem_id=?",
                              [(openid, pid) for pid in clean])
            else:
                c.executemany("INSERT OR IGNORE INTO favorites(openid,poem_id,created_at) VALUES(?,?,?)",
                              [(openid, pid, now) for pid in clean])
        return {"ok": True, "action": action, "poem_ids": clean,
                "changed": len(clean), "ids": self.favorites(openid)}

    def quote_favorites(self, openid):
        with self.conn() as c:
            rows = c.execute("""SELECT quote_key,text,author,source,poem_id,created_at
                                FROM quote_favorites WHERE openid=?
                                ORDER BY created_at DESC, rowid DESC""", (openid,)).fetchall()
        return [{"key": r["quote_key"], "q": r["text"], "author": r["author"] or "我",
                 "title": r["source"] or "", "poem_id": r["poem_id"] or 0,
                 "created_at": r["created_at"]} for r in rows]

    def toggle_quote_favorite(self, openid, text, author="", source="", poem_id=0, action="toggle"):
        text = (text or "").strip()
        if not text:
            return {"ok": False, "error": "名言内容不能为空"}
        if len(text) > 120:
            return {"ok": False, "error": "名言最多 120 字"}
        key = text
        author = (author or "").strip()[:20]
        source = (source or "").strip()[:30]
        try:
            pid = max(0, int(poem_id or 0))
        except (TypeError, ValueError):
            pid = 0
        if pid and not self.ds.get(pid):
            pid = 0
        with self.conn() as c:
            exists = c.execute("SELECT 1 FROM quote_favorites WHERE openid=? AND quote_key=?",
                               (openid, key)).fetchone()
            if action == "remove" or (action == "toggle" and exists):
                c.execute("DELETE FROM quote_favorites WHERE openid=? AND quote_key=?", (openid, key))
                state = False
            else:
                c.execute("""INSERT INTO quote_favorites(openid,quote_key,text,author,source,poem_id,created_at)
                             VALUES(?,?,?,?,?,?,?)
                             ON CONFLICT(openid,quote_key) DO UPDATE SET
                             author=excluded.author, source=excluded.source, poem_id=excluded.poem_id""",
                          (openid, key, text, author, source, pid, now_iso()))
                state = True
        return {"ok": True, "favorite": state, "quote_key": key}

    def line_favorites(self, openid):
        with self.conn() as c:
            rows = c.execute("""SELECT poem_id,line_index,line_text,created_at
                                FROM line_favorites WHERE openid=?
                                ORDER BY created_at DESC, rowid DESC""", (openid,)).fetchall()
        out = []
        for r in rows:
            p = self.ds.get(r["poem_id"])
            if not p:
                continue
            out.append({
                "poem_id": r["poem_id"], "poem_title": p["title"],
                "poem_author": p["author"], "poem_dynasty": p["dynasty"],
                "line_index": r["line_index"], "text": r["line_text"],
                "created_at": r["created_at"],
            })
        return out

    def line_favorite_indices(self, openid, poem_id):
        try:
            pid = int(poem_id or 0)
        except (TypeError, ValueError):
            return []
        with self.conn() as c:
            rows = c.execute("SELECT line_index FROM line_favorites WHERE openid=? AND poem_id=?",
                             (openid, pid)).fetchall()
        return sorted(r["line_index"] for r in rows)

    def toggle_line_favorite(self, openid, poem_id, line_index, action="toggle"):
        p = self.ds.get(poem_id)
        if not p:
            return {"ok": False, "error": "诗文不存在"}
        try:
            pid = int(poem_id)
            li = int(line_index)
        except (TypeError, ValueError):
            return {"ok": False, "error": "诗句不存在"}
        lines = str(p.get("content") or "").split("\n")
        if li < 0 or li >= len(lines) or not lines[li].strip():
            return {"ok": False, "error": "诗句不存在"}
        text = lines[li].strip()
        with self.conn() as c:
            exists = c.execute(
                "SELECT 1 FROM line_favorites WHERE openid=? AND poem_id=? AND line_index=?",
                (openid, pid, li)).fetchone()
            if action == "remove" or (action == "toggle" and exists):
                c.execute("DELETE FROM line_favorites WHERE openid=? AND poem_id=? AND line_index=?",
                          (openid, pid, li))
                state = False
            else:
                c.execute("""INSERT INTO line_favorites(openid,poem_id,line_index,line_text,created_at)
                             VALUES(?,?,?,?,?)
                             ON CONFLICT(openid,poem_id,line_index) DO UPDATE SET
                             line_text=excluded.line_text""",
                          (openid, pid, li, text, now_iso()))
                state = True
        return {"ok": True, "favorite": state, "poem_id": pid, "line_index": li, "text": text}

    def poem_payload(self, p, openid):
        poem = dict(p)
        info = self.ds.author(p["author"]) or {}
        poem["author_dynasty"] = info.get("dynasty") or p["dynasty"]
        poem["author_works_count"] = sum(1 for x in self.ds.index if x["author"] == p["author"])
        poem["py_show"] = self.ds.difficulty(p)["py_show"]
        poem["line_favs"] = self.line_favorite_indices(openid, p["id"])
        poem["featured"] = bool(p.get("featured") or p.get("famous"))
        poem["sentences"] = self.ds.sentences(p)
        return poem

    def add_record(self, openid, poem_id, mode, result, seconds=0):
        p = self.resolve_poem(poem_id, openid)
        if not p:
            return None
        with self.conn() as c:
            cur = c.execute("""INSERT INTO records(openid,poem_id,mode,score,accuracy,seconds,created_at)
                               VALUES(?,?,?,?,?,?,?)""",
                            (openid, p["id"], mode, int(result["score"]), float(result["accuracy"]),
                             max(0, min(int(seconds or 0), 36000)), now_iso()))
            return cur.lastrowid

    def records(self, openid, limit=30):
        limit = max(1, min(int(limit or 30), 100))
        with self.conn() as c:
            rows = c.execute("""SELECT r.id,r.poem_id,r.mode,r.score,r.accuracy,r.seconds,r.created_at
                                FROM records r WHERE r.openid=? ORDER BY r.id DESC LIMIT ?""",
                             (openid, limit)).fetchall()
        mode_names = {"voice": "语音背诵", "text": "默写", "blank": "挖空填空"}
        out = []
        for r in rows:
            item = dict(r)
            p = self.ds.get(r["poem_id"])
            if not p and int(r["poem_id"] or 0) < 0:
                row = self.custom_row(openid, -int(r["poem_id"]))
                p = self.custom_to_poem(row) if row else None
            item["title"] = p["title"] if p else "已删除诗文"
            item["author"] = p["author"] if p else ""
            item["custom"] = bool(p and p.get("custom"))
            item["mode_name"] = mode_names.get(r["mode"], "背诵")
            out.append(item)
        return out

    # ------------------------------------------------------------ 背诵计划
    def plan_poem_items(self, openid, plan_id):
        with self.conn() as c:
            rows = c.execute("SELECT poem_id FROM plan_poems WHERE plan_id=? AND openid=? ORDER BY id",
                             (int(plan_id), openid)).fetchall()
        items = []
        for r in rows:
            p = self.resolve_poem(r["poem_id"], openid)
            if not p:
                continue
            items.append({"poem_id": p["id"], "title": p["title"], "author": p.get("author") or "",
                          "dynasty": p.get("dynasty") or "", "custom": bool(p.get("custom"))})
        return items

    def study_plans(self, openid):
        today = datetime.date.today().isoformat()
        with self.conn() as c:
            rows = c.execute("SELECT * FROM study_plans WHERE openid=? ORDER BY done ASC, id DESC",
                             (openid,)).fetchall()
            pp_map = {}
            for rr in c.execute("SELECT plan_id, poem_id FROM plan_poems WHERE openid=? ORDER BY id",
                                (openid,)).fetchall():
                pp_map.setdefault(int(rr["plan_id"]), []).append(int(rr["poem_id"]))
            out = []
            for r in rows:
                start = str(r["created_at"] or "")[:10]
                end = str(r["deadline"] or "")
                q = "SELECT COUNT(DISTINCT poem_id) AS n, COUNT(*) AS c FROM records WHERE openid=? AND created_at>=?"
                args = [openid, start + " 00:00:00"]
                if end:
                    q += " AND created_at<?"
                    args.append(end + " 99")
                agg = c.execute(q, args).fetchone()
                progress = int(agg["n"] or 0)
                attempts = int(agg["c"] or 0)
                target = max(1, int(r["target_count"] or 1))
                poem_items = []
                for pid in pp_map.get(int(r["id"]), []):
                    p = self.resolve_poem(pid, openid)
                    if not p:
                        continue
                    poem_items.append({"poem_id": p["id"], "title": p["title"],
                                       "author": p.get("author") or "",
                                       "dynasty": p.get("dynasty") or "",
                                       "custom": bool(p.get("custom"))})
                done_count = 0
                if poem_items:
                    ids = [x["poem_id"] for x in poem_items]
                    marks = ",".join("?" for _ in ids)
                    dq = ("SELECT COUNT(DISTINCT poem_id) AS n FROM records WHERE openid=? AND created_at>=? "
                          "AND poem_id IN (%s)" % marks)
                    dargs = [openid, start + " 00:00:00"] + ids
                    if end:
                        dq += " AND created_at<?"
                        dargs.append(end + " 99")
                    done_count = int(c.execute(dq, dargs).fetchone()["n"] or 0)
                days_left = ""
                if end:
                    try:
                        days_left = (datetime.date.fromisoformat(end) - datetime.date.today()).days
                    except ValueError:
                        days_left = ""
                plan_mode = "poems" if poem_items else "count"
                eff_target = len(poem_items) if poem_items else target
                eff_progress = done_count if poem_items else progress
                out.append({
                    "id": r["id"], "title": r["title"], "target_count": eff_target,
                    "goal_count": target, "plan_mode": plan_mode,
                    "poem_items": poem_items, "poem_count": len(poem_items), "done_count": done_count,
                    "deadline": end, "note": r["note"] or "", "done": bool(r["done"]),
                    "created_at": r["created_at"], "updated_at": r["updated_at"],
                    "progress": eff_progress, "attempts": attempts,
                    "percent": 100 if r["done"] else min(100, int(round(eff_progress * 100 / max(1, eff_target)))),
                    "days_left": days_left,
                    "expired": bool(end and days_left != "" and days_left < 0 and not r["done"]),
                    "is_today": end == today,
                })
        return out

    def save_plan(self, openid, body):
        action = str(body.get("action") or "create")
        try:
            pid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            pid = 0
        now = now_iso()
        if action == "delete":
            with self.conn() as c:
                c.execute("DELETE FROM plan_poems WHERE plan_id=? AND openid=?", (pid, openid))
                c.execute("DELETE FROM study_plans WHERE id=? AND openid=?", (pid, openid))
            return {"ok": True, "deleted": pid}
        if action in ("toggle", "done", "undo"):
            with self.conn() as c:
                row = c.execute("SELECT done FROM study_plans WHERE id=? AND openid=?", (pid, openid)).fetchone()
                if not row:
                    return {"ok": False, "error": "计划不存在"}
                done = 1 if (action == "done" or (action == "toggle" and not row["done"])) else 0
                c.execute("UPDATE study_plans SET done=?, updated_at=? WHERE id=? AND openid=?",
                          (done, now, pid, openid))
            return {"ok": True, "id": pid, "done": bool(done)}
        title = str(body.get("title") or "").strip()[:30]
        if not title:
            return {"ok": False, "error": "请填写计划名称"}
        try:
            target = int(body.get("target_count") or 10)
        except (TypeError, ValueError):
            target = 10
        target = max(1, min(target, 200))
        deadline = str(body.get("deadline") or "").strip()[:10]
        if deadline:
            try:
                datetime.date.fromisoformat(deadline)
            except ValueError:
                return {"ok": False, "error": "截止日期格式不正确"}
        note = str(body.get("note") or "").strip()[:60]
        with self.conn() as c:
            if action == "update" and pid:
                cur = c.execute("""UPDATE study_plans SET title=?,target_count=?,deadline=?,note=?,updated_at=?
                                   WHERE id=? AND openid=?""",
                                (title, target, deadline, note, now, pid, openid))
                if not cur.rowcount:
                    return {"ok": False, "error": "计划不存在"}
                new_id = pid
            else:
                cur = c.execute("""INSERT INTO study_plans(openid,title,target_count,deadline,note,done,created_at,updated_at)
                                   VALUES(?,?,?,?,?,0,?,?)""",
                                (openid, title, target, deadline, note, now, now))
                new_id = cur.lastrowid
        if isinstance(body.get("poem_ids"), list):
            self.plan_poems_op(openid, {"plan_id": new_id, "action": "replace", "poem_ids": body.get("poem_ids")})
        return {"ok": True, "id": new_id, "items": self.study_plans(openid)}

    def plan_poems_op(self, openid, body):
        """向计划加入 / 移除要背的古诗文（支持诗库篇目和自背篇目）。"""
        try:
            plan_id = int(body.get("plan_id") or 0)
        except (TypeError, ValueError):
            plan_id = 0
        action = str(body.get("action") or "add")
        with self.conn() as c:
            row = c.execute("SELECT id FROM study_plans WHERE id=? AND openid=?", (plan_id, openid)).fetchone()
            if not row:
                return {"ok": False, "error": "计划不存在"}
        raw_ids = body.get("poem_ids")
        if not isinstance(raw_ids, list):
            raw_ids = [raw_ids] if raw_ids is not None else []
        changed = []
        now = now_iso()
        if action == "replace":
            with self.conn() as c:
                c.execute("DELETE FROM plan_poems WHERE plan_id=? AND openid=?", (plan_id, openid))
            action = "add"
        if action == "remove":
            for x in raw_ids:
                try:
                    pid = int(x)
                except (TypeError, ValueError):
                    continue
                if pid not in changed:
                    changed.append(pid)
            if changed:
                with self.conn() as c:
                    c.executemany("DELETE FROM plan_poems WHERE plan_id=? AND openid=? AND poem_id=?",
                                  [(plan_id, openid, pid) for pid in changed])
            result_action = "remove"
        else:
            for x in raw_ids:
                p = self.resolve_poem(x, openid)
                if p and p["id"] not in changed:
                    changed.append(p["id"])
            if changed:
                with self.conn() as c:
                    c.executemany("INSERT OR IGNORE INTO plan_poems(plan_id,openid,poem_id,added_at) VALUES(?,?,?,?)",
                                  [(plan_id, openid, pid, now) for pid in changed])
            result_action = "add"
        return {"ok": True, "plan_id": plan_id, "action": result_action, "poem_ids": changed,
                "changed": len(changed), "items": self.plan_poem_items(openid, plan_id)}

    def profile(self, openid):
        recs = self.records(openid, 100)
        with self.conn() as c:
            row = c.execute("SELECT nick FROM profile WHERE openid=?", (openid,)).fetchone()
            own_quote_rows = c.execute("SELECT id,text,author,source,created_at FROM user_quotes WHERE openid=? ORDER BY id DESC LIMIT 200",
                                       (openid,)).fetchall()
            qcount = len(own_quote_rows)
            agg = c.execute("""SELECT COUNT(*) AS total,
                                      SUM(CASE WHEN mode='voice' THEN 1 ELSE 0 END) AS voice_n,
                                      SUM(CASE WHEN mode='text' THEN 1 ELSE 0 END) AS text_n,
                                      SUM(CASE WHEN mode='blank' THEN 1 ELSE 0 END) AS blank_n,
                                      SUM(CASE WHEN mode='voice' THEN seconds ELSE 0 END) AS voice_secs,
                                      SUM(CASE WHEN mode='text' THEN seconds ELSE 0 END) AS text_secs,
                                      SUM(CASE WHEN mode='blank' THEN seconds ELSE 0 END) AS blank_secs,
                                      AVG(score) AS avg_all,
                                      MAX(CASE WHEN mode='voice' THEN score END) AS best_voice,
                                      AVG(CASE WHEN mode='voice' THEN score END) AS avg_voice
                               FROM records WHERE openid=?""", (openid,)).fetchone()
            all_rows = c.execute("SELECT score,seconds,mode,created_at FROM records WHERE openid=? ORDER BY id DESC",
                                 (openid,)).fetchall()
        total_attempts = int(agg["total"] or 0)
        voice_n = int(agg["voice_n"] or 0)
        text_n = int(agg["text_n"] or 0)
        blank_n = int(agg["blank_n"] or 0)
        voice_secs = int(agg["voice_secs"] or 0)
        text_secs = int(agg["text_secs"] or 0)
        blank_secs = int(agg["blank_secs"] or 0)
        avg = round(float(agg["avg_voice"] or 0), 1)
        avg_all = round(float(agg["avg_all"] or 0), 1)
        best = int(agg["best_voice"] or 0)

        today = datetime.date.today()
        activity = []
        day_counts = Counter()
        day_scores = {}
        day_secs = Counter()
        for r in all_rows:
            ds = str(r["created_at"] or "")[:10]
            day_counts[ds] += 1
            day_secs[ds] += int(r["seconds"] or 0)
            day_scores.setdefault(ds, []).append(int(r["score"] or 0))
        for i in range(6, -1, -1):
            d = today - datetime.timedelta(days=i)
            key = d.isoformat()
            scores = day_scores.get(key, [])
            activity.append({
                "date": key, "label": "%d/%d" % (d.month, d.day),
                "weekday": "一二三四五六日"[d.weekday()],
                "count": day_counts.get(key, 0),
                "avg": round(sum(scores) / len(scores), 1) if scores else 0,
                "seconds": day_secs.get(key, 0),
            })
        study_days = sorted(set(k for k, v in day_counts.items() if v))
        streak = 0
        cur = today
        if today.isoformat() not in day_counts and (today - datetime.timedelta(days=1)).isoformat() in day_counts:
            cur = today - datetime.timedelta(days=1)
        while cur.isoformat() in day_counts:
            streak += 1
            cur -= datetime.timedelta(days=1)

        plans = self.study_plans(openid)
        active_plans = [x for x in plans if not x["done"]]
        favs = self.favorites(openid)
        qfavs = self.quote_favorites(openid)
        lfavs = self.line_favorites(openid)
        ach = self.evaluate_achievements(openid)
        custom_items = [{k: x.get(k) for k in ("id", "poem_id", "title", "author", "dynasty",
                                                "chars", "sentence_count", "updated_at")}
                        for x in self.custom_list(openid)]
        my_posts = self._decorate_posts(openid, [x for x in self.user_posts()
                                                 if x.get("_owner") == openid])
        return {
            "openid": openid,
            "user_id": public_uid(openid),
            "nick": (row["nick"] if row and row["nick"] else "诗友"),
            "favorites": favs[:500],
            "favorite_items": [{k: p.get(k) for k in ("id", "title", "author", "dynasty")}
                               for p in (self.ds.get(i) for i in favs[:500]) if p],
            "quote_favorite_items": qfavs[:120],
            "line_favorite_items": lfavs[:100],
            "my_quotes": [{"id": r["id"], "text": r["text"], "author": r["author"] or "",
                           "source": r["source"] or "", "created_at": r["created_at"]}
                          for r in own_quote_rows],
            "custom_poems": custom_items,
            "my_posts": my_posts,
            "records": recs[:60],
            "stats": {"count": voice_n, "avg": avg, "best": best, "minutes": round(voice_secs / 60, 1),
                      "voice_seconds": voice_secs, "text_seconds": text_secs, "blank_seconds": blank_secs,
                      "voice_minutes": round(voice_secs / 60, 1), "text_minutes": round(text_secs / 60, 1),
                      "blank_minutes": round(blank_secs / 60, 1), "total_seconds": voice_secs + text_secs + blank_secs,
                      "favorites": len(favs), "quote_favorites": len(qfavs),
                      "line_favorites": len(lfavs), "quotes": qcount,
                      "total_attempts": total_attempts, "voice_count": voice_n,
                      "text_count": text_n, "blank_count": blank_n,
                      "avg_all": avg_all, "study_days": len(study_days), "streak_days": streak,
                      "today_count": day_counts.get(today.isoformat(), 0),
                      "plan_count": len(plans), "active_plan_count": len(active_plans),
                      "custom_count": len(custom_items), "my_posts_count": len(my_posts),
                      "achievements_earned": ach["earned_count"], "achievements_total": ach["total"]},
            "plans": plans,
            "achievements": {"items": ach["items"], "groups": ach["groups"],
                             "earned_count": ach["earned_count"], "total": ach["total"]},
            "activity": activity,
            "metrics": self.ds.metrics,
        }

    def set_nick(self, openid, nick):
        """只修改当前用户自己的昵称，并同步其已发布的动态与回复署名；允许重名。"""
        nick = (nick or "").strip()[:16] or "诗友"
        with self.conn() as c:
            c.execute("INSERT INTO profile(openid,nick,updated_at) VALUES(?,?,?) "
                      "ON CONFLICT(openid) DO UPDATE SET nick=excluded.nick, updated_at=excluded.updated_at",
                      (openid, nick, now_iso()))
            c.execute("UPDATE user_posts SET nick=? WHERE openid=?", (nick, openid))
            c.execute("UPDATE replies SET nick=? WHERE openid=?", (nick, openid))
        return {"ok": True, "nick": nick}

    # ------------------------------------------------------------ 名言
    def find_source_poem_id(self, text, author=""):
        """名言未带 poem_id 时，按诗句与作者回查诗库，支持“查看这句的原文”。"""
        cache = self.__dict__.setdefault("_quote_pid_cache", {})
        key = (str(text or "")[:60], str(author or "")[:20])
        if key in cache:
            return cache[key]
        norm = re.sub(r"[^\u4e00-\u9fa5]", "", key[0])
        pid = 0
        if len(norm) >= 4:
            for p in self.ds.poems:
                pa = str(p.get("author") or "")
                if key[1] and pa and key[1] not in pa and pa not in key[1]:
                    continue
                plain = p.get("plain") or ""
                if norm in re.sub(r"[^\u4e00-\u9fa5]", "", plain):
                    pid = p["id"]
                    break
        cache[key] = pid
        return pid

    def quote_cards(self, openid, count=24, exclude=None):
        """随机返回名句，可排除已看过的句子；自添名句优先参与轮播。

        主池取 quotes.json 前段的高传诵名句（已按经典程度排序），少量取后段
        干净短句做变化；过滤校勘夹注、超长句与现代译文。
        """
        excluded = set(x.strip() for x in (exclude or []) if x and x.strip())
        count = max(1, min(int(count or 24), 50))
        with self.conn() as c:
            favkeys = {r["quote_key"] for r in c.execute(
                "SELECT quote_key FROM quote_favorites WHERE openid=?", (openid,)).fetchall()}

        def clean(text):
            return (text and 5 <= len(text) <= 30
                    and "一作" not in text and "（" not in text and "）" not in text
                    and "(" not in text and ")" not in text and "：" not in text)

        def pack(q):
            text = (q.get("q") or "").strip()
            pid = int(q.get("poem_id") or 0)
            source_title = q.get("title") or ""
            if not pid:
                pid = self.find_source_poem_id(text, q.get("author") or "")
            if pid and not source_title:
                sp = self.ds.get(pid)
                source_title = sp["title"] if sp else ""
            return {"q": text, "author": q.get("author", ""), "title": source_title,
                    "cat": q.get("cat", ""), "poem_id": pid, "mine": False,
                    "key": text, "fav": text in favkeys}

        blocked = {"泰戈尔", "加缪", "里尔克", "纪伯伦", "尼采", "佚名"}
        clean_qs, seen = [], set()
        for q in self.ds.all_quotes:
            text = (q.get("q") or "").strip()
            if not clean(text) or text in excluded or text in seen or q.get("author") in blocked:
                continue
            seen.add(text)
            clean_qs.append(pack(q))
        curated, rest = clean_qs[:750], clean_qs[750:]

        own = []
        with self.conn() as c:
            rows = c.execute("SELECT id,text,author,source FROM user_quotes WHERE openid=? "
                             "ORDER BY id DESC LIMIT 200", (openid,)).fetchall()
        for r in rows:
            text = (r["text"] or "").strip()
            if not text or text in excluded:
                continue
            own.append({"id": r["id"], "q": text, "author": r["author"] or "我",
                        "title": r["source"] or "", "cat": "自添", "poem_id": 0, "mine": True,
                        "key": text, "fav": text in favkeys})

        own = own[:max(4, count // 4)]
        need = max(0, count - len(own))
        n_cur = min(len(curated), int(round(need * 0.85)))
        n_rest = min(len(rest), need - n_cur)
        items = list(own)
        if n_cur:
            items.extend(random.sample(curated, n_cur))
        if n_rest:
            items.extend(random.sample(rest, n_rest))
        if len(items) < need:
            items.extend(random.sample(curated, min(len(curated), need - len(items))))
        random.shuffle(items)
        return items[:count]

    def add_quote(self, openid, text, author, source):
        text = (text or "").strip()
        if not text:
            return {"ok": False, "error": "内容不能为空"}
        if len(text) > 60:
            return {"ok": False, "error": "最多 60 字"}
        with self.conn() as c:
            cur = c.execute("INSERT INTO user_quotes(openid,text,author,source,created_at) VALUES(?,?,?,?,?)",
                            (openid, text, (author or "").strip()[:20], (source or "").strip()[:30], now_iso()))
            qid = cur.lastrowid
        return {"ok": True, "item": {"id": qid, "q": text, "author": author or "我",
                                     "title": source or "", "cat": "自添", "poem_id": 0,
                                     "mine": True, "key": text, "fav": False}}

    def update_quote(self, openid, qid, text, author, source):
        text = (text or "").strip()
        if not text:
            return {"ok": False, "error": "内容不能为空"}
        if len(text) > 60:
            return {"ok": False, "error": "最多 60 字"}
        try:
            qid = int(qid or 0)
        except (TypeError, ValueError):
            return {"ok": False, "error": "名言不存在"}
        author = (author or "").strip()[:20]
        source = (source or "").strip()[:30]
        with self.conn() as c:
            cur = c.execute("UPDATE user_quotes SET text=?,author=?,source=? WHERE id=? AND openid=?",
                            (text, author, source, qid, openid))
            if not cur.rowcount:
                return {"ok": False, "error": "只能修改自己添加的名言"}
        return {"ok": True, "item": {"id": qid, "q": text, "author": author or "我",
                                     "title": source, "cat": "自添", "poem_id": 0,
                                     "mine": True, "key": text, "fav": False}}

    def delete_quote(self, openid, qid):
        try:
            qid = int(qid or 0)
        except (TypeError, ValueError):
            return {"ok": False, "error": "名言不存在"}
        with self.conn() as c:
            c.execute("DELETE FROM user_quotes WHERE id=? AND openid=?", (qid, openid))
        return {"ok": True}

    def batch_delete_quotes(self, openid, ids):
        """批量删除自己添加的名言，别人的名言不会被删掉。"""
        clean = []
        for x in (ids if isinstance(ids, list) else []):
            try:
                qid = int(x)
            except (TypeError, ValueError):
                continue
            if qid > 0 and qid not in clean:
                clean.append(qid)
        if not clean:
            return {"ok": False, "error": "请先选择要删除的名言"}
        marks = ",".join("?" for _ in clean)
        with self.conn() as c:
            rows = c.execute("SELECT id FROM user_quotes WHERE openid=? AND id IN (%s)" % marks,
                             [openid] + clean).fetchall()
            deleted = [int(r["id"]) for r in rows]
            if deleted:
                c.executemany("DELETE FROM user_quotes WHERE openid=? AND id=?",
                              [(openid, qid) for qid in deleted])
        return {"ok": True, "deleted": deleted, "count": len(deleted)}

    # ------------------------------------------------------------ 诗友圈
    def user_posts(self):
        with self.conn() as c:
            rows = c.execute("SELECT * FROM user_posts ORDER BY id DESC LIMIT 200").fetchall()
        now = datetime.datetime.now()
        out = []
        for r in rows:
            p = self.ds.get(r["poem_id"]) if r["poem_id"] else None
            days_ago = 0
            try:
                dt = datetime.datetime.strptime(str(r["created_at"])[:19], "%Y-%m-%d %H:%M:%S")
                days_ago = max(0, (now.date() - dt.date()).days)
            except Exception:
                pass
            out.append({
                "id": "u%d" % r["id"], "author": (r["nick"] or "诗友"), "dynasty": "当代", "era": "动态",
                "author_type": "user",
                "poem_id": r["poem_id"] or 0, "poem_title": p["title"] if p else "",
                "quote": (p["plain"][:24] if p else ""), "text": r["text"],
                "likes": 3 + (int(r["id"]) * 37) % 26,
                "kind": "user", "days_ago": days_ago, "self": False, "created_at": r["created_at"], "replies": [],
                "_owner": r["openid"], "_nick": (r["nick"] or "").strip(),
                "_uid": public_uid(r["openid"]),
            })
        return out

    def _decorate_posts(self, openid, posts):
        """补齐点赞、回复，并按请求者 openid 判断是不是本人动态。"""
        with self.conn() as c:
            counts = {r["post_id"]: r["n"] for r in c.execute(
                "SELECT post_id, COUNT(*) AS n FROM likes GROUP BY post_id").fetchall()}
            liked = {r["post_id"] for r in c.execute(
                "SELECT post_id FROM likes WHERE openid=?", (openid,)).fetchall()}
            rep = {}
            for r in c.execute("SELECT post_id,openid,nick,text,created_at FROM replies ORDER BY id").fetchall():
                is_mine = r["openid"] == openid
                who = (r["nick"] or "").strip() or "诗友"
                if who == "我":
                    who = "诗友"
                rep.setdefault(r["post_id"], []).append({"who": who, "text": r["text"],
                                                         "mine": is_mine,
                                                         "created_at": r["created_at"]})
            now = now_iso()
            for r in c.execute("SELECT post_id,who,text,visible_at FROM auto_replies "
                               "WHERE visible_at<=? ORDER BY id", (now,)).fetchall():
                rep.setdefault(r["post_id"], []).append({"who": r["who"], "text": r["text"],
                                                         "mine": False, "auto": True,
                                                         "created_at": r["visible_at"]})
        items = []
        for p in posts:
            pid = str(p["id"])
            row = dict(p)
            owner = row.pop("_owner", None)
            uid = row.pop("_uid", None)
            nick = (row.pop("_nick", "") or "").strip()
            if owner is not None:
                uid = uid or public_uid(owner)
                is_mine = owner == openid
                row["self"] = is_mine
                row["author_type"] = "user"
                row["kind"] = "user"
                row["author_id"] = uid
                if is_mine:
                    # 动态里也显示用户当前昵称（改昵称后同步更新），不再统一显示成“我”
                    row["author"] = nick if nick and nick != "我" else "诗友"
                else:
                    shown = nick
                    if not shown or shown in ("我", "诗友"):
                        shown = "诗友" + uid[-4:]
                    row["author"] = shown
            else:
                row["self"] = bool(p.get("self"))
                row["author_id"] = p.get("author_id") or ""
            row["likes"] = int(p.get("likes") or 0) + counts.get(pid, 0)
            row["liked"] = pid in liked
            row["replies"] = list(p.get("replies") or []) + rep.get(pid, [])
            row["reply_count"] = len(row["replies"])
            items.append(row)
        return items

    def feed(self, openid, offset=0, limit=20, seed=None, scope="all"):
        """动态流：带 seed（换一批 / 刷新）时用户动态与 2026 条静态动态一起重排，用户发布的也会被换掉；
        不带 seed 时用户动态排在前面并标记“我”；scope="user" 时只返回用户（诗友）发布的动态。"""
        offset = max(0, int(offset or 0))
        limit = max(1, min(int(limit or 20), 50))
        scope = str(scope or "all").strip().lower()
        only_user = scope in ("user", "users", "friend", "friends")
        user_posts = self.user_posts()
        mine = [p for p in user_posts if p.get("_owner") == openid]
        others = [p for p in user_posts if p.get("_owner") != openid]
        user_all = mine + others
        if only_user:
            return self._decorate_posts(openid, user_all[offset:offset + limit]), len(user_all)
        static = [dict(p, id="s%s" % p["id"], self=False) for p in self.ds.friends.get("posts", [])]
        combined = user_all + static
        if seed:
            # 换一批时把用户发布的动态一起洗牌，不再固定置顶
            random.Random(str(seed)).shuffle(combined)
        # 首屏保证能看到当代网友原创古诗（每页至少 2 条时；limit=1 时优先保留最新动态本身）
        if limit > 1 and combined and not any(p.get("author_type") == "modern" for p in combined[:limit]):
            mi = next((i for i, p in enumerate(combined) if p.get("author_type") == "modern"), None)
            if mi is not None and mi >= limit:
                combined[limit - 1], combined[mi] = combined[mi], combined[limit - 1]
        total = len(combined)
        page = combined[offset:offset + limit]
        return self._decorate_posts(openid, page), total

    def post_detail(self, openid, post_id):
        """单条动态详情：u 前缀或 s 前缀动态都按 openid 判断本人。"""
        pid = str(post_id or "").strip()
        if not pid:
            return None
        if pid.startswith("u"):
            row = next((p for p in self.user_posts() if str(p["id"]) == pid), None)
            return self._decorate_posts(openid, [row])[0] if row else None
        raw = pid[1:] if pid.startswith("s") else pid
        for p in self.ds.friends.get("posts", []):
            if str(p.get("id")) == raw:
                return self._decorate_posts(openid, [dict(p, id="s%s" % p.get("id"), self=False)])[0]
        return None

    def like_post(self, openid, post_id):
        pid = str(post_id)
        with self.conn() as c:
            exists = c.execute("SELECT 1 FROM likes WHERE post_id=? AND openid=?", (pid, openid)).fetchone()
            if exists:
                c.execute("DELETE FROM likes WHERE post_id=? AND openid=?", (pid, openid))
                liked = False
            else:
                c.execute("INSERT INTO likes(post_id,openid,created_at) VALUES(?,?,?)", (pid, openid, now_iso()))
                liked = True
            n = c.execute("SELECT COUNT(*) AS n FROM likes WHERE post_id=?", (pid,)).fetchone()["n"]
        return {"ok": True, "liked": liked, "extra": n}

    def reply_post(self, openid, post_id, nick, text):
        text = (text or "").strip()[:120]
        if not text:
            return {"ok": False, "error": "回复不能为空"}
        nick = (nick or "").strip()[:16]
        if not nick or nick == "我":
            nick = self.get_nick(openid)
        with self.conn() as c:
            c.execute("INSERT INTO replies(post_id,openid,nick,text,created_at) VALUES(?,?,?,?,?)",
                      (str(post_id), openid, nick, text, now_iso()))
        return {"ok": True, "reply": {"who": nick, "text": text, "mine": True}}

    def get_nick(self, openid):
        with self.conn() as c:
            row = c.execute("SELECT nick FROM profile WHERE openid=?", (openid,)).fetchone()
        return (row["nick"] if row and row["nick"] else "诗友")

    def publish(self, openid, nick, text, poem_id=0):
        text = (text or "").strip()[:300]
        if not text:
            return {"ok": False, "error": "说点什么再发吧"}
        nick = (nick or "").strip()[:16]
        if not nick or nick == "我":
            nick = self.get_nick(openid)
        with self.conn() as c:
            cur = c.execute("INSERT INTO user_posts(openid,nick,text,poem_id,created_at) VALUES(?,?,?,?,?)",
                            (openid, nick, text, int(poem_id or 0), now_iso()))
            post_id = "u%d" % cur.lastrowid
        t = threading.Thread(target=self._auto_reply, args=(post_id, text, nick), daemon=True)
        t.start()
        return {"ok": True, "id": post_id}

    @staticmethod
    def _user_post_raw_id(post_id):
        pid = str(post_id or "").strip()
        if not pid.startswith("u"):
            return None
        try:
            n = int(pid[1:])
        except ValueError:
            return None
        return n if n > 0 else None

    def update_post(self, openid, post_id, text):
        """只能修改本人发布的动态。"""
        raw_id = self._user_post_raw_id(post_id)
        if not raw_id:
            return {"ok": False, "error": "只能修改自己发布的动态"}
        text = (text or "").strip()[:300]
        if not text:
            return {"ok": False, "error": "内容不能为空"}
        with self.conn() as c:
            row = c.execute("SELECT id,openid FROM user_posts WHERE id=?", (raw_id,)).fetchone()
            if not row:
                return {"ok": False, "error": "动态不存在或已删除"}
            if row["openid"] != openid:
                return {"ok": False, "error": "只能修改自己发布的动态"}
            c.execute("UPDATE user_posts SET text=? WHERE id=? AND openid=?", (text, raw_id, openid))
        return {"ok": True, "id": "u%d" % raw_id, "text": text}

    def delete_post(self, openid, post_id):
        """只能删除本人发布的动态，同时清理评论、点赞和待发自动回复。"""
        raw_id = self._user_post_raw_id(post_id)
        if not raw_id:
            return {"ok": False, "error": "只能删除自己发布的动态"}
        pid = "u%d" % raw_id
        with self.conn() as c:
            row = c.execute("SELECT id,openid FROM user_posts WHERE id=?", (raw_id,)).fetchone()
            if not row:
                return {"ok": False, "error": "动态不存在或已删除"}
            if row["openid"] != openid:
                return {"ok": False, "error": "只能删除自己发布的动态"}
            c.execute("DELETE FROM user_posts WHERE id=? AND openid=?", (raw_id, openid))
            c.execute("DELETE FROM likes WHERE post_id=?", (pid,))
            c.execute("DELETE FROM replies WHERE post_id=?", (pid,))
            c.execute("DELETE FROM auto_replies WHERE post_id=?", (pid,))
        return {"ok": True, "id": pid}

    def batch_delete_posts(self, openid, ids):
        """批量删除本人发布的动态，返回实际删除的 id。"""
        raw_ids = []
        for x in (ids if isinstance(ids, list) else []):
            raw = self._user_post_raw_id(x)
            if raw and raw not in raw_ids:
                raw_ids.append(raw)
        if not raw_ids:
            return {"ok": False, "error": "请先选择要删除的动态"}
        deleted = []
        with self.conn() as c:
            for raw_id in raw_ids:
                row = c.execute("SELECT id,openid FROM user_posts WHERE id=?", (raw_id,)).fetchone()
                if not row or row["openid"] != openid:
                    continue
                pid = "u%d" % raw_id
                c.execute("DELETE FROM user_posts WHERE id=? AND openid=?", (raw_id, openid))
                c.execute("DELETE FROM likes WHERE post_id=?", (pid,))
                c.execute("DELETE FROM replies WHERE post_id=?", (pid,))
                c.execute("DELETE FROM auto_replies WHERE post_id=?", (pid,))
                deleted.append(pid)
        return {"ok": True, "deleted": deleted, "count": len(deleted)}

    def user_profile_by_name(self, openid, name, uid=""):
        """按诗友号（优先）或昵称查找诗友主页；允许重名，点具体诗友时用 uid 区分。"""
        name = str(name or "").strip()
        uid = str(uid or "").strip()
        if not name and not uid:
            return None
        decorated = self._decorate_posts(openid, self.user_posts())
        if uid:
            posts = [p for p in decorated if p.get("author_id") == uid]
        else:
            posts = [p for p in decorated if p.get("author") == name or p.get("author_id") == name]
        if posts:
            uid = posts[0].get("author_id") or ""
            pname = posts[0].get("author") or name
            if pname == "我":
                pname = self.get_nick(openid)
            is_me = any(p.get("self") for p in posts)
            author = {
                "name": pname, "dynasty": "当代诗友", "years": "诗友圈 · 当代诗友",
                "bio": ("这是你自己的诗友主页，发布的动态会同步出现在诗友圈。" if is_me
                        else "诗友圈里的一位诗友，喜欢古诗文，也会分享自己的背诵日常。"),
                "user_profile": True, "author_id": uid,
            }
            return {"ok": True, "author": author, "works": [], "posts": posts[:30],
                    "total": 0, "user_profile": True}
        if name == "诗友":
            author = {"name": "诗友", "dynasty": "诗友圈", "years": "未设置昵称",
                      "bio": "这是诗友圈的默认昵称。还没有设置昵称的诗友会显示在这里；可以在「我的」页点“改昵称”换一个专属名字。",
                      "user_profile": True, "author_id": ""}
            return {"ok": True, "author": author, "works": [], "posts": [],
                    "total": 0, "user_profile": True}
        return None

    def _auto_reply(self, post_id, text, nick):
        """诗友发布后，过几秒由一位古代诗人以本人口吻回帖。"""
        try:
            who, bio = "苏轼", "北宋文学家，一生宦海沉浮，旷达自适。"
            counts = {}
            for x in self.ds.index:
                counts[x.get("author")] = counts.get(x.get("author"), 0) + 1
            ranked = [n for n, _ in sorted(counts.items(), key=lambda kv: -kv[1])]
            candidates = [(n, self.ds.authors.get(n) or {}) for n in ranked[:160]]
            candidates = [(n, a) for n, a in candidates
                          if len((a.get("bio") or "").strip()) >= 24]
            if candidates:
                name, info = random.choice(candidates)
                who = name
                bio = (info.get("bio") or "")[:110]
            reply = ""
            if self.llm.enabled:
                prompt = ("你是%s。%s\n"
                          "你在诗友圈看到诗友「%s」发了一条动态：%s\n"
                          "请用你本人的口吻回一句评论，20到45个字，可以有你的性情、经历或诗句的影子，"
                          "不要自称AI，不要解释，不要加引号。" % (who, bio, nick, text[:120]))
                try:
                    out, _err = self.llm.chat([{"role": "user", "content": prompt}],
                                              max_tokens=160, temperature=0.9, timeout=15)
                    reply = (out or "").strip().strip("“”\"'")
                except Exception:
                    reply = ""
            if not reply or len(reply) < 4:
                reply = random.choice([
                    "读来有意思，胸中似有块垒，不妨再写下去。",
                    "此语有真味，若在当年，定当与你浮一大白。",
                    "诗心难得。世间烦扰不少，且向文字里寻个自在。",
                    "字里有余味，改日得闲，再与你细论。",
                    "我半生漂泊，读你这一句，倒像遇见旧友。",
                ])
            reply = reply[:80]
            delay = random.randint(4, 8)
            visible = (datetime.datetime.now() + datetime.timedelta(seconds=delay)).strftime("%Y-%m-%d %H:%M:%S")
            try:
                post_num = int(str(post_id).lstrip("u"))
            except Exception:
                return
            with self.conn() as c:
                # 动态若已被删除（例如测试数据清理），后台回复不再写入孤儿数据
                if not c.execute("SELECT 1 FROM user_posts WHERE id=?", (post_num,)).fetchone():
                    return
                c.execute("INSERT INTO auto_replies(post_id,who,text,visible_at,created_at) VALUES(?,?,?,?,?)",
                          (post_id, who, reply, visible, now_iso()))
                if random.random() < 0.45:
                    second = random.choice([
                        "附议。读诗如对故人，未必句句求解。",
                        "这一句我也喜欢，收进日课里了。",
                        "后生可畏，愿多读多写，不必急着像谁。",
                    ])
                    delay2 = delay + random.randint(6, 12)
                    visible2 = (datetime.datetime.now() + datetime.timedelta(seconds=delay2)).strftime("%Y-%m-%d %H:%M:%S")
                    c.execute("INSERT INTO auto_replies(post_id,who,text,visible_at,created_at) VALUES(?,?,?,?,?)",
                              (post_id, random.choice(["谢灵运", "陶渊明", "李清照", "辛弃疾", "杜甫"]),
                               second, visible2, now_iso()))
        except Exception:
            pass

    # ------------------------------------------------------------ 问答
    def ask(self, question):
        rule = self.qa.answer(question)
        resp = dict(rule)
        resp["engine"] = "rule"
        resp["llm"] = {"enabled": self.llm.enabled, "model": self.llm.model}
        q = question or ""
        detailed = any(k in q for k in ("解释", "为什么", "为何", "如何", "举例", "区别", "比较",
                                        "不同", "相似", "赏析", "分析", "评价", "看法", "谈谈",
                                        "讲讲", "说说", "详细", "展开", "背景"))
        followup = any(k in q for k in ("只有", "还有", "除了", "别的", "其他", "更多",
                                        "哪些", "哪几", "是不是", "是否", "吗", "呢",
                                        "类似", "相关"))
        pure_tips = rule.get("kind") == "tips" or "怎么背" in q or "如何背" in q
        recommend_q = any(k in q for k in ("推荐", "找几首", "来几首", "关于", "有哪些", "几首"))
        # 诗库已收录创作背景 / 赏析 / 翻译 / 情感 / 作者等资料时直接用诗库结果秒回，不绕道拓展回答。
        local_fields = rule.get("kind") == "poem" and rule.get("confidence") == "high" and not recommend_q and any(
            k in q for k in ("翻译", "意思", "情感", "表达", "赏析", "手法", "背景", "创作", "作者",
                             "朝代", "字词", "注音", "名句", "重点句", "主旨", "中心"))
        # 规则能直接答的简单题保持秒回；鉴赏、比较、追问、数量/否定类问题、主题推荐交给拓展回答。
        need_llm = rule.get("confidence") != "high" or detailed or recommend_q or (
            followup and rule.get("kind") in ("poem", "recommend", "search", "fallback"))
        if local_fields:
            need_llm = False
        if pure_tips:
            need_llm = False
        if need_llm and self.llm.enabled:
            ctx = self.context_for(question, rule)
            text, err = self.llm.ask(question, ctx)
            if text:
                resp["answer"] = plain_llm_text(text)
                resp["engine"] = "ernie"
                resp["source"] = "拓展回答"
                resp["confidence"] = "high"
            else:
                resp["engine_error"] = err
                if err and "account_overdue" in err:
                    resp["note"] = "当前拓展回答额度不足，先给出诗库检索结果；稍后会自动重试。"
                else:
                    resp["note"] = "拓展回答暂时不可用，先给出诗库检索结果；稍后会自动重试。"
        elif need_llm:
            resp["note"] = "以下来自诗库检索；更多问法稍后会补充回答。"
        return resp

    def related_poems(self, question, rule, limit=6):
        """找同作者/同主题的候选诗文，给拓展回答做事实参考（如“王维的送别诗还有哪些”）。"""
        ref = rule.get("ref") or {}
        ref_id = ref.get("poem_id")
        ref_p = self.ds.get(ref_id) if ref_id else None
        author = self.qa.find_author(question) or (ref_p.get("author") if ref_p else "")
        themes = [k for k in ("送别", "思乡", "边塞", "爱国", "田园", "山水", "春天", "夏天",
                              "秋天", "冬天", "月亮", "友情", "爱情", "壮志", "高洁") if k in question]
        if "离别" in question or "离愁" in question or "别离" in question:
            themes.append("送别")
        if "爱恋" in question or "恋爱" in question or "相思" in question or "闺怨" in question:
            themes.append("爱情")
        if "乡愁" in question or "故乡" in question or "思归" in question:
            themes.append("思乡")
        themes = list(dict.fromkeys(themes))
        if not themes and ref_p and ref_p.get("emotion"):
            themes = [ref_p.get("emotion")]
        theme_tokens = {"送别": ("送别", "送", "渭城", "阳关", "折柳", "离别", "别离"),
                        "思乡": ("思乡", "乡愁", "故乡", "思归", "客"),
                        "爱情": ("爱情", "爱恋", "相思", "闺怨", "恋人", "情"),
                        "友情": ("友情", "朋友", "赠", "友谊"),
                        "爱国": ("爱国", "忧国", "报国", "国破"),
                        "田园": ("田园", "农家", "乡村", "田"),
                        "壮志": ("壮志", "豪情", "抱负", "报国")}
        scored, seen = [], set()
        for p in self.ds.poems:
            if p.get("id") == ref_id:
                continue
            title = p.get("title") or ""
            emotion = p.get("emotion") or ""
            analysis = p.get("analysis") or ""
            same_author = bool(author) and p.get("author") == author
            title_hit = any(tok and tok in title for t in themes for tok in theme_tokens.get(t, (t,)))
            theme_hit = any(t and t in emotion for t in themes) or \
                        any(tok and tok in analysis for t in themes for tok in theme_tokens.get(t, (t,)))
            if author:
                if not (same_author and (theme_hit or title_hit or not themes)):
                    continue
            elif not (themes and (theme_hit or title_hit)):
                continue
            key = (title, p.get("author"))
            if key in seen:
                continue
            seen.add(key)
            score = 4 + (3 if title_hit else 0) + (2 if theme_hit else 0) + \
                    (2 if p.get("famous") else 0) + (1 if same_author else 0)
            scored.append((score, p))
        scored.sort(key=lambda x: (-x[0], x[1].get("id") or 0))
        picked, used = [], set()
        for _, p in scored:
            key = (p.get("title"), p.get("author"))
            if key in used:
                continue
            used.add(key)
            picked.append(p)
            if len(picked) >= limit:
                break
        # 没有具体主题时，同作者作品太少可补几首最有名的作品供参考
        if author and not themes and len(picked) < min(limit, 4):
            extras = [(2 if p.get("famous") else 0, p) for p in self.ds.poems
                      if p.get("author") == author and p.get("id") != ref_id
                      and (p.get("title"), p.get("author")) not in used]
            extras.sort(key=lambda x: (-x[0], x[1].get("id") or 0))
            for _, p in extras[:limit - len(picked)]:
                picked.append(p)
                used.add((p.get("title"), p.get("author")))
        return picked

    def context_for(self, question, rule):
        parts = []
        ref = rule.get("ref") or {}
        p = self.ds.get(ref.get("poem_id")) if ref else None
        if p:
            parts.append("《%s》%s（%s）\n%s" % (p["title"], p["author"], p["dynasty"], p["content"]))
            if p.get("translation"):
                parts.append("参考翻译：" + p["translation"])
            if p.get("analysis"):
                parts.append("参考赏析：" + p["analysis"])
            if p.get("notes"):
                parts.append("字词：" + "；".join("%s（%s）%s" % (n["w"], n["py"], n["g"])
                                                 for n in p["notes"][:6]))
        author = self.qa.find_author(question) or (p.get("author") if p else "")
        if author:
            a = self.ds.author(author) or {}
            if a.get("bio"):
                parts.append("%s小传：%s" % (author, a["bio"]))
        related = self.related_poems(question, rule)
        if related:
            lines = []
            for rp in related:
                first = (rp.get("lines") or [{}])[0].get("text") or (rp.get("plain") or "")[:24]
                lines.append("·《%s》%s（%s）%s：%s" % (rp["title"], rp["author"], rp["dynasty"],
                                                       rp.get("emotion") or "", first))
            if author:
                parts.append("诗库中的同作者/同主题候选（供核对，不要漏掉符合主题的篇目）：\n" + "\n".join(lines))
            else:
                parts.append("诗库中命中所问主题的候选诗词（供参考，推荐时优先从中挑选并简要说明理由）：\n" + "\n".join(lines))
        return "\n".join(parts)


class Handler(BaseHTTPRequestHandler):
    server_version = "ShiSongXiaoJian/3.0"
    protocol_version = "HTTP/1.1"
    timeout = 25  # 手机浏览器常保留长连接，超时回收，避免断网后陈旧连接堆积
    app = None

    def log_message(self, fmt, *args):
        # 控制台只保留五项启动信息，不刷请求日志；需要排查时设置 SHISONG_DEBUG=1
        if os.environ.get("SHISONG_DEBUG"):
            try:
                sys.stdout.write("[%s] %s\n" % (datetime.datetime.now().strftime("%H:%M:%S"), fmt % args))
            except Exception:
                pass

    def handle(self):
        # 客户端（浏览器刷新、小程序重试、端口探测等）在读到请求行之前就断开连接时，
        # 标准库会抛 ConnectionResetError / ConnectionAbortedError / BrokenPipeError /
        # EOFError；这些属于正常断连，静默吞掉，不往控制台刷整段堆栈。
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, EOFError):
            return

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Openid")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send(self, body, ctype, status=200, extra=None, allow_gzip=True):
        accept = self.headers.get("Accept-Encoding") or ""
        use_gzip = allow_gzip and len(body) > 1400 and "gzip" in accept.lower()
        if use_gzip:
            body = gzip.compress(body, 5)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.cors()
        self.end_headers()
        self.wfile.write(body)

    def audio_out(self, path):
        if not path or not os.path.isfile(path):
            self.json_out({"ok": False, "error": "语音生成失败"}, 500)
            return
        with open(path, "rb") as f:
            body = f.read()
        self._send(body, "audio/wav", 200,
                   extra={"Cache-Control": "public, max-age=86400"}, allow_gzip=False)

    def json_out(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(body, "application/json; charset=utf-8", status)

    def text_out(self, text, status=200, ctype="text/plain; charset=utf-8"):
        self._send(text.encode("utf-8"), ctype, status)

    def file_out(self, path):
        if not os.path.isfile(path):
            self.json_out({"ok": False, "error": "not found"}, 404)
            return
        ext = os.path.splitext(path)[1].lower()
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ext == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif ext in (".html", ".css", ".svg", ".json"):
            ctype += "; charset=utf-8"
        with open(path, "rb") as f:
            body = f.read()
        self._send(body, ctype)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(parsed.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if path.startswith("/api/"):
                return self.api_get(path, qs)
            return self.static(path)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            self.json_out({"ok": False, "error": str(e)}, 500)

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(parsed.path)
            length = int(self.headers.get("Content-Length") or 0)
            big_paths = ("/api/asr", "/api/ocr", "/api/transcribe")
            max_body = 24_000_000 if path in big_paths else 2_000_000
            if length > max_body:
                return self.json_out({"ok": False, "error": "请求过大，请换小一点的文件"}, 413)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                return self.json_out({"ok": False, "error": "JSON 格式错误"}, 400)
            if not isinstance(body, dict):
                body = {}
            return self.api_post(path, body)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            self.json_out({"ok": False, "error": str(e)}, 500)

    def openid(self):
        return (self.headers.get("X-Openid") or "guest").strip()[:64] or "guest"

    # ------------------------------------------------------------ GET
    def api_get(self, path, qs):
        app = self.app

        def one(k, default=""):
            return (qs.get(k) or [default])[0]

        if path == "/api/health":
            return self.json_out({"ok": True, "time": now_iso(), "stats": app.ds.stats(),
                                  "llm": app.llm.status(), "tts": app.tts.status(),
                                  "validation": app.ds.validation.get("ok")})
        if path == "/api/network":
            port = self.server.server_address[1] if self.server.server_address else RUNTIME_PORTS["http"]
            ip = local_ip()
            ips = lan_ips()
            mp = sync_miniprogram_config(ip, port)
            https_port = RUNTIME_PORTS.get("https") or 0
            return self.json_out({
                "ok": True,
                "local_url": "http://127.0.0.1:%d" % port,
                "lan_url": "http://%s:%d" % (ip, port),
                "lan_urls": ["http://%s:%d" % (x, port) for x in ips],
                "tcp_port": RUNTIME_PORTS.get("tcp") or 0,
                "https_url": ("https://%s:%d" % (ip, https_port)) if https_port else "",
                "miniprogram_config": mp,
            })
        if path == "/api/bootstrap":
            data = app.ds.bootstrap()
            data["quote"] = app.ds.quote_of_day()
            data["quotes"] = app.quote_cards(self.openid(), 24)
            data["llm"] = app.llm.status()
            data["asr"] = app.asr.status()
            data["tts"] = app.tts.status()
            data["qa_suggestions"] = SUGGESTIONS
            data["validation"] = {"ok": app.ds.validation.get("ok"),
                                  "errors": (app.ds.validation.get("summary") or {}).get("errors")}
            return self.json_out({"ok": True, **data})
        if path == "/api/poems":
            if one("compact", "") in ("1", "true", "yes"):
                items = app.ds.search_compact(one("q"), one("stage"), one("genre"), one("emotion"),
                                              one("author"), one("dynasty"), one("featured"))
                return self.json_out({"ok": True, "items": items, "total": len(items)})
            if one("ids_only", "") in ("1", "true", "yes"):
                ids = app.ds.search_ids(one("q"), one("stage"), one("genre"), one("emotion"),
                                        one("author"), one("dynasty"), one("featured"))
                return self.json_out({"ok": True, "ids": ids, "total": len(ids)})
            items, total = app.ds.search(one("q"), one("stage"), one("genre"), one("emotion"),
                                         one("author"), one("dynasty"), one("offset", 0), one("limit", 60),
                                         one("featured"), one("seed"), one("order", ""))
            return self.json_out({"ok": True, "items": items, "total": total,
                                 "has_more": int(one("offset", 0)) + len(items) < total})
        if path == "/api/poem":
            p = app.resolve_poem(one("id", "0"), self.openid())
            if not p:
                return self.json_out({"ok": False, "error": "诗文不存在"}, 404)
            return self.json_out({"ok": True, "poem": app.poem_payload(p, self.openid())})
        if path == "/api/random-poem":
            ex = [x for x in re.split(r"[,\s]+", one("exclude", "")) if x.strip()]
            p = app.ds.random_poem(ex)
            if not p:
                return self.json_out({"ok": False, "error": "诗库为空"}, 404)
            return self.json_out({"ok": True, "poem": app.poem_payload(p, self.openid())})
        if path == "/api/author":
            a = app.ds.author(one("name")) if one("name") else None
            if not a:
                up = app.user_profile_by_name(self.openid(), one("name"), one("uid"))
                if up:
                    return self.json_out(up)
                return self.json_out({"ok": False, "error": "没有找到这位作者或诗友"}, 404)
            works = [x for x in app.ds.index if x["author"] == a["name"]]
            posts = [dict(p, id="s%s" % p["id"], self=False) for p in app.ds.friends.get("posts", [])
                     if p.get("author") == a["name"] and p.get("author_type") != "modern"]
            posts.sort(key=lambda x: int(x.get("days_ago") or 0))
            posts = app._decorate_posts(self.openid(), posts[:30])
            return self.json_out({"ok": True, "author": public_author(a), "works": works[:120],
                                  "posts": posts, "total": len(works)})
        if path == "/api/lucky":
            return self.json_out({"ok": True, "lucky": app.ds.lucky_poem(self.openid())})
        if path == "/api/blank":
            p = app.resolve_poem(one("poem_id", "0"), self.openid())
            if not p:
                return self.json_out({"ok": False, "error": "诗文不存在"}, 404)
            unit = "sentence" if one("unit", "char") == "sentence" else "char"
            count = int(one("count", "8"))
            nonce = one("nonce", "") or one("seed", "")
            seed = None
            if nonce:
                if nonce.isdigit():
                    seed = int(nonce)
                else:
                    seed = int(hashlib.md5(nonce.encode("utf-8")).hexdigest()[:8], 16)
            if unit == "sentence":
                sents = app.ds.sentences(p)
                indices = app.ds.blank_sentences(p, count, seed=seed)
                return self.json_out({
                    "ok": True, "poem_id": p["id"], "unit": "sentence",
                    "sentence_indices": indices,
                    "sentences": [sents[i] for i in indices],
                    "count": len(indices),
                })
            positions = app.ds.blank_positions(p, count, seed=seed)
            return self.json_out({"ok": True, "poem_id": p["id"], "unit": "char",
                                  "positions": positions,
                                  "chars": [p["plain"][i] for i in positions], "count": len(positions)})
        if path == "/api/quotes":
            exclude = [x for x in (one("exclude", "") or "").split("|") if x.strip()]
            return self.json_out({"ok": True, "items": app.quote_cards(self.openid(),
                                                                       int(one("limit", "24")), exclude)})
        if path == "/api/quote":
            return self.json_out({"ok": True, "quote": app.ds.quote_of_day()})
        if path == "/api/qa/suggestions":
            exclude = [x for x in one("exclude", "").split("|") if x.strip()]
            return self.json_out({"ok": True, "items": pick_suggestions(exclude, int(one("count", "8")))})
        if path == "/api/friends/post":
            post = app.post_detail(self.openid(), one("id", ""))
            if not post:
                return self.json_out({"ok": False, "error": "动态不存在"}, 404)
            return self.json_out({"ok": True, "post": post})
        if path == "/api/friends":
            scope = one("scope", "") or one("filter", "") or "all"
            if scope in ("1", "user", "users", "friend", "friends"):
                scope = "user"
            else:
                scope = "all"
            items, total = app.feed(self.openid(), one("offset", 0), one("limit", 20), one("seed", ""), scope)
            return self.json_out({"ok": True, "items": items, "total": total, "scope": scope,
                                  "user_total": len(app.user_posts()),
                                  "static_total": len(app.ds.friends.get("posts", [])),
                                  "has_more": int(one("offset", 0)) + len(items) < total})
        if path == "/api/favorites":
            oid = self.openid()
            qfavs = app.quote_favorites(oid)
            lfavs = app.line_favorites(oid)
            return self.json_out({"ok": True, "ids": app.favorites(oid),
                                  "quote_keys": [x["key"] for x in qfavs],
                                  "quote_items": qfavs[:120],
                                  "line_items": lfavs[:120]})
        if path == "/api/plans":
            items = app.study_plans(self.openid())
            return self.json_out({"ok": True, "items": items})
        if path == "/api/records":
            return self.json_out({"ok": True, "records": app.records(self.openid(), one("limit", 30))})
        if path == "/api/profile":
            return self.json_out({"ok": True, **app.profile(self.openid())})
        if path == "/api/achievements":
            return self.json_out({"ok": True, **app.evaluate_achievements(self.openid())})
        if path == "/api/customs":
            return self.json_out({"ok": True, "items": app.custom_list(self.openid())})
        if path == "/api/games/stats":
            return self.json_out(app.game_stats(self.openid()))
        if path == "/api/metrics":
            return self.json_out({"ok": True, "metrics": app.ds.metrics})
        if path == "/api/llm/status":
            return self.json_out({"ok": True, **app.llm.status()})
        if path == "/api/asr/status":
            return self.json_out({"ok": True, **app.asr.status()})
        if path == "/api/tts/status":
            return self.json_out({"ok": True, **app.tts.status()})
        if path == "/api/tts":
            pid = one("poem_id", "")
            text = one("text", "")
            part = one("part", "all")
            if pid:
                p = app.resolve_poem(pid, self.openid())
                if not p:
                    return self.json_out({"ok": False, "error": "诗文不存在"}, 404)
                content = re.sub(r"\s*\n\s*", "，", str(p.get("content") or "")).strip()
                if part == "title":
                    text = "《%s》" % p["title"]
                elif part == "content":
                    text = content
                elif p.get("custom"):
                    text = "《%s》。%s" % (p["title"], content)
                else:
                    text = "《%s》。%s，%s朝代，%s。%s" % (
                        p["title"], p["author"], p.get("dynasty") or "", p["author"], content)
            if not text.strip():
                return self.json_out({"ok": False, "error": "缺少朗读文本"}, 400)
            wav = app.tts.synthesize(text)
            if not wav:
                return self.json_out({"ok": False, "error": "本机语音朗读暂不可用"}, 500)
            return self.audio_out(wav)
        return self.json_out({"ok": False, "error": "接口不存在"}, 404)

    # ------------------------------------------------------------ POST
    def api_post(self, path, body):
        app = self.app
        openid = self.openid()
        if path == "/api/check":
            p = app.resolve_poem(body.get("poem_id"), openid)
            if not p:
                return self.json_out({"ok": False, "error": "诗文不存在"}, 404)
            mode = body.get("mode") or "text"
            if mode == "blank":
                unit = "sentence" if body.get("unit") == "sentence" else "char"
                count = int(body.get("count") or (4 if unit == "sentence" else 8))
                if unit == "sentence":
                    sents = app.ds.sentences(p)
                    raw_idx = body.get("sentence_indices")
                    indices = []
                    if isinstance(raw_idx, list):
                        for x in raw_idx:
                            try:
                                si = int(x)
                            except (TypeError, ValueError):
                                continue
                            if 0 <= si < len(sents) and si not in indices:
                                indices.append(si)
                    else:
                        indices = app.ds.blank_sentences(p, count)
                    indices.sort()
                    if not indices:
                        return self.json_out({"ok": False, "error": "至少选择一句挖空"}, 400)
                    result = check_blank_sentences(p, sents, indices, body.get("answers") or {})
                    result["sentence_indices"] = indices
                    result["unit"] = "sentence"
                else:
                    raw_positions = body.get("positions")
                    if isinstance(raw_positions, list) and raw_positions:
                        positions = []
                        for x in raw_positions:
                            try:
                                pos = int(x)
                            except (TypeError, ValueError):
                                continue
                            if 0 <= pos < len(p["plain"]) and pos not in positions:
                                positions.append(pos)
                        positions.sort()
                    else:
                        positions = app.ds.blank_positions(p, count)
                    if not positions:
                        return self.json_out({"ok": False, "error": "至少选择一个挖空位置"}, 400)
                    body["positions"] = positions
                    result = check_blank(p, positions, body.get("answers") or {})
                    result["positions"] = positions
                    result["unit"] = "char"
            elif mode == "voice":
                result = check_voice(p, str(body.get("text") or ""))
            else:
                result = check_text(p, str(body.get("text") or ""))
            save = body.get("save", True)
            if save and mode in ("voice", "text", "blank") and not (mode == "voice" and int(result.get("got_len") or 0) <= 0):
                rid = app.add_record(openid, p["id"], mode, result, body.get("seconds") or 0)
                result["record_id"] = rid
            try:
                result["seconds"] = max(0, min(int(body.get("seconds") or 0), 36000))
            except (TypeError, ValueError):
                result["seconds"] = 0
            ach = app.evaluate_achievements(openid)
            return self.json_out({"ok": True, "result": result,
                                  "new_achievements": ach["newly"],
                                  "poem": {"id": p["id"], "title": p["title"], "author": p["author"],
                                           "dynasty": p["dynasty"], "custom": bool(p.get("custom"))}})
        if path == "/api/ask":
            q = str(body.get("question") or "").strip()[:300]
            asked = body.get("exclude") or []
            if not isinstance(asked, list):
                asked = []
            resp = app.ask(q)
            resp["suggestions"] = pick_suggestions([str(x) for x in asked] + [q], 8)
            return self.json_out({"ok": True, **resp})
        if path == "/api/asr":
            audio = body.get("audio") or ""
            if not audio:
                return self.json_out({"ok": False, "error": "缺少音频数据"}, 400)
            fmt = (body.get("format") or "wav").lower()
            rate = int(body.get("rate") or 16000)
            try:
                raw = base64.b64decode(audio)
            except Exception:
                return self.json_out({"ok": False, "error": "音频数据无效"}, 400)
            if not raw:
                return self.json_out({"ok": False, "error": "音频为空"}, 400)
            if raw[:4] == b"RIFF":
                fmt = "wav"
            elif fmt in ("pcm", "raw", "s16le") or (raw[:4] != b"OggS" and raw[:3] != b"ID3" and raw[:2] != b"\xff\xfb"):
                # 微信 RecorderManager 的 PCM 帧 / 最终文件是裸 16bit PCM，补上 WAV 头再送语音识别（sherpa-onnx）
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(int(body.get("channels") or 1))
                    wf.setsampwidth(2)
                    wf.setframerate(rate)
                    wf.writeframes(raw)
                raw = buf.getvalue()
                fmt = "wav"
                audio = base64.b64encode(raw).decode("ascii")
            elif fmt in ("pcm", "raw", "s16le"):
                fmt = "pcm"
            text, err = app.asr.recognize(audio, fmt, rate)
            if err:
                return self.json_out({"ok": False, "error": err}, 400)
            return self.json_out({"ok": True, "text": text})
        if path == "/api/transcribe":
            audio = body.get("audio") or ""
            if not audio:
                return self.json_out({"ok": False, "error": "缺少音频数据"}, 400)
            try:
                raw = base64.b64decode(audio)
            except Exception:
                return self.json_out({"ok": False, "error": "音频数据无效"}, 400)
            text, duration, err = transcribe_audio(raw, body.get("filename") or "audio.wav", app.asr)
            if err:
                return self.json_out({"ok": False, "error": err}, 400)
            return self.json_out({"ok": True, "text": text, "duration": duration, "chars": len(text)})
        if path == "/api/ocr":
            data_b64 = body.get("data") or body.get("image") or body.get("file") or ""
            if not data_b64:
                return self.json_out({"ok": False, "error": "缺少文件数据"}, 400)
            try:
                raw = base64.b64decode(data_b64)
            except Exception:
                return self.json_out({"ok": False, "error": "文件数据无效"}, 400)
            if not raw:
                return self.json_out({"ok": False, "error": "文件为空"}, 400)
            filename = str(body.get("filename") or "upload.png")[:120]
            try:
                text = extract_text(filename, raw)
            except Exception as e:
                return self.json_out({"ok": False, "error": str(e)[:120]}, 400)
            return self.json_out({"ok": True, "text": text, "chars": len(text), "filename": filename})
        if path == "/api/custom/save":
            return self.json_out(app.save_custom(openid, body))
        if path == "/api/game/start":
            return self.json_out(app.game_start(openid, str(body.get("kind") or "chain"),
                                                body.get("stage") or body.get("grade") or ""))
        if path == "/api/game/answer":
            return self.json_out(app.game_answer(openid, body))
        if path == "/api/favorites":
            return self.json_out(app.toggle_favorite(openid, body.get("poem_id"),
                                                     body.get("action") or "toggle"))
        if path == "/api/favorites/batch":
            return self.json_out(app.batch_favorite(openid, body.get("poem_ids") or body.get("ids"),
                                                    body.get("action") or "add"))
        if path == "/api/favorites/quote":
            return self.json_out(app.toggle_quote_favorite(
                openid, body.get("q") or body.get("text"), body.get("author") or "",
                body.get("source") or body.get("title") or "", body.get("poem_id") or 0,
                body.get("action") or "toggle"))
        if path == "/api/favorites/line":
            return self.json_out(app.toggle_line_favorite(
                openid, body.get("poem_id"), body.get("line_index"), body.get("action") or "toggle"))
        if path == "/api/quotes":
            return self.json_out(app.add_quote(openid, body.get("text"), body.get("author"),
                                               body.get("source")))
        if path == "/api/quotes/update":
            return self.json_out(app.update_quote(openid, body.get("id") or 0, body.get("text"),
                                                  body.get("author"), body.get("source")))
        if path == "/api/quotes/delete":
            return self.json_out(app.delete_quote(openid, body.get("id") or 0))
        if path == "/api/quotes/batch_delete":
            return self.json_out(app.batch_delete_quotes(openid, body.get("ids") or body.get("ids_list") or []))
        if path == "/api/plans":
            return self.json_out(app.save_plan(openid, body))
        if path == "/api/plans/poems":
            return self.json_out(app.plan_poems_op(openid, body))
        if path == "/api/friends/update":
            return self.json_out(app.update_post(openid, body.get("id"), body.get("text")))
        if path == "/api/friends/delete":
            return self.json_out(app.delete_post(openid, body.get("id")))
        if path == "/api/friends/batch_delete":
            return self.json_out(app.batch_delete_posts(openid, body.get("ids") or body.get("id_list") or []))
        if path == "/api/friends":
            return self.json_out(app.publish(openid, body.get("nick"), body.get("text"),
                                             body.get("poem_id") or 0))
        if path == "/api/friends/like":
            return self.json_out(app.like_post(openid, body.get("id")))
        if path == "/api/friends/reply":
            return self.json_out(app.reply_post(openid, body.get("id"), body.get("nick"),
                                                body.get("text")))
        if path == "/api/profile":
            return self.json_out(app.set_nick(openid, body.get("nick")))
        if path == "/api/records/batch_delete":
            raw_ids = body.get("ids") or []
            if not isinstance(raw_ids, list):
                return self.json_out({"ok": False, "error": "缺少要删除的记录"}, 400)
            ids = []
            for x in raw_ids:
                try:
                    n = int(x)
                except (TypeError, ValueError):
                    continue
                if n > 0 and n not in ids:
                    ids.append(n)
            ids = ids[:200]
            if not ids:
                return self.json_out({"ok": False, "error": "请先勾选要删除的记录"}, 400)
            marks = ",".join("?" for _ in ids)
            with app.conn() as c:
                cur = c.execute("DELETE FROM records WHERE openid=? AND id IN (%s)" % marks, [openid] + ids)
                deleted = cur.rowcount
            return self.json_out({"ok": True, "count": deleted})
        if path == "/api/records/clear":
            with app.conn() as c:
                c.execute("DELETE FROM records WHERE openid=?", (openid,))
            return self.json_out({"ok": True})
        return self.json_out({"ok": False, "error": "接口不存在"}, 404)

    # ------------------------------------------------------------ 静态
    def static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        rel = path.lstrip("/").replace("/", os.sep)
        base = os.path.abspath(WEB)
        target = os.path.abspath(os.path.join(base, rel))
        if not target.startswith(base + os.sep) and target != base:
            return self.json_out({"ok": False, "error": "forbidden"}, 403)
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if os.path.isfile(target):
            return self.file_out(target)
        if "." not in os.path.basename(path):
            return self.file_out(os.path.join(WEB, "index.html"))
        return self.json_out({"ok": False, "error": "not found"}, 404)


def _probe_route_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return ""


def _usable_ipv4(ip):
    try:
        parts = [int(x) for x in str(ip).split(".")]
        if len(parts) != 4 or any(p < 0 or p > 255 for p in parts):
            return False
    except Exception:
        return False
    return not (parts[0] == 127 or (parts[0] == 169 and parts[1] == 254) or parts[0] == 0)


def _is_private_172(ip):
    """172.16.0.0/12 是合法私网（校园网/企业网常见），不能和 172.30 的 VPN 网卡一概而论。"""
    try:
        parts = [int(x) for x in str(ip).split(".")]
        return len(parts) == 4 and parts[0] == 172 and 16 <= parts[1] <= 31
    except Exception:
        return False


def lan_ips():
    """列出当前可用的局域网 IPv4，最可能被手机/其他电脑访问的地址排在最前。"""
    route_ip = _probe_route_ip()
    found = set()
    if route_ip and _usable_ipv4(route_ip):
        found.add(route_ip)
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _usable_ipv4(ip):
                found.add(ip)
    except OSError:
        pass

    def score(ip):
        s = 0
        hard_virtual = (
            ip.startswith("100.") or
            ip.startswith("198.18.") or ip.startswith("198.19.")
        )
        if ip == route_ip and not hard_virtual:
            # 默认路由所在网卡就是当前真正联网的网卡（校园网常见 10.* / 172.16-31.*），必须置顶
            s += 50
        if ip.startswith("192.168."):
            s += 12
            if ip.startswith("192.168.137."):
                s -= 10  # Windows 移动热点网卡，仅在普通 Wi-Fi 不可用时兜底
        elif ip.startswith("10."):
            s += 10
        elif _is_private_172(ip):
            s += 8 if ip == route_ip else 5  # 合法私网；非默认路由的 172.*（如 VPN）降权
        elif ip.startswith("172.") or hard_virtual:
            s -= 30  # 公网 172.* / CGNAT / 代理虚拟网卡，避免被误当成主局域网地址
        return s

    return sorted(found, key=lambda ip: (-score(ip), ip))


def local_ip():
    ips = lan_ips()
    if ips:
        return ips[0]
    return "127.0.0.1"


def mp_config_path():
    return os.path.join(ROOT, "miniprogram", "config.js")


def _mp_candidate_urls(port, primary_ip=None):
    """给小程序准备的候选服务地址：当前默认路由地址排第一，普通局域网地址其次，Windows 移动热点兜底。
    100.* / 198.18.* 等代理虚拟网卡不作为候选；172.* 只有在它是当前主地址时才保留（如校园网 172.23.*）。"""
    ips = lan_ips()
    ordered = []
    for x in ([primary_ip] if primary_ip else []) + ips:
        if not x or not _usable_ipv4(x) or x.startswith(("100.", "198.18.", "198.19.")):
            continue
        if x.startswith("172.") and x != primary_ip:
            continue
        if x not in ordered:
            ordered.append(x)
    return ["http://%s:%d" % (x, port) for x in ordered]


def sync_miniprogram_config(ip, port=8000):
    """把小程序 config.js 的默认地址与候选地址同步成当前网络；主地址变化时更新版本号以清掉手机旧地址。"""
    path = mp_config_path()
    new_url = "http://%s:%d" % (ip or "127.0.0.1", port)
    if not ip or ip == "127.0.0.1" or not os.path.isfile(path):
        return {"updated": False, "url": new_url, "old": "", "urls": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        old_m = re.search(r'BASE_URL:\s*"([^"]*)"', text)
        old_url = old_m.group(1) if old_m else ""
        urls = _mp_candidate_urls(port, ip)
        old_urls_m = re.search(r'BASE_URLS:\s*\[([^\]]*)\]', text)
        old_urls = re.findall(r'"([^"]*)"', old_urls_m.group(1)) if old_urls_m else []
        if old_url == new_url and old_urls == urls:
            return {"updated": False, "url": new_url, "old": old_url, "urls": urls}
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        urls_js = "[" + ", ".join('"%s"' % u for u in urls) + "]"
        if old_url != new_url:
            text = re.sub(r'BASE_URL:\s*"[^"]*"', 'BASE_URL: "%s"' % new_url, text, count=1)
            text = re.sub(r'BASE_URL_REV:\s*"[^"]*"', 'BASE_URL_REV: "%s"' % stamp, text, count=1)
        if old_urls_m:
            text = re.sub(r'BASE_URLS:\s*\[[^\]]*\]', 'BASE_URLS: %s' % urls_js, text, count=1)
        else:
            text = re.sub(r'(BASE_URL:\s*"[^"]*",\s*\n)', r'\1  BASE_URLS: %s,\n' % urls_js, text, count=1)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return {"updated": True, "url": new_url, "old": old_url, "urls": urls}
    except Exception:
        return {"updated": False, "url": new_url, "old": "", "urls": []}


def watch_lan_ip(port):
    """后台监测局域网地址/候选地址变化：换 Wi-Fi / 开热点后自动同步小程序 config.js 并打印新地址。"""
    def snapshot():
        ips = lan_ips()
        return (ips[0] if ips else ""), tuple("http://%s:%d" % (x, port) for x in ips)

    last_ip, last_urls = snapshot()
    while True:
        time.sleep(8)
        try:
            ip, urls = snapshot()
            if ip and ip != "127.0.0.1" and (ip != last_ip or urls != last_urls):
                mp = sync_miniprogram_config(ip, port)
                if ip != last_ip:
                    print("  [网络变化] 局域网地址已更新：http://%s:%d （小程序配置%s）"
                          % (ip, port, "已自动同步" if mp.get("updated") else "无需改动"), flush=True)
                if urls != last_urls:
                    print("  [网络变化] 可用地址：%s" % "  ".join(urls), flush=True)
                last_ip, last_urls = ip, urls
        except Exception:
            pass


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """断连类异常不打印堆栈，其它错误照常记录。"""
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128  # 手机浏览器一次会并发拉取多个静态资源，加大监听队列避免偶尔连不上

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, EOFError)):
            return
        super().handle_error(request, client_address)


class SslThreadingHTTPServer(QuietThreadingHTTPServer):
    """HTTPS 版本：在请求线程内做 TLS 握手，避免慢客户端卡住 accept 循环。"""

    def __init__(self, server_address, RequestHandlerClass, ssl_context):
        self.ssl_context = ssl_context
        super().__init__(server_address, RequestHandlerClass)

    def get_request(self):
        sock, addr = self.socket.accept()
        try:
            sock = self.ssl_context.wrap_socket(sock, server_side=True, do_handshake_on_connect=False)
        except Exception:
            try:
                sock.close()
            except Exception:
                pass
            raise
        return sock, addr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--tcp-port", type=int, default=8848)
    parser.add_argument("--https-port", type=int, default=8443)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if not sys.stdout.isatty():
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    Handler.app = App()
    ds = Handler.app.ds
    httpd = QuietThreadingHTTPServer((args.host, args.port), Handler)
    bridge = None
    try:
        bridge = TcpBridge((args.host, args.tcp_port), args.port)
        threading.Thread(target=bridge.serve_forever, daemon=True).start()
    except OSError as e:
        print("  提示：小程序局域网直连端口 %d 未启动（%s）" % (args.tcp_port, e))

    httpsd = None
    https_port = args.https_port
    if https_port and https_port > 0:
        try:
            cert_path, key_path = ensure_cert(local_ip())
            if cert_path and key_path:
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(cert_path, key_path)
                httpsd = SslThreadingHTTPServer((args.host, https_port), Handler, ctx)
                threading.Thread(target=httpsd.serve_forever, daemon=True).start()
            else:
                print("  提示：未能生成本地 HTTPS 证书，手机网页语音可能无法使用")
        except Exception as e:
            https_port = 0
            print("  提示：HTTPS 语音端口 %d 未启动（%s）" % (args.https_port, e))

    RUNTIME_PORTS["http"] = args.port
    RUNTIME_PORTS["tcp"] = args.tcp_port
    RUNTIME_PORTS["https"] = https_port if httpsd is not None else 0
    ips = lan_ips()
    primary_ip = local_ip()
    mp_sync = sync_miniprogram_config(primary_ip, args.port)
    threading.Thread(target=watch_lan_ip, args=(args.port,), daemon=True).start()

    print("=" * 58)
    print("  诗诵小检")
    print("  本机访问：http://127.0.0.1:%d （当前电脑浏览器）" % args.port)
    print("  局域网：  http://%s:%d （手机 / 其他电脑网页；小程序直连端口 %d）"
          % (primary_ip, args.port, args.tcp_port))
    if len(ips) > 1:
        print("  其他网卡： " + "  ".join("http://%s:%d" % (ip, args.port) for ip in ips[1:]))
    print("  小程序配置：%s（%s）" % (mp_sync.get("url", ""), "已随当前网络自动更新" if mp_sync.get("updated") else "已是最新"))
    if httpsd is not None:
        print("  语音安全地址：https://%s:%d  （手机浏览器语音识别请用这个）" % (primary_ip, https_port))
    print("  数据：    %d 篇诗文 / %d 位作者 / %d 条名句 / %d 条动态"
          % (len(ds.poems), len(ds.authors), len(ds.all_quotes), len(ds.friends.get("posts", []))))
    print("  提示：    换 Wi-Fi / 热点后本窗口会自动刷新局域网地址并同步小程序配置，手机和电脑需连同一个 Wi-Fi")
    print("  停止：    Ctrl + C")
    print("=" * 58)
    if not args.no_browser:
        try:
            import webbrowser
            webbrowser.open("http://127.0.0.1:%d" % args.port)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
        if httpsd is not None:
            httpsd.shutdown()
            httpsd.server_close()
        if bridge is not None:
            bridge.server_close()


if __name__ == "__main__":
    main()