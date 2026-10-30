"""Download the BlenderKit (Blendkit) models listed in blenderkit.json into assets/bk/<role>.blend.

Runs inside Blender so it can use the add-on's saved login; the key is never printed or written anywhere.
Usage: blender -b -P tools/fetch_blenderkit.py
Also writes assets/bk/credits.json (name, author, licence per model).
"""
import json
import os
import sys
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://www.blenderkit.com/api/v1"
PREFERRED = ("resolution_2K", "blend")


def pick_bk_file(asset, preferred=PREFERRED):
    """Download URL of the best .blend variant of an asset (2K textures if offered, else the full blend)."""
    files = {f["fileType"]: f["downloadUrl"] for f in asset.get("files", [])}
    for t in preferred:
        if t in files:
            return files[t]
    raise KeyError(f"no blend file among {sorted(files)}")


def _get(url, key=None):
    headers = {"User-Agent": "wep-tour"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=300) as r:
        return r.read()


def main():
    import bpy

    key = bpy.context.preferences.addons["bl_ext.user_default.blenderkit"].preferences.api_key
    if not key:
        sys.exit("Not logged in to Blendkit: log in from the add-on first")
    with open(os.path.join(ROOT, "blenderkit.json"), encoding="utf-8") as f:
        wanted = json.load(f)
    out_dir = os.path.join(ROOT, "assets", "bk")
    os.makedirs(out_dir, exist_ok=True)
    credits, scene = {}, str(uuid.uuid4())
    for role, entry in wanted.items():
        path = os.path.join(out_dir, f"{role}.blend")
        asset = json.loads(_get(f"{API}/assets/{entry['id']}/"))
        author = asset.get("author") or {}
        credits[role] = {"name": asset["name"], "author": author.get("fullName", ""), "license": asset["license"],
                         "url": f"https://www.blendkit.com/asset-gallery-detail/{asset['assetBaseId']}/"}
        if os.path.exists(path):
            print("skip", role)
            continue
        try:
            link = json.loads(_get(pick_bk_file(asset) + f"?scene_uuid={scene}", key))["filePath"]
            data = _get(link)
        except Exception as e:  # say which model failed, keep the key out of the message
            sys.exit(f"FAILED {role} ({asset['name']}): {type(e).__name__} {getattr(e, 'code', '')}")
        with open(path, "wb") as f:
            f.write(data)
        print("ok", role, asset["name"], f"{len(data) / 1e6:.1f} MB")
    with open(os.path.join(out_dir, "credits.json"), "w", encoding="utf-8") as f:
        json.dump(credits, f, indent=1)


if __name__ == "__main__":
    main()
