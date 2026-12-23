# -*- coding: utf-8 -*-
"""小程序局域网 TCP 通道：绕过微信 request 域名校验。

协议：客户端每行一条 JSON，服务端每行回一条 JSON。
请求：{"id": "...", "method": "GET|POST", "path": "/api/...", "headers": {"X-Openid": "..."}, "body": {}}
响应：{"id": "...", "status": 200, "data": {...}}
服务端转发给本机 HTTP 服务（127.0.0.1:http_port），复用同一套 App 与数据。
"""
import http.client
import json
import socketserver


class _TcpHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(120)
        while True:
            try:
                line = self.rfile.readline(24 * 1024 * 1024)
            except OSError:
                break
            if not line:
                break
            req_id = ""
            try:
                req = json.loads(line.decode("utf-8"))
                req_id = str(req.get("id") or "")
                status, data = self.server.forward(req)
                resp = {"id": req_id, "status": status, "data": data}
            except Exception as e:  # noqa: BLE001 - 单条请求失败不拖垮连接
                resp = {"id": req_id, "status": 500,
                        "data": {"ok": False, "error": "局域网通道异常：" + str(e)[:80]}}
            try:
                # ensure_ascii=True：响应纯 ASCII，小程序端按字节解码不会切坏中文
                self.wfile.write((json.dumps(resp, ensure_ascii=True) + "\n").encode("ascii"))
                self.wfile.flush()
            except OSError:
                break


class TcpBridge(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, http_port, handler=_TcpHandler):
        self.http_port = int(http_port)
        super().__init__(address, handler)

    def forward(self, req):
        method = str(req.get("method") or "GET").upper()
        path = str(req.get("path") or "/api/health")
        if not path.startswith("/"):
            path = "/" + path
        headers = {"Content-Type": "application/json", "Connection": "close"}
        for k, v in (req.get("headers") or {}).items():
            headers[str(k)] = str(v)
        body = req.get("body")
        payload = None
        if method != "GET" and body is not None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        timeout = 150 if path in ("/api/ocr", "/api/transcribe") else 60
        conn = http.client.HTTPConnection("127.0.0.1", self.http_port, timeout=timeout)
        try:
            conn.request(method, path, body=payload, headers=headers)
            r = conn.getresponse()
            raw = r.read()
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception:  # noqa: BLE001
                data = {"ok": False, "error": "响应解析失败"}
            return r.status, data
        finally:
            conn.close()