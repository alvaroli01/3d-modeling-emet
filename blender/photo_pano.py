"""360 pano made of real photos: re-project AI-realistic stills (shot from known cameras) into an equirectangular view.

Per pano pixel we know the 3D point, surface normal and object it sees (override-material passes). For each still:
the point projects to a still pixel; it counts only if that camera sees the same object at the same depth (no occluder),
weighted by viewing angle (no grazing stretch), distance and closeness to the still's centre.
To stop ghosting, every object (sofa, table, chair...) is taken whole from the one still that sees it best; big surfaces
(walls, floor, ceiling) blend with feathered seams. Stills are exposure-matched to each other. Small holes are filled
smoothly; big holes fall back to the plain render pano, colour-matched.

Usage: blender -b flat.blend -P blender/photo_pano.py -- OUT.jpg --spot s_salon --fallback pano.jpg --width 4096
       --shot photo.png "ex ey ez" "tx ty tz" lens hide_near [--shot ...]
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--spot", required=True)
p.add_argument("--fallback", required=True)
p.add_argument("--width", type=int, default=4096)
p.add_argument("--shot", nargs=5, action="append", default=[], metavar=("PHOTO", "EYE", "TARGET", "LENS", "HIDE_NEAR"))
p.add_argument("--res", nargs=2, type=int, default=[1280, 720])
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.cycles.sample_clamp_direct = scene.cycles.sample_clamp_indirect = 0
scene.cycles.film_exposure = 1.0
scene.cycles.max_bounces = 0
scene.render.filter_size = 0.01
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure, scene.view_settings.gamma = 0, 1
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "32"
scene.render.use_compositing = scene.render.use_sequencer = False
SENT = 1.0e4
w = scene.world or bpy.data.worlds.new("w")
scene.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
for l in list(bg.inputs["Color"].links):
    w.node_tree.links.remove(l)
bg.inputs["Color"].default_value = (SENT, SENT, SENT, 1)
bg.inputs["Strength"].default_value = 1
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.hide_render = True
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for i, o in enumerate(meshes):
    o.pass_index = i + 1


def override(kind):
    m = bpy.data.materials.new("pp_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Strength"].default_value = 1
    if kind == "pos":
        nt.links.new(nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"], em.inputs["Color"])
    elif kind == "nrm":  # encode -1..1 as 0..1 (negative emission is clamped)
        g, vm = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value, vm.inputs[2].default_value = (0.5, 0.5, 0.5), (0.5, 0.5, 0.5)
        nt.links.new(g.outputs["Normal"], vm.inputs[0])
        nt.links.new(vm.outputs["Vector"], em.inputs["Color"])
    else:  # object index
        nt.links.new(nt.nodes.new("ShaderNodeObjectInfo").outputs["Object Index"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


OV = {k: override(k) for k in ("pos", "nrm", "id")}
TMP = os.path.join(os.path.dirname(os.path.abspath(a.out)), "_pp_tmp")
os.makedirs(TMP, exist_ok=True)


def render(cam, rx, ry, kind):
    scene.view_layers[0].material_override = OV[kind]
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = rx, ry, 100
    scene.render.filepath = os.path.join(TMP, f"{cam.name}_{kind}.exr")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(scene.render.filepath, check_existing=False)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(ry, rx, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    return arr


def load_rgb(path, rx=None, ry=None):
    img = bpy.data.images.load(os.path.abspath(path), check_existing=False)
    if rx:
        img.scale(rx, ry)
    W_, H_ = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(H_, W_, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    return arr


def box(x, r):
    """Separable box blur of radius r px; wraps horizontally (equirect)."""
    if r < 1:
        return x
    for axis in (0, 1):
        pad = [(0, 0)] * x.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(x, pad, mode="wrap" if axis == 1 else "edge"), axis=axis, dtype=np.float64)
        n = x.shape[axis]
        hi, lo = [slice(None)] * x.ndim, [slice(None)] * x.ndim
        hi[axis], lo[axis] = slice(2 * r + 1, 2 * r + 1 + n), slice(0, n)
        x = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)).astype(np.float32)
    return x


def blur(x, r):
    return box(box(box(x, r), r), r)  # ~gaussian


def push_pull_fill(img, mask):
    """Fill pixels where mask==0 smoothly from their surroundings."""
    levels, cur, m = [], img * mask[..., None], mask.astype(np.float32)
    while min(cur.shape[:2]) > 4:
        levels.append((cur, m))
        h, w_ = cur.shape[0] // 2 * 2, cur.shape[1] // 2 * 2
        c4 = cur[:h, :w_].reshape(h // 2, 2, w_ // 2, 2, 3).sum((1, 3))
        m4 = m[:h, :w_].reshape(h // 2, 2, w_ // 2, 2).sum((1, 3))
        cur = np.where(m4[..., None] > 0, c4 / np.maximum(m4, 1e-6)[..., None], 0)
        m = (m4 > 0).astype(np.float32)
    up = cur
    for lc, lm in reversed(levels):
        u = np.repeat(np.repeat(up, 2, 0), 2, 1)
        u = np.pad(u, ((0, lc.shape[0] - u.shape[0]), (0, lc.shape[1] - u.shape[1]), (0, 0)), mode="edge")
        up = np.where(lm[..., None] > 0, lc, u)
    return up


spot = bpy.data.objects["spot_" + a.spot]
W, H = a.width, a.width // 2
pc = bpy.data.objects.new("pp_pano", bpy.data.cameras.new("pp_pano"))
pc.data.type, pc.data.panorama_type, pc.data.clip_start = "PANO", "EQUIRECTANGULAR", 0.05
scene.collection.objects.link(pc)
pc.location = spot.location
pc.rotation_euler = (math.pi / 2, 0, 0)
P = render(pc, W, H, "pos")
N = render(pc, W, H, "nrm") * 2 - 1
ID = np.rint(render(pc, W, H, "id")[..., 0]).astype(np.int32)
sky = P[..., 0] > SENT * 0.5
jj, ii = np.meshgrid((np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H)
lon, lat = (jj - 0.5) * 2 * math.pi, (0.5 - ii) * math.pi
dirs = np.stack([np.sin(lon) * np.cos(lat), np.cos(lon) * np.cos(lat), np.sin(lat)], -1)
P = np.where(sky[..., None], np.array(spot.location)[None, None, :] + dirs * 500.0, P)
ID[sky] = 0
counts = np.bincount(ID.ravel(), minlength=len(meshes) + 2)
big = counts > 0.04 * ID.size  # walls / floor / ceiling: blended per pixel; everything else: one photo per object
big[0] = True

hidden_before = {o.name: o.hide_render for o in bpy.data.objects}
shots = []
for k, (photo, eye, tgt, lens, hn) in enumerate(a.shot):
    eye, tgt, lens, hn = Vector(map(float, eye.split())), Vector(map(float, tgt.split())), float(lens), float(hn)
    for o in bpy.data.objects:
        o.hide_render = hidden_before.get(o.name, o.hide_render)
        if hn and ("curtain" in o.name.lower() or o.name.split(".")[0].endswith("_leaf")):
            c = sum((o.matrix_world @ Vector(v) for v in o.bound_box), Vector()) / 8
            r = hn * (1.4 if o.name.split(".")[0].endswith("_leaf") else 1.0)
            if ((c.x - eye.x) ** 2 + (c.y - eye.y) ** 2) ** 0.5 < r:
                o.hide_render = True
    ph = load_rgb(photo)
    PH, PW = ph.shape[:2]
    rx, ry = PW, PH
    cam = bpy.data.objects.new(f"pp_cam{k}", bpy.data.cameras.new(f"pp_cam{k}"))
    cam.data.lens, cam.data.clip_start = lens, 0.05
    scene.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    CP = render(cam, rx, ry, "pos")
    CID = np.rint(render(cam, rx, ry, "id")[..., 0]).astype(np.int32)
    M = np.array(cam.matrix_world.inverted())
    X = P @ M[:3, :3].T + M[:3, 3]
    z = -X[..., 2]
    f = lens / 36.0 * rx
    with np.errstate(divide="ignore", invalid="ignore"):
        u = X[..., 0] / z * f + rx / 2
        v = ry / 2 - X[..., 1] / z * f
    ok = (z > 0.05) & (u >= 1) & (u < rx - 2) & (v >= 1) & (v < ry - 2)
    ui, vi = np.clip(np.nan_to_num(u).astype(int), 0, rx - 1), np.clip(np.nan_to_num(v).astype(int), 0, ry - 1)
    Cs, Ci = CP[vi, ui], CID[vi, ui]
    csky = Cs[..., 0] > SENT * 0.5
    dist = np.linalg.norm(Cs - P, axis=-1)
    vis = ok & np.where(sky, csky, (~csky) & (Ci == ID) & (dist < 0.025 + 0.01 * z))
    vis = blur(vis.astype(np.float32), 1) > 0.99  # keep off occlusion edges
    to_cam = np.array(eye)[None, None, :] - P
    to_cam /= np.maximum(np.linalg.norm(to_cam, axis=-1, keepdims=True), 1e-6)
    cosv = np.where(sky, 1.0, np.clip(np.abs((N * to_cam).sum(-1)), 0, 1))
    r2 = ((u - rx / 2) / (rx / 2)) ** 2 + ((v - ry / 2) / (ry / 2)) ** 2
    wgt = np.where(vis, (cosv ** 2) * np.clip(1.1 - 0.6 * r2, 0.05, 1) / np.maximum(z, 0.6), 0).astype(np.float32)
    U = np.clip(np.nan_to_num(u) / rx * PW - 0.5, 0, PW - 1.001)
    V = np.clip(np.nan_to_num(v) / ry * PH - 0.5, 0, PH - 1.001)
    u0, v0 = U.astype(int), V.astype(int)
    du, dv = (U - u0)[..., None], (V - v0)[..., None]
    col = (ph[v0, u0] * (1 - du) * (1 - dv) + ph[v0, u0 + 1] * du * (1 - dv)
           + ph[v0 + 1, u0] * (1 - du) * dv + ph[v0 + 1, u0 + 1] * du * dv)
    shots.append((wgt, col))
    print(f"SHOT {k} {os.path.basename(photo)} covers {vis.mean() * 100:.1f}%", flush=True)

K = len(shots)
Wt = np.stack([s[0] for s in shots])
Col = np.stack([s[1] for s in shots])
vis_any = Wt > 0
multi = vis_any.sum(0) >= 2
if multi.sum() > 1000:  # exposure match towards the mean of all photos where several overlap
    means = [Col[k][vis_any[k] & multi].mean(0) if (vis_any[k] & multi).sum() > 500 else None for k in range(K)]
    ref = np.mean([m for m in means if m is not None], 0)
    for k in range(K):
        if means[k] is not None:
            Col[k] *= np.clip(ref / np.maximum(means[k], 1e-4), 0.8, 1.25)
for o in np.unique(ID):  # one photo per object for furniture / decor
    if big[o]:
        continue
    m = ID == o
    score = Wt[:, m].sum(1)
    best = int(np.argmax(score))
    if score[best] <= 0:
        continue
    for k in range(K):
        if k != best:
            Wt[k][m & (Wt[best] > 0)] = 0
valid = Wt > 0
lab_score = np.stack([blur(x, 24) for x in Wt]) * valid      # smooth -> seams follow smooth curves, few switches
best = np.argmax(lab_score, 0)
cover = valid.any(0)
hard = np.stack([(best == k) & cover for k in range(K)]).astype(np.float32)
narrow = np.stack([blur(h, 3) for h in hard]) * valid + 1e-6 * valid    # detail band: short feather
wide = np.stack([blur(h, 30) for h in hard]) * valid + 1e-6 * valid     # colour band: long feather
def band_mix(Wb, imgs):
    t = Wb.sum(0)
    o = np.zeros((H, W, 3), np.float32)
    o[cover] = (imgs[:, cover] * Wb[:, cover][..., None]).sum(0) / t[cover][:, None]
    return o
LOWR = 20
low_k = np.stack([push_pull_fill(blur(Col[k] * valid[k][..., None], LOWR) / np.maximum(blur(valid[k].astype(np.float32), LOWR), 1e-3)[..., None], valid[k].astype(np.float32)) for k in range(K)])
high_k = Col - low_k
low = band_mix(wide, low_k)
high = band_mix(narrow, high_k)
fb = load_rgb(a.fallback, W, H)
low_full = push_pull_fill(low, cover.astype(np.float32))
low_full = blur(np.where(cover[..., None], low, low_full), 2) * (~cover)[..., None] + low * cover[..., None]
fb_high = fb - blur(fb, LOWR)
# uncovered: render detail on top of the photos' colour field, so no colour jump at the border
edge = blur(cover.astype(np.float32), 4)[..., None]
res = np.clip(low_full + high * edge + fb_high * (1 - edge), 0, 1)
large = blur((~cover).astype(np.float32), 12) > 0.6
print(f"COVERAGE {cover.mean() * 100:.1f}%  large-holes {large.mean() * 100:.1f}%", flush=True)
img = bpy.data.images.new("pp_out", W, H, alpha=False)
img.pixels.foreach_set(np.concatenate([res[::-1], np.ones((H, W, 1), np.float32)], -1).ravel())
img.filepath_raw = os.path.abspath(a.out)
img.file_format = "JPEG"
img.save()
print("WROTE", a.out)
