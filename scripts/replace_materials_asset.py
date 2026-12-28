import hashlib, json, os, re, subprocess, urllib.request, time

REPO = "DXQsir/poetry-recite-assistant"
RID = 499399145
NAME = "shisong-xiaojian-materials-20261228.zip"
FILE = r"D:\毕设-背诵助手\release\诗诵小检-结题材料-20261228.zip"

out = subprocess.run(
    ["C:\\Program Files\\Git\\cmd\\git.exe", "credential", "fill"],
    input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True
).stdout
token = [l.split("=", 1)[1].strip() for l in out.splitlines() if l.startswith("password=")][0]
H = {"Authorization": "token " + token, "User-Agent": "doubao", "Accept": "application/vnd.github+json"}

raw = open(FILE, "rb").read()
sha = hashlib.sha256(raw).hexdigest()
print("sha:", sha, "size:", len(raw))

# 1) 删掉同名旧附件
rel = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://api.github.com/repos/%s/releases/%d" % (REPO, RID), headers=H), timeout=40))
for a in rel["assets"]:
    if a["name"] == NAME:
        req = urllib.request.Request(
            "https://api.github.com/repos/%s/releases/assets/%d" % (REPO, a["id"]), headers=H, method="DELETE")
        try:
            print("delete", a["id"], urllib.request.urlopen(req, timeout=40).status)
        except Exception as e:
            print("delete err", e)

# 2) 上传
url = "https://uploads.github.com/repos/%s/releases/%d/assets?name=%s" % (REPO, RID, NAME)
ok = False
for i in range(1, 9):
    r = subprocess.run([
        "curl.exe", "-sS", "--ssl-no-revoke", "-X", "POST",
        "-H", "Authorization: token " + token,
        "-H", "Content-Type: application/zip",
        "-H", "User-Agent: doubao",
        "--data-binary", "@" + FILE,
        "--max-time", "900", url], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
    except Exception:
        j = {}
    if j.get("id") and j.get("state") in ("uploaded", "starter"):
        print("uploaded", j["id"], j["size"])
        ok = True
        break
    print("try %d:" % i, r.stderr.strip()[:120], r.stdout[:120])
    time.sleep(6)
if not ok:
    raise SystemExit("upload failed")

# 3) 正文：同步材料 SHA 与描述
old = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://api.github.com/repos/%s/releases/%d" % (REPO, RID), headers=H), timeout=40))["body"]
new = re.sub(r"(材料 SHA256：`)[0-9a-f]{64}(`)", r"\g<1>%s\g<2>" % sha, old)
desc = ("`shisong-xiaojian-materials-20261228.zip`（%.1f MB）—— **结题材料**（按学院《毕业综合实训文档模板》排版）："
        "封面 / 任务书 / 工作记录表 / 正文（题目四号加粗、正文小四宋体 1.5 倍行距、页脚「共 X 页 第 Y 页」）/ 自我总结与教师评语；"
        "另含答辩 PPT 21 页、答辩讲稿、分工贡献说明、数据集说明、测试与指标报告、部署说明、任务书对照清单、运行截图 21 张与离线模型清单。"
        % (len(raw) / 1048576))
new = re.sub(r"`shisong-xiaojian-materials-20261228\.zip`（[^）]*）—— \*\*结题材料\*\*：[^\n]*\n", desc + "\n", new)
data = json.dumps({"body": new}).encode("utf-8")
res = json.load(urllib.request.urlopen(urllib.request.Request(
    "https://api.github.com/repos/%s/releases/%d" % (REPO, RID), data=data, headers=H, method="PATCH"), timeout=60))
print("patched:", res["body"] != old, "assets:", [(a["name"], a["size"]) for a in res["assets"]])
print("sha_in_body:", sha in res["body"])
