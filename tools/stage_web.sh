#!/usr/bin/env bash
# Copy renders into web/media (git-ignored) and make the 2048 px pano copies for phones.
# Usage: [PANOS=out/panos_v2] bash tools/stage_web.sh [s01 s02 ...]   (spot ids = keep only those spots)
set -euo pipefail
cd "$(dirname "$0")/.."
PANOS=${PANOS:-out/panos}
rm -rf web/media/panos && mkdir -p web/media/panos
for f in "$PANOS"/*.jpg; do
  case "$f" in *_2k.jpg) continue ;; esac
  id=$(basename "$f" .jpg)
  if [ $# -gt 0 ] && [[ ! " $* " == *" $id "* ]]; then continue; fi
  cp "$f" "web/media/panos/$id.jpg"
  sips -Z 2048 -s formatOptions 80 "$f" --out "web/media/panos/${id}_2k.jpg" >/dev/null
done
cp out/floorplan.jpg out/floorplan.json web/media/
cp out/dollhouse.glb web/media/
python3 tools/make_tour.py plan/flat.json web/data/tour.json "$@"
# poster for the website: what the tour shows first, so the page never waits on a grey box
read -r start yaw < <(python3 -c "import json,math;t=json.load(open('web/data/tour.json'));n=next(n for n in t['nodes'] if n['id']==t['start']);print(t['start'],math.degrees(n['yaw']))")
python3 tools/pano_view.py "web/media/panos/$start.jpg" web/media/poster.jpg --yaw "$yaw" --fov 90 --size 1600 900
# version every media URL by its content, so browsers never show a stale room after a re-render
python3 - <<'PY'
import hashlib, json, pathlib
web = pathlib.Path("web"); t = json.loads((web / "data/tour.json").read_text())
h = lambda rel: hashlib.md5((web / rel).read_bytes()).hexdigest()[:8]
for n in t["nodes"]:
    for k in ("panorama", "panorama_small"):
        n[k] = n[k].split("?")[0] + "?v=" + h(n[k].split("?")[0])
t["media_v"] = {f: h(f"media/{f}") for f in ("floorplan.jpg", "dollhouse.glb", "poster.jpg") if (web / "media" / f).exists()}
(web / "data/tour.json").write_text(json.dumps(t, ensure_ascii=False, indent=1))
PY
echo "staged: $(ls web/media/panos | wc -l | tr -d ' ') pano files"
