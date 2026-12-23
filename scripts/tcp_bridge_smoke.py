# -*- coding: utf-8 -*-
"""小程序 TCP 局域网直连通道冒烟测试（不耗外部 API 额度）。
用法：先启动 app.py --no-browser --port 8125 --tcp-port 8849
      .venv\\Scripts\\python.exe scripts\\tcp_bridge_smoke.py 8125 8849
"""
import json
import socket
import sys
import time
import urllib.parse

HTTP_PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8125
TCP_PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8849


def main():
    s = socket.create_connection(("127.0.0.1", TCP_PORT), timeout=8)
    f = s.makefile("rwb")
    seq = [0]

    def call(method, path, body=None, headers=None, split=False):
        seq[0] += 1
        obj = {
            "id": "smoke%d" % seq[0],
            "method": method,
            "path": path,
            "headers": headers or {"X-Openid": "tcp_smoke"},
            "body": body,
        }
        raw = (json.dumps(obj, ensure_ascii=True) + "\n").encode("ascii")
        if split and len(raw) > 20:
            cut = len(raw) // 2
            s.sendall(raw[:cut])
            time.sleep(0.05)
            s.sendall(raw[cut:])
        else:
            s.sendall(raw)
        line = f.readline()
        assert line.endswith(b"\n"), "响应缺少换行符"
        line.decode("ascii")  # 响应必须是纯 ASCII
        resp = json.loads(line.decode("ascii"))
        assert resp.get("id") == obj["id"], "响应 id 不匹配"
        return resp

    r = call("GET", "/api/health")
    assert r["status"] == 200 and r["data"]["ok"], "health 失败"
    poems = r["data"]["stats"]["poems"]
    assert poems >= 3000, "health 诗文数不正确"
    print("  ✓ TCP health 200 / %d 篇" % poems)

    r = call("GET", "/api/lucky")
    assert r["status"] == 200 and r["data"]["ok"] and r["data"]["lucky"]["title"], "lucky 失败"
    print("  ✓ TCP lucky %s" % r["data"]["lucky"]["title"])

    r = call("GET", "/api/poems?limit=2")
    items = r["data"]["items"]
    assert r["status"] == 200 and len(items) == 2, "poems 列表失败"
    print("  ✓ TCP 列表 %d 条" % len(items))

    pid = items[0]["id"]
    r = call("GET", "/api/poem?id=%s" % pid)
    poem = r["data"]["poem"]
    text = poem.get("plain") or poem.get("text") or ""
    assert r["status"] == 200 and text, "详情失败"
    print("  ✓ TCP 详情 %s（带中文）" % poem["title"])

    author = urllib.parse.quote(poem["author"])
    r = call("GET", "/api/author?name=" + author)
    assert r["status"] == 200 and r["data"]["ok"] and r["data"]["author"]["name"], "作者接口失败"
    print("  ✓ TCP 作者 %s（URL 中文编码）" % r["data"]["author"]["name"])

    # 半包发送中文 POST，验证服务端按行缓冲、UTF-8/ASCII 转义与本地判分
    r = call("POST", "/api/check",
             {"poem_id": pid, "mode": "text", "text": text, "save": False}, split=True)
    assert r["status"] == 200 and r["data"]["ok"], "判分接口失败：%s" % r.get("data")
    score = r["data"]["result"]["score"]
    assert score >= 90, "全文判分偏低：%s" % score
    print("  ✓ TCP 中文 POST 半包请求判分 %s" % score)

    s.close()
    print("TCP bridge smoke PASS")


if __name__ == "__main__":
    main()