"""Photoreal finishing pass on a Blender still with Gemini's image model. Geometry must not change.

Usage: python3 tools/gemini_enhance.py IN.png OUT.png [--ref PHOTO.jpg ...] [--size 4K] [--model gemini-3-pro-image]
Key: ~/.config/wep/gemini.key (never in the repo).
"""
import argparse
import base64
import json
import mimetypes
import os
import urllib.request

PROMPT = """Turn this architectural render into a real estate photograph shot on a full-frame camera, indistinguishable from a real photo.
STRICT: keep the exact same camera position, lens, framing and perspective. Keep every wall, column, door, window, piece of
furniture and object exactly where it is, with the same size, shape and count. Do not add, remove or move anything. Do not
change the layout. Walls and ceiling stay white. Keep the same materials and colours: dark walnut wood, white marble,
brass fittings, black frames, light oak laminate floor.
Only improve realism: natural soft daylight and bounce light, accurate contact shadows and ambient occlusion, realistic
material micro-detail and reflections, subtle imperfections, natural fabric folds, slight lens vignetting, true-to-life
colour like a professionally edited listing photo."""
REF_NOTE = ("The extra photos are the client's real finished rooms. Use them ONLY as a reference for how the materials should "
            "look (marble veining, walnut tone, brass and glass pendants). Do NOT copy their layout or camera.")


def part(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return {"inline_data": {"mime_type": mime, "data": base64.b64encode(f.read()).decode()}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--ref", nargs="*", default=[])
    p.add_argument("--size", default="4K")
    p.add_argument("--model", default="gemini-3-pro-image")
    p.add_argument("--extra", default="", help="extra instruction appended to the prompt")
    a = p.parse_args()

    key = open(os.path.expanduser("~/.config/wep/gemini.key")).read().strip()
    text = PROMPT + ("\n" + REF_NOTE if a.ref else "") + ("\n" + a.extra if a.extra else "")
    body = {
        "contents": [{"parts": [{"text": text}, part(a.inp)] + [part(r) for r in a.ref]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9", "imageSize": a.size}},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{a.model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Gemini error {e.code}: {e.read().decode()[:500]}")
    for cand in resp.get("candidates", []):
        for pt in cand.get("content", {}).get("parts", []):
            data = pt.get("inline_data") or pt.get("inlineData")
            if data:
                with open(a.out, "wb") as f:
                    f.write(base64.b64decode(data["data"]))
                print("saved", a.out)
                return
    raise SystemExit("no image in response: " + json.dumps(resp)[:500])


if __name__ == "__main__":
    main()
