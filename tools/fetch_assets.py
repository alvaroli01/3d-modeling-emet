"""Download the free CC0 assets listed in assets.json into assets/<id>/.

Sources: Poly Haven (api.polyhaven.com) and ambientCG (ambientcg.com). Already-downloaded files are skipped.
Usage: python3 tools/fetch_assets.py
"""
import io
import json
import os
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "wep-tour"}
TEXTURE_MAPS = ("Diffuse", "nor_gl", "Rough", "AO", "Displacement")


def pick_files(files, kind, res="2k"):
    """[(url, relpath)] to download for one Poly Haven asset, from its /files response."""
    try:
        if kind == "texture":
            return [(files[m][res]["jpg"]["url"], files[m][res]["jpg"]["url"].rsplit("/", 1)[1]) for m in TEXTURE_MAPS]
        if kind == "model":
            gltf = files["gltf"][res]["gltf"]
            out = [(gltf["url"], gltf["url"].rsplit("/", 1)[1])]
            return out + [(f["url"], rel) for rel, f in gltf.get("include", {}).items()]
        if kind == "hdri":
            url = files["hdri"][res]["hdr"]["url"]
            return [(url, url.rsplit("/", 1)[1])]
    except KeyError:
        raise KeyError(f"resolution {res} not available for {kind}") from None
    raise ValueError(f"unknown kind {kind}")


def pick_acg(data, res="2K"):
    """Zip URL of the <res>-JPG download of one ambientCG asset, from its full_json response."""
    downloads = data["foundAssets"][0]["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]
    for d in downloads:
        if d["attribute"] == f"{res}-JPG":
            return d["downloadLink"]
    raise KeyError(f"resolution {res} not available")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def fetch(role, entry):
    dest = os.path.join(ROOT, "assets", entry["id"])
    if entry["source"] == "ambientcg":
        if os.path.isdir(dest) and os.listdir(dest):
            return
        data = json.loads(get(f"https://ambientcg.com/api/v2/full_json?id={entry['id']}&include=downloadData"))
        with zipfile.ZipFile(io.BytesIO(get(pick_acg(data, entry["res"])))) as z:
            for name in z.namelist():
                # zip members come from a remote server: refuse paths that escape dest
                if os.path.isabs(name) or ".." in name.split("/"):
                    raise ValueError(f"{entry['id']}: unsafe path in zip: {name}")
            z.extractall(dest)
        return
    files = json.loads(get(f"https://api.polyhaven.com/files/{entry['id']}"))
    for url, rel in pick_files(files, entry["kind"], entry["res"]):
        path = os.path.join(dest, rel)
        if os.path.exists(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(get(url))


def main():
    with open(os.path.join(ROOT, "assets.json"), encoding="utf-8") as f:
        assets = json.load(f)
    for role, entry in assets.items():
        try:
            fetch(role, entry)
            print("ok", role, entry["id"])
        except Exception as e:  # report which asset failed, then stop
            print(f"FAILED {role} ({entry['id']}): {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
