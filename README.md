# Wep 3D tours

Wep (with Emet) sells photorealistic 3D tours of properties. This repo turns a blueprint into a Matterport-style web tour (walkthrough, dollhouse, floor plan) using free tools only.

The repo is public. Client blueprints, photos, assets and renders are never committed (see `.gitignore`).

## Pipeline

1. `plan/flat.json` holds the layout, digitised from the blueprint (metres, x right, y up). Check it with `python3 -m plan.preview plan/flat.json out/plan.svg`.
2. `python3 tools/fetch_assets.py` downloads the CC0 textures, models and HDRIs from Poly Haven into `assets/`.
3. `blender -b -P blender/build_scene.py -- plan/flat.json out/flat.blend` builds the 3D scene.
4. Blender scripts render the 360° panos, the floor plan and the dollhouse GLB into `out/`. `python3 tools/make_tour.py` writes `web/data/tour.json`.
5. `bash tools/stage_web.sh` copies the media into `web/`, then deploy `web/` to Vercel.

Tests: `python3 -m unittest discover -s tests -v`

Design and plan: `docs/superpowers/`.
