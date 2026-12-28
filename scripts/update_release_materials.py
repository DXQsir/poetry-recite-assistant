import json, subprocess, urllib.request

REPO, RID = "DXQsir/poetry-recite-assistant", 499399145
out = subprocess.run([r"C:\Program Files\Git\cmd\git.exe", "credential", "fill"],
                     input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True).stdout
token = [l.split("=", 1)[1].strip() for l in out.splitlines() if l.startswith("password=")][0]
H = {"Authorization": "token " + token, "User-Agent": "doubao", "Accept": "application/vnd.github+json"}

req = urllib.request.Request("https://api.github.com/repos/%s/releases/%d" % (REPO, RID), headers=H)
rel = json.load(urllib.request.urlopen(req, timeout=40))
body = rel["body"]
assets = json.load(urllib.request.urlopen(
    urllib.request.Request("https://api.github.com/repos/%s/releases/%d/assets" % (REPO, RID), headers=H), timeout=40))
info = {a["name"]: a for a in assets}

new_head = "### 附件（两个）\n"
if "### 附件（只有一个包）" in body:
    body = body.replace("### 附件（只有一个包）\n", new_head)
mat_name = "shisong-xiaojian-materials-20261228.zip"
if "结题材料" not in body:
    block = ("\n`%s`（%.1f MB）—— **结题材料**：毕设报告（Word）、答辩 PPT（21 页）、答辩讲稿、分工贡献说明、"
             "数据集说明、测试与指标报告、部署说明、任务书对照清单、运行截图 21 张、离线模型清单，以及错误样本集与问答对话集。\n"
             % (mat_name, info[mat_name]["size"] / 1048576))
    body = body.replace("\n## 诗诵小检", block + "\n## 诗诵小检", 1) if "\n## 诗诵小检" in body else body + block

data = json.dumps({"body": body}).encode()
req2 = urllib.request.Request("https://api.github.com/repos/%s/releases/%d" % (REPO, RID), data=data, headers=H, method="PATCH")
res = json.load(urllib.request.urlopen(req2, timeout=60))
print("assets:", [(a["name"], round(a["size"] / 1048576, 1), a["state"], a.get("digest", "")[:20]) for a in assets])
print("body updated:", "结题材料" in res["body"], "| head ok:", "附件（两个）" in res["body"])
