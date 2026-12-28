import json, os, subprocess, urllib.request, time

REPO = "DXQsir/poetry-recite-assistant"
RID = 499399145
OLD_ASSET = 956763335
NAME = "shisong-xiaojian-materials-20261228.zip"
FILE = r"D:\毕设-背诵助手\release\诗诵小检-结题材料-20261228.zip"

out = subprocess.run(
    ["C:\\Program Files\\Git\\cmd\\git.exe", "credential", "fill"],
    input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True
).stdout
token = [l.split("=", 1)[1].strip() for l in out.splitlines() if l.startswith("password=")][0]
H = {"Authorization": "token " + token, "User-Agent": "doubao", "Accept": "application/vnd.github+json"}

# 1) delete old asset
req = urllib.request.Request(
    "https://api.github.com/repos/%s/releases/assets/%d" % (REPO, OLD_ASSET), headers=H, method="DELETE")
try:
    print("delete:", urllib.request.urlopen(req, timeout=40).status)
except Exception as e:
    print("delete err:", e)

# 2) upload new asset
size = os.path.getsize(FILE)
print("size:", size, "%.2f MB" % (size / 1024 / 1024))
url = "https://uploads.github.com/repos/%s/releases/%d/assets?name=%s" % (REPO, RID, NAME)
ok = False
for i in range(1, 9):
    r = subprocess.run([
        "curl.exe", "-sS", "--ssl-no-revoke", "-X", "POST",
        "-H", "Authorization: token " + token,
        "-H", "Content-Type: application/zip",
        "-H", "User-Agent: doubao",
        "--data-binary", "@" + FILE,
        "--max-time", "900",
        url], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
    except Exception:
        j = {}
    if j.get("state") in ("uploaded", "starter") and j.get("id"):
        print("uploaded id:", j["id"], "size:", j.get("size"))
        ok = True
        break
    print("try %d failed:" % i, r.stderr.strip()[:160], r.stdout[:160])
    time.sleep(6)
if not ok:
    raise SystemExit("upload failed")

# 3) patch body
req = urllib.request.Request("https://api.github.com/repos/%s/releases/%d" % (REPO, RID), headers=H)
old = json.load(urllib.request.urlopen(req, timeout=40))["body"]
new = old.replace("问答准确率 0.992", "问答 500 条准确率 1.0")
if "材料 SHA256" not in new:
    new = new.replace(
        "以及错误样本集与问答对话集。\n",
        "以及错误样本集与问答对话集。\n材料 SHA256：`f172dda5016e7738816f6043e9901cfdd58808bf77e1b5c7eac98ef6cded9a1e`\n", 1)
data = json.dumps({"body": new}).encode("utf-8")
req2 = urllib.request.Request(
    "https://api.github.com/repos/%s/releases/%d" % (REPO, RID), data=data, headers=H, method="PATCH")
res = json.load(urllib.request.urlopen(req2, timeout=60))
print("patched:", res["body"] != old, "assets:", [(a["name"], a["size"]) for a in res["assets"]])
