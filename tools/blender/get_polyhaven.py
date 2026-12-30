import json, os, sys, urllib.request
ids = sys.argv[2:]; root = sys.argv[1]
UA = {"User-Agent": "dss-alleykit/0.1"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
total = 0
for i in ids:
    try:
        files = json.loads(get(f"https://api.polyhaven.com/files/{i}"))
        fbx = files.get("fbx", {}).get("1k", {}).get("fbx")
        if not fbx: print(i, "NO FBX"); continue
        d = os.path.join(root, i); os.makedirs(d, exist_ok=True)
        data = get(fbx["url"]); open(os.path.join(d, os.path.basename(fbx["url"])), "wb").write(data); n = len(data)
        for rel, inc in (fbx.get("include") or {}).items():
            p = os.path.join(d, rel.replace("/", os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True)
            b = get(inc["url"]); open(p, "wb").write(b); n += len(b)
        total += n; print(f"{i}: {n/1e6:.1f} Mo")
    except Exception as e:
        print(i, "ECHEC", e)
print(f"TOTAL {total/1e6:.1f} Mo")
