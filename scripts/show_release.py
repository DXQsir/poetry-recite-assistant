import json, subprocess, urllib.request

REPO = "DXQsir/poetry-recite-assistant"
RID = 499399145

out = subprocess.run(
    ["C:\\Program Files\\Git\\cmd\\git.exe", "credential", "fill"],
    input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True
).stdout
token = [l.split("=", 1)[1].strip() for l in out.splitlines() if l.startswith("password=")][0]
H = {"Authorization": "token " + token, "User-Agent": "doubao", "Accept": "application/vnd.github+json"}

req = urllib.request.Request("https://api.github.com/repos/%s/releases/%d" % (REPO, RID), headers=H)
rel = json.load(urllib.request.urlopen(req, timeout=40))
print(rel["body"])
print("=" * 40)
for a in rel["assets"]:
    print(a["id"], a["name"], a["size"], a.get("state"))
