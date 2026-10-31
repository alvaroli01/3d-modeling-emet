#!/usr/bin/env bash
# Copy renders into web/media (git-ignored) and make the 2048 px pano copies for phones.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p web/media/panos
for f in out/panos/s*.jpg; do
  case "$f" in *_2k.jpg) continue ;; esac
  id=$(basename "$f" .jpg)
  cp "$f" "web/media/panos/$id.jpg"
  sips -Z 2048 "$f" --out "web/media/panos/${id}_2k.jpg" >/dev/null
done
cp out/floorplan.jpg out/floorplan.json web/media/
cp out/dollhouse.glb web/media/
python3 tools/make_tour.py plan/flat.json web/data/tour.json
echo "staged: $(ls web/media/panos | wc -l | tr -d ' ') pano files"
