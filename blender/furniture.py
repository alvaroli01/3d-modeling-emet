"""Furniture from plan/flat.json.

Item frame: local x along size[0] (w), local y along size[1] (d), z up; at rot 0 the front faces local -y.
`proc:<kind>` pieces are built from boxes with the scene materials; `model:<role>` imports a Poly Haven glTF.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

from blender.mesh import box, cylinder

CEILING = 2.6


class Item:
    def __init__(self, item, mats, coll):
        self.it, self.M, self.coll = item, mats, coll
        self.w, self.d, self.h = item["size"]
        self.rot = math.radians(item.get("rot", 0))
        self.n = 0

    def at(self, lx, ly):
        c, s = math.cos(self.rot), math.sin(self.rot)
        x0, y0 = self.it["pos"]
        return x0 + lx * c - ly * s, y0 + lx * s + ly * c

    def part(self, lc, ls, mat, bevel=0.004):
        """Box at local centre lc [x, y, z] with size ls [x, y, z]."""
        self.n += 1
        x, y = self.at(lc[0], lc[1])
        return box(f"{self.it['id']}_{self.n}", (x, y, lc[2]), ls, self.rot, self.M[mat], self.coll, bevel)

    def cyl(self, lc, r, height, mat, r_top=None):
        self.n += 1
        x, y = self.at(lc[0], lc[1])
        return cylinder(f"{self.it['id']}_{self.n}", (x, y, lc[2]), r, height, self.M[mat], self.coll, radius_top=r_top)


def wardrobe(f):
    w, d, h = f.w, f.d, f.h
    finish = f.it.get("finish", "oak")
    f.part((0, 0.01, h / 2), (w, d - 0.02, h), finish)
    doors = max(1, round(w / 0.55))
    dw = w / doors
    for i in range(doors):
        x = -w / 2 + dw * (i + 0.5)
        f.part((x, -d / 2 + 0.01, h / 2 + 0.01), (dw - 0.004, 0.02, h - 0.02), finish, 0.002)
        side = 1 if i % 2 == 0 else -1  # pulls meet in the middle of each pair of doors
        f.part((x + side * (dw / 2 - 0.04), -d / 2 - 0.012, 1.05), (0.012, 0.02, 0.35), "brass", 0.003)
    f.part((0, 0, h + (CEILING - h) / 2), (w, d, CEILING - h), "plaster", 0.0)  # filler up to the ceiling


def shaker(f, x, y_front, z0, z1, width, pull="bar"):
    """Flat walnut slab door on a cabinet face at local y_front, brass pull (client reference photo)."""
    h = z1 - z0
    zc = (z0 + z1) / 2
    f.part((x, y_front - 0.009, zc), (width - 0.004, 0.018, h - 0.004), "walnut", 0.002)
    if pull == "bar":
        f.part((x, y_front - 0.04, z1 - 0.07), (min(0.3, width * 0.5), 0.014, 0.012), "brass", 0.004)
    elif pull == "knob":
        f.cyl((x + width / 2 - 0.08, y_front - 0.035, z1 - 0.1), 0.014, 0.025, "brass")


def kitchen_run(f):
    w, d = f.w, f.d
    f.part((0, 0.03, 0.05), (w, d - 0.08, 0.1), "black", 0.0)  # recessed plinth
    f.part((0, 0.01, 0.49), (w, d - 0.04, 0.78), "walnut", 0.002)  # carcass
    n = int(round(w / 0.6))
    for k in range(n):
        x = -w / 2 + w / n * (k + 0.5)
        if k == n - 1:  # pan drawers under the hob
            shaker(f, x, -d / 2 + 0.02, 0.1, 0.42, w / n)
            shaker(f, x, -d / 2 + 0.02, 0.42, 0.66, w / n)
            shaker(f, x, -d / 2 + 0.02, 0.66, 0.87, w / n)
        else:
            shaker(f, x, -d / 2 + 0.02, 0.1, 0.87, w / n, pull="knob")
    f.part((0, -0.01, 0.89), (w + 0.01, d + 0.03, 0.04), "marble", 0.004)
    f.part((0, d / 2 - 0.01, 1.21), (w, 0.02, 0.6), "marble", 0.0)  # splashback
    hx = w / 2 - w / n / 2
    f.part((hx, -0.02, 0.912), (0.58, 0.5, 0.006), "black_glass", 0.002)  # induction hob
    sx = -w / 2 + w / n * 1.0
    f.part((sx, -0.02, 0.905), (0.5, 0.4, 0.012), "steel", 0.002)  # undermount sink rim
    f.cyl((sx, d / 2 - 0.08, 1.06), 0.012, 0.32, "brass")
    f.part((sx, d / 2 - 0.15, 1.21), (0.02, 0.16, 0.015), "brass", 0.004)  # spout
    for z in (1.55, 1.88):  # open oak shelves like the reference image
        f.part((-w * 0.15, d / 2 - 0.13, z), (w * 0.5, 0.25, 0.035), "oak", 0.004)
    f.part((hx, d / 2 - 0.25, 1.62), (0.62, 0.48, 0.06), "black", 0.003)  # hood canopy
    f.part((hx, d / 2 - 0.15, (1.65 + CEILING) / 2), (0.3, 0.28, CEILING - 1.65), "black", 0.003)  # chimney


def island(f):
    w, d = f.w, f.d
    body = d - 0.28  # 28 cm worktop overhang on the stool side (front)
    yb = 0.14
    f.part((0, yb + 0.02, 0.05), (w - 0.12, body - 0.08, 0.1), "black", 0.0)
    f.part((0, yb, 0.49), (w - 0.08, body, 0.78), "walnut", 0.002)
    for k in range(3):  # doors on the kitchen side (back, +y)
        x = -w / 2 + 0.04 + (w - 0.08) / 3 * (k + 0.5)
        f.it_rot, f.rot = f.rot, f.rot + math.pi
        shaker(f, -x, -(yb + body / 2), 0.1, 0.87, (w - 0.08) / 3)
        f.rot = f.it_rot
    f.part((0, 0, 0.9), (w, d, 0.04), "marble", 0.004)
    for x in (-w / 2 + 0.02, w / 2 - 0.02):  # marble waterfall ends
        f.part((x, 0, 0.45), (0.04, d, 0.86), "marble", 0.004)


def tall_unit(f):
    f.part((0, 0.01, f.h / 2), (f.w, f.d - 0.02, f.h), "walnut", 0.003)
    for x in (-f.w / 4, f.w / 4):
        shaker(f, x, -f.d / 2 + 0.02, 0.05, f.h - 0.02, f.w / 2, pull="knob")
    f.part((0, 0, f.h + (CEILING - f.h) / 2), (f.w, f.d, CEILING - f.h), "plaster", 0.0)


def vanity(f):
    """Drawer unit with rectangular vessel basins and wall taps; finish/top/tap come from the client photos."""
    w, d = f.w, f.d
    tap = f.it.get("tap", "brass")
    f.part((0, 0, 0.62), (w, d, 0.42), f.it.get("finish", "oak"), 0.004)
    f.part((0, -d / 2 - 0.002, 0.62), (w - 0.02, 0.004, 0.006), "black", 0.0)  # drawer split line
    f.part((0, 0, 0.845), (w + 0.01, d + 0.01, 0.03), f.it.get("top", "marble"), 0.003)
    basins = 2 if w > 1.1 else 1
    for i in range(basins):
        x = -w / 2 + w / basins * (i + 0.5)
        f.part((x, -0.03, 0.92), (0.46, 0.32, 0.12), "ceramic", 0.02)
        f.part((x, d / 2 - 0.02, 1.08), (0.03, 0.2, 0.02), tap, 0.004)  # wall spout
    for i in range(basins):  # one black-framed mirror per basin
        x = -w / 2 + w / basins * (i + 0.5)
        mw = min(0.7, w / basins - 0.1)
        f.part((x, d / 2 + 0.008, 1.6), (mw + 0.03, 0.012, 0.93), "frame", 0.003)
        f.part((x, d / 2 + 0.001, 1.6), (mw, 0.01, 0.9), "mirror", 0.002)


def shower(f):
    w, d = f.w, f.d
    f.part((0, 0, 0.02), (w, d, 0.04), "ceramic", 0.005)
    tap = f.it.get("tap", "brass")
    gw = w - 0.25
    f.part((-0.12, -d / 2 + 0.01, 1.04), (gw, 0.01, 1.98), "glass", 0.002)
    for x in (-0.12 - gw / 2, -0.12 + gw / 2):  # thin black profiles like the client photos
        f.part((x, -d / 2 + 0.01, 1.04), (0.02, 0.025, 1.98), "frame", 0.002)
    f.part((-0.12, -d / 2 + 0.01, 2.03), (gw, 0.025, 0.02), "frame", 0.002)
    f.part((0.2 - w / 2 + 0.1, d / 2 - 0.15, 2.15), (0.25, 0.25, 0.01), tap, 0.002)
    f.cyl((0, d / 2 - 0.03, 1.1), 0.03, 0.08, tap)


def pendant_glass(f):
    """Brass and ribbed glass pendant over the island (client kitchen photo), with its own warm bulb."""
    r, h = f.w / 2, f.h
    z0 = 1.65  # bottom of the shade, ~0.75 m above the worktop
    f.cyl((0, 0, z0 + h / 2), r, h, "glass", r_top=r * 0.8)
    f.cyl((0, 0, z0 + h + 0.015), r * 0.55, 0.03, "brass")
    f.cyl((0, 0, (z0 + h + CEILING) / 2), 0.004, CEILING - z0 - h, "black")
    f.cyl((0, 0, CEILING - 0.01), 0.06, 0.02, "brass")
    light = bpy.data.lights.new(f.it["id"] + "_bulb", "POINT")
    light.energy, light.color, light.shadow_soft_size = 30, (1.0, 0.72, 0.45), 0.03
    ob = bpy.data.objects.new(f.it["id"] + "_bulb", light)
    ob.location = (*f.it["pos"], z0 + h * 0.45)
    f.coll.objects.link(ob)


def wc(f):
    f.part((0, 0.04, 0.32), (f.w, f.d - 0.06, 0.34), "ceramic", 0.09)
    f.part((0, f.d / 2 + 0.002, 1.0), (0.22, 0.004, 0.15), "brass", 0.002)


bidet = wc


def tv(f):
    f.part((0, 0, 1.25), (f.w, max(f.d, 0.04), f.h), "black_glass", 0.003)
    f.part((0, -0.15, 0.25), (f.w + 0.6, 0.4, 0.3), "oak", 0.004)  # low oak media unit


def column(f):
    f.part((0, 0, CEILING / 2), (f.w, f.d, CEILING), "plaster", 0.003)


def desk(f):
    f.part((0, 0, 0.735), (f.w, f.d, 0.03), "oak", 0.003)
    for x in (-f.w / 2 + 0.02, f.w / 2 - 0.02):
        f.part((x, 0, 0.36), (0.03, f.d - 0.04, 0.72), "oak", 0.003)
    f.cyl((f.w / 2 - 0.18, f.d / 2 - 0.15, 0.95), 0.008, 0.4, "brass")  # desk lamp stem
    f.cyl((f.w / 2 - 0.18, f.d / 2 - 0.15, 1.15), 0.09, 0.08, "brass", r_top=0.04)


def shoe_rack(f):
    f.part((0, 0, f.h / 2), (f.w, f.d, f.h), "oak", 0.004)
    for i in range(int(f.w / 0.05)):
        f.part((-f.w / 2 + 0.025 + i * 0.05, -f.d / 2 - 0.006, f.h / 2), (0.03, 0.012, f.h - 0.06), "oak", 0.002)


def sofa(f):
    w, d = f.w, f.d
    f.part((0, 0, 0.21), (w, d, 0.3), "linen", 0.03)
    seats = max(2, round((w - 0.36) / 0.8))
    sw = (w - 0.36) / seats
    for i in range(seats):
        x = -w / 2 + 0.18 + sw * (i + 0.5)
        f.part((x, -0.06, 0.43), (sw - 0.01, d - 0.3, 0.15), "linen", 0.05)
        f.part((x, d / 2 - 0.13, 0.66), (sw - 0.01, 0.22, 0.42), "linen", 0.07)
    for x in (-w / 2 + 0.09, w / 2 - 0.09):
        f.part((x, 0, 0.32), (0.18, d, 0.6), "linen", 0.04)
    f.part((-w / 2 + 0.45, d / 2 - 0.28, 0.62), (0.42, 0.14, 0.4), "linen_dark", 0.06)
    f.part((w / 2 - 0.45, d / 2 - 0.28, 0.62), (0.42, 0.14, 0.4), "leather", 0.06)
    f.part((0, 0, 0.02), (w - 0.1, d - 0.1, 0.04), "black", 0.0)  # shadow gap plinth


def coffee_table(f):
    f.part((0, 0, f.h - 0.02), (f.w, f.d, 0.04), "marble", 0.006)
    f.part((0, 0, (f.h - 0.04) / 2), (f.w - 0.3, f.d - 0.25, f.h - 0.04), "oak", 0.004)


def rug(f):
    f.part((0, 0, 0.006), (f.w, f.d, 0.012), "rug", 0.004)


def dining_table(f):
    w, d, h = f.w, f.d, f.h
    f.part((0, 0, h - 0.02), (w, d, 0.04), "oak", 0.005)
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.part((sx * (w / 2 - 0.12), sy * (d / 2 - 0.1), (h - 0.04) / 2), (0.07, 0.07, h - 0.04), "oak", 0.004)


def dining_chair(f):
    w, d = f.w, f.d
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.part((sx * (w / 2 - 0.03), sy * (d / 2 - 0.03), 0.22), (0.035, 0.035, 0.44), "oak", 0.003)
    f.part((0, 0, 0.465), (w, d, 0.05), "leather", 0.015)
    for sx in (-1, 1):
        f.part((sx * (w / 2 - 0.03), d / 2 - 0.03, 0.66), (0.035, 0.035, 0.38), "oak", 0.003)
    f.part((0, d / 2 - 0.03, 0.78), (w, 0.03, 0.14), "oak", 0.006)


def stool(f):
    f.cyl((0, 0, f.h - 0.02), 0.18, 0.04, "oak")
    for a in range(4):
        ang = a * math.pi / 2 + math.pi / 4
        f.cyl((0.13 * math.cos(ang), 0.13 * math.sin(ang), (f.h - 0.04) / 2), 0.012, f.h - 0.04, "black")
    f.part((0, 0, 0.28), (0.26, 0.26, 0.012), "black", 0.003)


def bed(f):
    w, d = f.w, f.d
    f.part((0, 0, 0.13), (w + 0.1, d + 0.05, 0.26), "oak", 0.006)
    f.part((0, -0.02, 0.37), (w, d - 0.05, 0.22), "white_linen", 0.06)
    f.part((0, -d * 0.2, 0.5), (w + 0.04, d * 0.62, 0.06), "linen", 0.03)  # duvet over the foot end
    f.part((0, d / 2 + 0.04, 0.6), (w + 0.3, 0.08, 1.2), "linen_dark", 0.02)  # upholstered headboard
    for x in (-w / 4, w / 4):
        f.part((x, d / 2 - 0.22, 0.55), (w / 2 - 0.08, 0.3, 0.14), "white_linen", 0.06)
    for x in (-(w / 2 + 0.33), w / 2 + 0.33):  # bedside tables with a brass lamp
        f.part((x, d / 2 - 0.2, 0.25), (0.45, 0.38, 0.5), "oak", 0.006)
        f.cyl((x, d / 2 - 0.2, 0.62), 0.07, 0.24, "brass", r_top=0.05)


def import_model(item, path, coll, size):
    """Import a glTF, scale it to the item's height and stand it on the floor (or hang it from the ceiling)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    scale = size[2] / max(hi.z - lo.z, 1e-6)
    roots = [o for o in new if o.parent is None]
    hang = item["asset"] == "model:pendant"
    for o in roots:
        o.scale = o.scale * scale
        o.rotation_euler.z += math.radians(item.get("rot", 0))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    dz = (CEILING - 0.9 - max(p.z for p in pts)) if hang else -min(p.z for p in pts)
    for o in roots:
        o.location += Vector((item["pos"][0] - cx, item["pos"][1] - cy, dz))
    if hang:  # cord up to the ceiling, plus a warm bulb inside the shade
        x, y = item["pos"]
        cylinder(item["id"] + "_cord", (x, y, CEILING - 0.45), 0.004, 0.9, bpy.data.materials["black"], coll)
        light = bpy.data.lights.new(item["id"] + "_bulb", "POINT")
        light.energy, light.color, light.shadow_soft_size = 30, (1.0, 0.72, 0.45), 0.04
        ob = bpy.data.objects.new(item["id"] + "_bulb", light)
        ob.location = (x, y, CEILING - 0.9 - size[2] * 0.6)
        coll.objects.link(ob)


def _bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def import_bk(item, path, coll):
    """Append a BlenderKit model at its real-world size, rotate it to the item, and set it on the floor
    (or at item["z"], for decor on a table or counter). Shrinks it only if it is >10% bigger than the slot."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None and o.type not in ("CAMERA", "LIGHT")]
    for o in objs:
        coll.objects.link(o)
    bpy.context.view_layer.update()
    lo, hi = _bounds(objs)
    w, d, h = item["size"]
    ratio = max((hi.x - lo.x) / w, (hi.y - lo.y) / d, (hi.z - lo.z) / h) if item.get("fit") else 1.0
    scale = 1 / ratio if ratio > 1.1 or item.get("fit") == "exact" else 1.0
    shape = Matrix.Identity(4)
    if item.get("fit") == "height":  # curtains: drop to the ceiling, then gather the width to the slot (drawn back)
        scale = h / (hi.z - lo.z)
        shape = Matrix.Diagonal((w / ((hi.x - lo.x) * scale), 1, 1, 1))
    flip = Matrix.Rotation(math.pi, 4, "X") if item.get("flip") else Matrix.Identity(4)
    if item.get("upright"):  # wall art modelled lying face-up: stand it so it faces the item's front (-y)
        flip = Matrix.Rotation(math.pi / 2, 4, "X")
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    centre = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if item.get("flip") else lo.z))
    rot = math.radians(item.get("rot", 0))
    for o in roots:  # scale and rotate about the model's floor centre, then move it to the item
        o.matrix_world = (Matrix.Translation(Vector((*item["pos"], item.get("z", 0.0))))
                          @ Matrix.Rotation(rot, 4, "Z") @ shape @ Matrix.Scale(scale, 4) @ flip
                          @ Matrix.Translation(-centre) @ o.matrix_world)
    if item["asset"] == "bk:pendant":
        bpy.context.view_layer.update()
        lo, hi = _bounds(objs)
        drop = CEILING - hi.z
        for o in roots:
            o.location.z += drop
        light = bpy.data.lights.new(item["id"] + "_bulb", "POINT")
        light.energy, light.color, light.shadow_soft_size = 40, (1.0, 0.72, 0.45), 0.04
        ob = bpy.data.objects.new(item["id"] + "_bulb", light)
        ob.location = (*item["pos"], lo.z + drop + 0.12)
        coll.objects.link(ob)


BUILDERS = {name: fn for name, fn in globals().items() if callable(fn) and not name.startswith("_")
            and name not in ("box", "cylinder", "import_model", "import_bk", "shaker", "Item", "Vector", "Matrix")}


def place(item, mats, coll, assets, root):
    kind, _, name = item["asset"].partition(":")
    if kind == "proc":
        if name not in BUILDERS:
            raise KeyError(f"{item['id']}: no builder for proc:{name}")
        BUILDERS[name](Item(item, mats, coll))
    elif kind == "bk":
        path = os.path.join(root, "assets", "bk", f"{name}.blend")
        if not os.path.exists(path):
            raise FileNotFoundError(f"{item['id']}: {path} missing (run blender -b -P tools/fetch_blenderkit.py)")
        import_bk(item, path, coll)
    elif kind == "model":
        entry = assets[name]
        folder = os.path.join(root, "assets", entry["id"])
        gltf = next(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".gltf"))
        import_model(item, gltf, coll, item["size"])
    else:
        raise KeyError(f"{item['id']}: unknown asset {item['asset']}")
