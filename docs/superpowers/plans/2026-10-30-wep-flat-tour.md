# Wep Flat Tour Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the new blueprint plus Alvaro's notes into a photoreal, Matterport-style web tour (walkthrough, dollhouse, floor plan) using only free tools.

**Architecture:** One layout file (`plan/flat.json`) is the single source of truth. Pure-Python modules validate it and turn it into geometry. Blender scripts, run headless, build the scene, render 360° panos and a top view, and export a GLB. A generator writes `web/tour.json`, and a static page shows it with Photo Sphere Viewer and three.js.

**Tech Stack:** Python 3 stdlib (`unittest`, no pip deps); Blender 4.x (Cycles, Metal) via `brew install --cask blender`; Poly Haven public API (CC0); Photo Sphere Viewer 5.11.5 with the virtual-tour and markers plugins, plus three.js 0.169.0, from jsDelivr with pinned versions; Vercel free plan.

**Spec:** `docs/superpowers/specs/2026-10-30-wep-flat-tour-design.md`

## Global Constraints

- Free only: no paid APIs, credits or plugins.
- Never commit `assets/`, `out/`, `client/`, or anything from `~/Desktop/Wep 3D Modeling/` (repo is public).
- Units: metres. Plan axes: x right, y up (top of the blueprint image = +y). Blender uses the same x/y, with z up.
- Ceiling 2.60 m, interior partitions 0.10 m, façade 0.30 m, wardrobes 0.60 m deep.
- Notes minimums: small bath width ≥ 1.20; big bath interior 1.60 (spec: "min 1.80, can be a bit narrower"); last bedroom bed 2.00 m.
- Spots at 1.60 m eye height. Pano centre faces +y, so yaw 0 = plan up.
- Textures 4K for floors, walls, wood and stone (close-up surfaces), 2K for everything else. Total `assets/` + `out/` under 20 GB (55 GB disk free).
- Python files run under both system `python3` and Blender's bundled Python. Blender scripts add the repo root to `sys.path`.

## Review Focus

- Door or window placed at the very end of a wall: wall pieces must never come out with zero or negative length (test in Task 3).
- The long slanted façade on the right of the blueprint: geometry must work for walls at any angle, not just axis-aligned ones (test in Task 3).
- Spot placed inside furniture or hugging a wall: the validator rejects spots outside their room or closer than 0.40 m to a wall (test in Task 1).
- Moving "west" or "south" between spots: link yaw must wrap into (-π, π] and point the right way (test in Task 6).
- Client opens the link on a phone: 6144-wide panos exceed many mobile GPU texture limits, so the viewer falls back to the 4096 copy (check in Task 7).

---

### Task 1: Repo scaffold and layout validator

**Files:**
- Create: `.gitignore`, `README.md`, `plan/__init__.py`, `plan/validate.py`
- Test: `tests/test_validate.py`, fixture `tests/fixtures/mini.json` (a 4×3 m room with one door, two spots)

**Interfaces:**
- Produces: `load_plan(path: str) -> dict`; `validate(plan: dict) -> list[str]` (empty = valid; each string names the offending id). Schema of `flat.json`:
  - `ceiling: float`
  - `walls[]: {id, a:[x,y], b:[x,y], thickness, kind:"exterior"|"interior"}`
  - `openings[]: {id, wall, type:"door"|"window"|"balcony_door", offset, width, sill, head}`, where `offset` is metres from `a` to the opening's start
  - `rooms[]: {id, name, polygon:[[x,y]...], floor}`
  - `furniture[]: {id, room, asset, pos:[x,y], rot, size:[w,d,h]}`, where `asset` is `"polyhaven:<id>"` or `"proc:<kind>"`
  - `spots[]: {id, room, pos:[x,y], links:[spotId]}`
  - `checks[]: {kind:"min_width"|"width"|"depth", target, value, tol}`

- [ ] **Step 1: Write failing tests** in `tests/test_validate.py`:
  - `test_mini_is_valid`: `validate(load_plan("tests/fixtures/mini.json")) == []`
  - `test_opening_longer_than_wall`: set the door `offset=3.5, width=0.8` on a 4 m wall → one error containing the door id
  - `test_unknown_wall_ref`: `opening.wall="nope"` → error containing `"nope"`
  - `test_links_must_be_symmetric`: remove `s01` from `s02.links` → error containing `"s02"`
  - `test_spot_outside_room`: spot at `[5, 1]` → error containing the spot id
  - `test_spot_too_close_to_wall`: spot at `[0.2, 1.5]` → error containing the spot id (min distance 0.40)
  - `test_min_width_check`: room 1.10 m wide with `{"kind":"min_width","target":<room>,"value":1.20}` → error; at 1.25 m → no error. Width = the shorter side of the room polygon's minimum-area bounding rectangle. For this plan, the shorter side of the axis-aligned bbox is acceptable: `shortcut: axis-aligned bbox, upgrade if a checked room is rotated`.
  - `test_depth_check_on_furniture`: `proc:wardrobe` with `size[1]=0.55` and `{"kind":"depth","target":<id>,"value":0.60,"tol":0.01}` → error
- [ ] **Step 2: Run tests and see them fail.** Run `python3 -m unittest discover -s tests -v`. Expected: ImportError on `plan.validate`.
- [ ] **Step 3: Implement `load_plan` and `validate`** in `plan/validate.py`. Use ray-casting point-in-polygon and point-to-segment distance. Stdlib only.
- [ ] **Step 4: Run tests and see them pass.** Run the same command. Expected: 8 tests OK.
- [ ] **Step 5: Write `.gitignore` and `README.md`.**
  - `.gitignore`: `assets/`, `out/`, `client/`, `.DS_Store`, `__pycache__/`, `.vercel/`
  - `README.md`: what Wep is, the pipeline in 5 lines, and the command for each stage
- [ ] **Step 6: Commit** with message `feat: layout schema and validator`.

### Task 2: Digitise the blueprint, with a layout check by Alvaro

**Files:**
- Create: `plan/flat.json`, `plan/preview.py`
- Test: `tests/test_preview.py`

**Interfaces:**
- Consumes: `load_plan`, `validate` (Task 1)
- Produces: `render_svg(plan: dict, px_per_m: int = 80) -> str`. Writes walls in black, openings as gaps with door arcs, room names, furniture rectangles in red, and spots as numbered dots. CLI: `python3 -m plan.preview plan/flat.json out/plan.svg`.

- [ ] **Step 1: Write failing tests.**
  - `test_svg_contains_every_room_name`: every `room.name` from `mini.json` appears in the output
  - `test_svg_size`: a 4×3 m plan at 80 px/m gives a `<svg width="320" height="240"` (plus a margin you document)
- [ ] **Step 2: Run tests and see them fail.** Run `python3 -m unittest tests.test_preview -v`. Expected: ImportError.
- [ ] **Step 3: Implement `render_svg`.** Flip y, because SVG y grows downward.
- [ ] **Step 4: Run tests and see them pass.** Expected: OK.
- [ ] **Step 5: Digitise `plan/flat.json` from the new blueprint.**
  - Scale: the bar runs from x≈912 to x≈1310 px for 5 m, about 79.6 px/m. Re-measure it on the image, with origin at the bottom-left outer corner.
  - Rooms: salón-comedor + terraza, cocina con isla, vestíbulo/entrada, pasillo, dormitorio 1 (bottom-left, bed 1.80×2.00), dormitorio 2 (next to SEC/LAV), baño pequeño, baño grande, dormitorio principal (top), and the wardrobes.
  - Exclude the stair and lift core: it's a common area, and only its walls are modelled.
  - Apply the notes: the entry wardrobe to the right, the 60 cm wardrobes, and the bathroom widths (small ≥1.20, big interior 1.60, 3.50 m from the big-bath partition to the first bedroom wall). Also the 2 m bed, the desk under the window, the shoe rack to the right of the bed, and the two-leaf window clearance in the last bedroom.
  - Encode every numeric note as a `checks[]` entry.
  - Place 12–15 spots: salón ×3, cocina ×2, entrada ×1, pasillo ×2, each bedroom ×1–2, each bath ×1. Link them along walkable paths.
- [ ] **Step 6: Validate the plan.** Run `python3 -c "from plan.validate import *; print(validate(load_plan('plan/flat.json')))"`. Expected: `[]`.
- [ ] **Step 7: Layout check, which gates everything after this task.**
  - Render `out/plan.svg` and show it to Alvaro next to the blueprint.
  - Ask him to confirm the layout and to settle the note "pasillo a la izquierda… el contrario de como están ahora" (mirror or not).
  - Apply his corrections, then re-run Step 6.
- [ ] **Step 8: Commit** with message `feat: digitised flat layout`.

### Task 3: Wall geometry (pure Python)

**Files:**
- Create: `plan/geometry.py`
- Test: `tests/test_geometry.py`

**Interfaces:**
- Consumes: plan dict schema (Task 1)
- Produces:
  - `wall_pieces(wall: dict, openings: list[dict], ceiling: float) -> list[dict]`. Each piece is `{"start": s, "end": e, "z0": z0, "z1": z1}`: distances along the wall from `a`, plus the height range. This gives full-height pieces between openings, a sill piece under windows (`0 → sill`), and a lintel piece over each opening (`head → ceiling`).
  - `piece_box(wall: dict, piece: dict) -> dict`: `{"center": [x, y, z], "size": [length, thickness, height], "rot_z": radians}`, ready for Blender.

- [ ] **Step 1: Write failing tests.**
  - `test_no_openings`: a 4 m wall gives one piece `0→4`, `z 0→2.6`
  - `test_door_middle`: a door at offset 1, width 0.8, head 2.1 gives pieces `0→1`, `1.8→4` full height, plus a lintel `1→1.8` at `z 2.1→2.6`
  - `test_window_has_sill`: a window with sill 0.9 and head 2.2 gives a sill piece `z 0→0.9` and a lintel `2.2→2.6`
  - `test_door_at_wall_end`: a door with offset 3.2, width 0.8 on a 4 m wall gives no piece with `end - start <= 0`
  - `test_slanted_wall_box`: wall `a=[0,0]`, `b=[3,4]`, thickness 0.3 → `piece_box` of the full piece has `size[0]≈5`, `rot_z≈atan2(4,3)`, `center≈[1.5,2,1.3]`
- [ ] **Step 2: Run tests and see them fail.** Run `python3 -m unittest tests.test_geometry -v`. Expected: ImportError.
- [ ] **Step 3: Implement both functions.** Sort the openings by offset, then walk along the wall.
- [ ] **Step 4: Run tests and see them pass.** Expected: 5 tests OK.
- [ ] **Step 5: Commit** with message `feat: wall pieces around openings`.

### Task 4: Free assets fetcher

**Files:**
- Create: `tools/fetch_assets.py`, `assets.json` (committed list of Poly Haven ids by role: floor_living, floor_bath, wall_plaster, wood_oak, cabinet_green, brass, linen, leather, hdri_golden, plus furniture models: sofa, dining table and chairs, stools, bed, pendant lamp, plants)
- Test: `tests/test_fetch_assets.py`, fixture `tests/fixtures/ph_files.json` (a trimmed real response of `https://api.polyhaven.com/files/<id>`)

**Interfaces:**
- Produces:
  - `pick_files(files: dict, kind: "texture"|"model"|"hdri", res: str = "2k") -> list[tuple[url, relpath]]`
    - textures: the jpg maps Diffuse, nor_gl, Rough, AO and Displacement
    - models: the `gltf` entry with all its `include` files
    - hdri: `hdr`, 2k
  - CLI: `python3 tools/fetch_assets.py` downloads everything in `assets.json` to `assets/<id>/`. It skips files that already exist, and on HTTP errors it exits non-zero with the asset id.

- [ ] **Step 1: Write failing tests.**
  - `test_texture_maps_2k_jpg`: from the fixture, returns exactly the 5 maps, each URL containing `/2k/` and ending in `.jpg`
  - `test_model_includes`: the gltf pick includes the `.bin` and texture includes
  - `test_missing_res_raises`: asking for `res="16k"` that isn't in the fixture → `KeyError` naming the res
- [ ] **Step 2: Run tests and see them fail.** Run `python3 -m unittest tests.test_fetch_assets -v`. Expected: ImportError.
- [ ] **Step 3: Implement it** with `urllib.request`. Send a `User-Agent: wep-tour` header, because Poly Haven asks for one.
- [ ] **Step 4: Run tests and see them pass.**
- [ ] **Step 5: Download and check size.** Run `python3 tools/fetch_assets.py && du -sh assets`. Expected: finishes, size < 12G. `assets.json` sets `res` per entry ("4k" for floor, wall, wood and stone roles, "2k" for the rest).
- [ ] **Step 6: Commit** with message `feat: free CC0 asset fetcher`.

### Task 5: Blender scene (geometry, materials, light, furniture)

**Files:**
- Create: `blender/build_scene.py`, `blender/materials.py`, `blender/furniture.py`

**Interfaces:**
- Consumes:
  - `load_plan`, `validate` (Task 1)
  - `wall_pieces`, `piece_box` (Task 3)
  - `assets/` layout (Task 4)
- Produces:
  - `out/flat.blend`. Collections are `Walls`, `Floors`, `Ceilings`, `Furniture`, `Lights`. Each spot is an empty named `spot_<id>` at z 1.60.
  - CLI: `blender -b -P blender/build_scene.py -- plan/flat.json out/flat.blend`. It refuses to run if `validate` returns errors.
  - `materials.py`: `pbr(name: str, asset_dir: str, scale_m: float) -> bpy.types.Material`. Principled BSDF with real-world UV scale, normal map, roughness, AO, and displacement as bump.
  - `furniture.py`: `place(item: dict, room_floor_z: float)`. It imports the Poly Haven glTF and scales it to `size`, or builds procedural `proc:wardrobe | proc:kitchen_run | proc:island | proc:vanity | proc:shower | proc:desk | proc:shoe_rack` from boxes with the oak, green or brass materials.

- [ ] **Step 1: Install Blender.** Run `brew install --cask blender && blender --version`. Expected: `Blender 4.`…
- [ ] **Step 2: Build the scene.**
  - Walls are boxes from `piece_box`, bevelled 5 mm. Floors and ceilings are extruded room polygons. Windows get glass panes and thin black aluminium frames.
  - Light: Nishita sky with the sun at about 8° elevation and warm (golden hour), coming through the façade windows. Indirect light is filled by the sky only, with no fake fill lights. The exposure is set so the reference image's warmth reads.
  - Render settings: Cycles, Metal GPU, OIDN denoise, Filmic/AgX "Medium High Contrast".
- [ ] **Step 3: Run the build.** Run `blender -b -P blender/build_scene.py -- plan/flat.json out/flat.blend`. Expected: exits 0, and the file exists.
- [ ] **Step 4: Quality check by eye.**
  - Do a 64-sample, 1600×900 perspective test render of the salón and the kitchen, and compare it with `Ejemplo de las texturas…png`.
  - Look for visible wood grain, stone reflection, plaster micro-texture and soft sun shadows. Iterate on materials and light until it holds up next to the reference.
  - Show Alvaro both test renders before Task 6.
- [ ] **Step 5: Commit** with message `feat: blender scene from layout`.

### Task 6: Renders and tour data

**Files:**
- Create: `blender/render_panos.py`, `blender/render_floorplan.py`, `blender/export_dollhouse.py`, `tools/make_tour.py`
- Test: `tests/test_make_tour.py`

**Interfaces:**
- Consumes:
  - `out/flat.blend`, with its `spot_<id>` empties (Task 5)
  - `plan/flat.json`
- Produces:
  - `out/panos/<id>.jpg` at 6144×3072, and `out/panos/<id>_4k.jpg` at 4096×2048, both quality 88. Equirectangular camera with yaw 0 facing +y.
  - `out/floorplan.png`: an orthographic top view with ceilings hidden, 80 px/m, plus `out/floorplan.json` `{px_per_m, origin_px}`.
  - `out/dollhouse.glb`: ceilings removed, textures at 1K, under 40 MB.
  - `tools/make_tour.py` writes `web/data/tour.json`. It also exposes `link_yaw(a: [x,y], b: [x,y]) -> float` (radians, in (-π, π], 0 = +y, positive = clockwise toward +x) and `build_tour(plan: dict) -> dict` (`{"nodes":[{id, name, panorama, panorama_4k, links:[{nodeId, position:{yaw, pitch:-0.25}}], plan_xy}], "start":<first salón spot>}`).

- [ ] **Step 1: Write failing tests.**
  - `test_yaw_north`: `link_yaw([0,0],[0,1]) == 0`
  - `test_yaw_east`: `link_yaw([0,0],[1,0]) ≈ π/2`
  - `test_yaw_west_wraps`: `link_yaw([0,0],[-1,0]) ≈ -π/2`
  - `test_yaw_south`: `link_yaw([0,0],[0,-1]) ≈ π`
  - `test_build_tour_links`: on `mini.json`, node `s01` links to `s02` with the yaw from `link_yaw`, and `start` is set
- [ ] **Step 2: Run tests and see them fail.** Run `python3 -m unittest tests.test_make_tour -v`. Expected: ImportError.
- [ ] **Step 3: Implement `link_yaw` and `build_tour`.**
- [ ] **Step 4: Run tests and see them pass.**
- [ ] **Step 5: Write the three Blender scripts, then do a fast pass.**
  - Each takes `-- out/flat.blend <outdir>` and `--samples N`.
  - Fast pass: run `render_panos.py` with `--samples 32` on all spots. Open 2 of them in a pano viewer and check that the horizon is level, yaw 0 faces +y, and nothing clips through walls.
- [ ] **Step 6: Final render.** Run with `--samples 512` in the background, then run `du -sh out`. Expected: all panos present, `out` < 2G.
- [ ] **Step 7: Commit** the scripts and `web/data/tour.json`, then commit with message `feat: renders and tour data`. `out/` stays ignored.

### Task 7: Tour web page and deploy

**Files:**
- Create: `web/index.html`, `web/tour.js`, `web/style.css`, `tools/stage_web.sh` (copies `out/panos`, `out/floorplan.*`, `out/dollhouse.glb` into `web/media/`, which is git-ignored)

**Interfaces:**
- Consumes: `web/data/tour.json`, `out/*` (Task 6)
- Produces: a static site in `web/`. The bottom-left toolbar mirrors Matterport: Dollhouse, Floor plan, Walk.
  - **Walk:** Photo Sphere Viewer 5.11.5 with `VirtualTourPlugin` (`positionMode: "manual"`, `renderMode: "3d"`) and floor-arrow links.
  - **Dollhouse:** three.js 0.169.0 `GLTFLoader`, `OrbitControls` and RGBE HDRI. Double-clicking near a spot jumps to Walk at that node.
  - **Floor plan:** `floorplan.png` with clickable spot dots positioned from `floorplan.json` and `plan_xy`. Room labels come from the plan.
  - Pano choice: if `gl.getParameter(gl.MAX_TEXTURE_SIZE) < 8192`, use `panorama_4k`.
  - Header: "Wep" wordmark and the property name. No client address.

- [ ] **Step 1: Build the page and run it locally.** Run `bash tools/stage_web.sh && python3 -m http.server -d web 8080`, then open `http://localhost:8080` in Chrome.
- [ ] **Step 2: Browser check.** Check each of these, and take a screenshot of each mode:
  - all 3 modes load
  - every link arrow moves to the right room
  - the floor plan dots open the right pano
  - the console has no errors
- [ ] **Step 3: Mobile check.** Resize Chrome to 390×844 and check that touch drag works, the 4K panos load and the toolbar fits.
- [ ] **Step 4: Deploy.** Run `cd web && npx vercel deploy --prod` (Emet's Vercel account, new project `wep-tour`). Expected: a URL. Open it and repeat the Step 2 check.
- [ ] **Step 5: Commit** with message `feat: tour viewer and deploy`. Don't push until Alvaro says to.
