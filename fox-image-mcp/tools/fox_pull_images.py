#!/usr/bin/env python3
"""Pull APPROVED images from fox-image-mcp into private project files (run in the render container).

Env:
  FOX_IMAGE_URL   e.g. https://fox-image-mcp.<subdomain>.workers.dev  (host must be allowed in the cloud environment)
  FOX_EXPORT_KEY  export key; omit if the environment injects it as a Network secret (header x-export-key)
Usage: fox_pull_images.py [dest_dir]   (default /mnt/project-files/fox-media/images/inbox/)
The key is sent only in a request header, never in a URL. Existing files are never overwritten."""
import base64, json, os, sys, urllib.request as ur

BASE = os.environ["FOX_IMAGE_URL"].rstrip("/")
KEY = os.environ.get("FOX_EXPORT_KEY")
DEST = sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files/fox-media/images/inbox/"
os.makedirs(DEST, exist_ok=True)

def req(method, path):
    h = {"User-Agent": "fox-pull/1"}
    if KEY: h["x-export-key"] = KEY
    with ur.urlopen(ur.Request(BASE + path, method=method, data=b"" if method == "POST" else None, headers=h), timeout=60) as r:
        return r.read(), dict(r.headers)

items = json.loads(req("GET", "/export/list")[0])
saved = 0
for it in items:
    body, hd = req("GET", f"/export/{it['id']}")
    name = hd.get("X-Image-Name", f"{it['id']}.jpg")
    if not name.replace(".", "").replace("-", "").replace("_", "").isalnum():
        print("skip suspicious name", name); continue
    path = os.path.join(DEST, f"{it['created'][:10]}_{it['preset']}_{name}")
    if os.path.exists(path):
        print("exists, not overwritten:", path)
    else:
        with open(path, "xb") as f: f.write(base64.b64decode(body, validate=True))
        with open(path + ".json", "x") as f: json.dump(it, f, indent=1)
        saved += 1
        print("saved", path)
    req("POST", f"/export/{it['id']}/done")
print(f"{saved} new image(s) in {DEST}")
