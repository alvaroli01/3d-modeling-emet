"""Furniture from plan/flat.json.

Item frame: local x along size[0] (w), local y along size[1] (d), z up; at rot 0 the front faces local -y.
`proc:<kind>` pieces are built from boxes with the scene materials; `model:<role>` imports a Poly Haven glTF.
"""
import math
import os

import bmesh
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
        gap = 0.008 if f.it.get("handleless") else 0.004
        f.part((x, -d / 2 + 0.01, h / 2 + 0.01), (dw - gap, 0.02, h - 0.02), finish, 0.002)
        if f.it.get("handleless"):  # modern push-to-open: no pulls, just the shadow gaps
            continue
        side = 1 if i % 2 == 0 else -1  # pulls meet in the middle of each pair of doors
        f.part((x + side * (dw / 2 - 0.04), -d / 2 - 0.012, 1.05), (0.012, 0.02, 0.35), "brass", 0.003)
    f.part((0, 0, h + (CEILING - h) / 2), (w, d, CEILING - h), f.it.get("finish", "plaster"), 0.0)  # filler up to the ceiling


def shaker(f, x, y_front, z0, z1, width, pull="bar"):
    """Flat walnut slab door on a cabinet face at local y_front, brass pull (client reference photo)."""
    h = z1 - z0
    zc = (z0 + z1) / 2
    f.part((x, y_front - 0.009, zc), (width - 0.004, 0.018, h - 0.004), "walnut", 0.002)
    if pull == "bar":  # pull=None: plain slab
        f.part((x, y_front - 0.04, z1 - 0.07), (min(0.3, width * 0.5), 0.014, 0.012), "brass", 0.004)
    elif pull == "knob":
        f.cyl((x + width / 2 - 0.08, y_front - 0.035, z1 - 0.1), 0.014, 0.025, "brass")


def kitchen_run(f):
    """Wall run as in the client kitchen photo: walnut drawers with brass bars, calacatta top, black oven under the
    hob, walnut wall cabinets up to the ceiling (splashback tiles come from a cladding item on the wall)."""
    w, d = f.w, f.d
    f.part((0, 0.03, 0.05), (w, d - 0.08, 0.1), "black", 0.0)  # recessed plinth
    f.part((0, 0.01, 0.49), (w, d - 0.04, 0.78), "walnut", 0.002)  # carcass
    n = int(round(w / 0.6))
    uw = w / n
    for k in range(n):
        x = -w / 2 + uw * (k + 0.5)
        if k == n - 1:  # built-in oven under the hob
            f.part((x, -d / 2 + 0.005, 0.5), (uw - 0.01, 0.02, 0.58), "black_glass", 0.003)
            f.part((x, -d / 2 - 0.03, 0.74), (uw * 0.7, 0.015, 0.015), "steel", 0.004)
            shaker(f, x, -d / 2 + 0.02, 0.1, 0.2, uw, pull=None)
        else:
            shaker(f, x, -d / 2 + 0.02, 0.1, 0.48, uw)
            shaker(f, x, -d / 2 + 0.02, 0.48, 0.87, uw)
    f.part((0, -0.01, 0.89), (w + 0.01, d + 0.03, 0.04), "marble_gold", 0.004)
    f.part((w / 2 - uw / 2, -0.02, 0.912), (0.58, 0.5, 0.006), "black_glass", 0.002)  # induction hob
    z0 = 1.5  # wall cabinets
    f.part((0, d / 2 - 0.17, (z0 + CEILING) / 2), (w, 0.34, CEILING - z0), "walnut", 0.002)
    for k in range(n):
        x = -w / 2 + uw * (k + 0.5)
        f.part((x, d / 2 - 0.35, (z0 + CEILING) / 2), (uw - 0.006, 0.02, CEILING - z0 - 0.006), "walnut", 0.002)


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
    f.part((0, 0, 0.9), (w, d, 0.04), "marble_gold", 0.004)
    for x in (-w / 2 + 0.02, w / 2 - 0.02):  # marble waterfall ends
        f.part((x, 0, 0.45), (0.04, d, 0.86), "marble_gold", 0.004)
    sy = d / 2 - 0.3  # black undermount sink and brass gooseneck tap on the kitchen side, as in the photo
    f.part((0.2, sy, 0.922), (0.55, 0.4, 0.004), "black_glass", 0.002)
    f.cyl((0.2, d / 2 - 0.06, 1.08), 0.014, 0.32, "brass")
    f.part((0.2, d / 2 - 0.15, 1.235), (0.025, 0.2, 0.025), "brass", 0.008)
    f.cyl((0.2, d / 2 - 0.24, 1.17), 0.012, 0.12, "brass")


def tall_unit(f):
    """Walnut column units to the ceiling as in the client kitchen photo: a full-height door per ~0.6 m, every second
    one split like a fridge column, long vertical brass bars meeting at the middle of each pair."""
    w, d, h = f.w, f.d, f.h
    f.part((0, 0.01, CEILING / 2), (w, d - 0.02, CEILING), "walnut", 0.003)
    n = max(1, round(w / 0.6))
    uw = w / n
    for k in range(n):
        x = -w / 2 + uw * (k + 0.5)
        side = 1 if k % 2 == 0 else -1
        doors = [(0.05, CEILING - 0.02)] if k % 2 == 0 else [(0.05, 1.3), (1.3, CEILING - 0.02)]
        for z0, z1 in doors:
            shaker(f, x, -d / 2 + 0.02, z0, z1, uw, pull=None)
            bar = min(0.6, (z1 - z0) * 0.6)
            zc = 1.05 if z0 < 1 else min(z0 + 0.45, (z0 + z1) / 2)
            f.part((x + side * (uw / 2 - 0.06), -d / 2 - 0.025, zc), (0.016, 0.022, bar), "brass", 0.004)


def _disc(f, mat, lx, ly, z, r):
    """Upright disc facing the item's front (for arched mirrors)."""
    f.n += 1
    ob = cylinder(f"{f.it['id']}_{f.n}", (0, 0, 0), r, 0.01, f.M[mat], f.coll, segments=48)
    ob.rotation_euler = (math.pi / 2, 0, f.rot)
    ob.location = (*f.at(lx, ly), z)


def vanity(f):
    """Vanity as in the client photos: one two-drawer unit per basin (on black legs if "legs"), stone top,
    white rectangular vessel basins, wall spouts, black-framed mirrors (arched if "arch") with a warm LED halo."""
    w, d, it = f.w, f.d, f.it
    tap, body = it.get("tap", "brass"), it.get("finish", "oak")
    basins = 2 if w > 1.1 else 1
    bw = w / basins
    for i in range(basins):
        x = -w / 2 + bw * (i + 0.5)
        uw = bw - (0.06 if it.get("legs") else 0.01)
        f.part((x, 0.02, 0.6), (uw, d - 0.04, 0.46), body, 0.004)
        if it.get("legs"):
            for lx in (x - uw / 2 + 0.03, x + uw / 2 - 0.03):
                for ly in (-d / 2 + 0.06, d / 2 - 0.06):
                    f.part((lx, ly, 0.185), (0.015, 0.015, 0.37), "black", 0.0)
        for zc in (0.485, 0.715):  # two drawer fronts
            f.part((x, -d / 2 + 0.01, zc), (uw - 0.004, 0.02, 0.22), body, 0.003)
            hw = 0.06 if it.get("legs") else uw * 0.7
            f.part((x, -d / 2 - 0.006, zc + 0.07), (hw, 0.012, 0.012), "black" if it.get("legs") else tap, 0.003)
        bx = min(0.46, bw - 0.12)
        f.part((x, -0.03, 0.925), (bx, 0.32, 0.13), "ceramic", 0.02)
        f.part((x, d / 2 - 0.03, 1.08), (0.025, 0.18, 0.02), tap, 0.004)  # wall spout
        f.part((x + 0.08, d / 2 - 0.005, 1.08), (0.1, 0.01, 0.12), tap, 0.003)  # mixer plate
    f.part((0, 0, 0.845), (w + 0.01, d + 0.01, 0.03), it.get("top", "marble"), 0.003)
    for i in range(basins):  # mirror per basin: LED halo, black frame, glass
        x = -w / 2 + bw * (i + 0.5)
        mw = bw * 0.72 if basins == 2 else bw + 0.15
        top = 2.05
        rect_top = top - mw / 2 if it.get("arch") else top
        for mat, grow, y in (("led", 0.04, d / 2 - 0.004), ("frame", 0.016, d / 2 - 0.012), ("mirror", 0.0, d / 2 - 0.02)):
            f.part((x, y, (1.2 + rect_top) / 2), (mw + grow, 0.006, rect_top - 1.2 + grow), mat, 0.0)
            if it.get("arch"):
                _disc(f, mat, x, y, rect_top, (mw + grow) / 2)


def radiator(f):
    """Slim black column radiator (main bath photo)."""
    n = max(3, int(f.w / 0.045))
    for k in range(n):
        f.part((-f.w / 2 + f.w / n * (k + 0.5), 0, 0.15 + f.h / 2), (0.03, f.d, f.h), "black", 0.006)


def cladding(f):
    """Wall tiles over a wall face: a thin panel of item["finish"], h high, with an optional black trim on top
    and an optional warm LED strip under the ceiling (bath 2 photo)."""
    f.part((0, 0, f.h / 2), (f.w, f.d, f.h), f.it["finish"], 0.0)
    if f.it.get("trim"):
        f.part((0, 0, f.h), (f.w, f.d + 0.008, 0.012), "black", 0.0)
    if f.it.get("led"):
        f.part((0, 0, CEILING - 0.03), (f.w, f.d + 0.03, 0.012), "led", 0.0)


def shower(f):
    w, d = f.w, f.d
    f.part((0, 0, 0.02), (w, d, 0.04), "ceramic", 0.005)
    tap = f.it.get("tap", "brass")
    if f.it.get("enclosure") == "sliding":  # fully closed: fixed side panel + two sliding front panels on a top rail
        side, front = f.it.get("side", 1), f.it.get("front", 1)  # which local x / y side of the tray is open to the room
        yf, xs = front * (d / 2 - 0.01), side * (w / 2 - 0.01)
        pw = w / 2 + 0.03
        for x, dy in ((-w / 4 + 0.015, 0.0), (w / 4 - 0.015, front * 0.03)):
            f.part((x, yf + dy, 1.04), (pw, 0.01, 1.98), "glass", 0.002)
        f.part((0, yf + front * 0.015, 2.04), (w, 0.04, 0.03), "frame", 0.002)  # top rail
        f.part((0, yf + front * 0.015, 0.06), (w, 0.04, 0.02), "frame", 0.002)  # bottom guide
        f.part((0.03, yf + front * 0.05, 1.05), (0.02, 0.02, 0.45), "frame", 0.002)  # pull on the sliding panel
        f.part((xs, 0, 1.04), (0.01, d, 1.98), "glass", 0.002)
        f.part((xs, 0, 2.04), (0.03, d, 0.03), "frame", 0.002)
        f.part((xs, yf, 1.04), (0.03, 0.03, 1.98), "frame", 0.002)  # corner post
        f.part((0.2 - w / 2 + 0.1, -front * (d / 2 - 0.15), 2.15), (0.25, 0.25, 0.01), tap, 0.002)
        f.cyl((0, -front * (d / 2 - 0.03), 1.1), 0.03, 0.08, tap)
        return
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
    f.cyl((0, 0, z0 + h / 2), r, h, "frosted")  # ribbed glass cylinder
    f.cyl((0, 0, z0 + h + 0.02), r * 0.75, 0.04, "brass")
    f.cyl((0, 0, (z0 + h + CEILING) / 2), 0.004, CEILING - z0 - h, "black")
    f.cyl((0, 0, CEILING - 0.01), 0.06, 0.02, "brass")
    light = bpy.data.lights.new(f.it["id"] + "_bulb", "POINT")
    light.energy, light.color, light.shadow_soft_size = 30, (1.0, 0.72, 0.45), 0.03
    ob = bpy.data.objects.new(f.it["id"] + "_bulb", light)
    ob.location = (*f.it["pos"], z0 + h * 0.45)
    f.coll.objects.link(ob)


def pendant_globe(f):
    """White opal globe on a thin black rod with a black canopy (client kitchen lamps photo)."""
    r = f.w / 2
    z = 1.8  # globe centre, ~0.9 m above the island top
    f.n += 1
    mesh = bpy.data.meshes.new(f"{f.it['id']}_{f.n}")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=r)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(f.M["opal"])
    ob = bpy.data.objects.new(mesh.name, mesh)
    ob.location = (*f.it["pos"], z)
    f.coll.objects.link(ob)
    f.cyl((0, 0, (z + r + CEILING) / 2), 0.005, CEILING - z - r, "black")
    f.cyl((0, 0, CEILING - 0.015), 0.045, 0.03, "black")
    light = bpy.data.lights.new(f.it["id"] + "_bulb", "POINT")
    light.energy, light.color, light.shadow_soft_size = 25, (1.0, 0.85, 0.7), r * 0.6
    lo = bpy.data.objects.new(f.it["id"] + "_bulb", light)
    lo.location = (*f.it["pos"], z)
    f.coll.objects.link(lo)


def pendant_ribbon(f):
    """Sculptural LED ribbon in a figure-eight, hung level and centred on thin cables (client dining lamp photo).
    size[0] is the overall length, laid along the item's local x."""
    a, z = f.w / 2, 1.8  # ~1.05 m above the table top
    pts = []
    for k in range(120):
        t = 2 * math.pi * k / 120
        s = 1 + math.sin(t) ** 2
        pts.append((a * math.cos(t) / s, a * math.sin(t) * math.cos(t) / s * 1.6, 0.05 * math.sin(t)))
    cu = bpy.data.curves.new(f.it["id"], "CURVE")
    cu.dimensions, cu.extrude, cu.bevel_depth = "3D", 0.022, 0.004  # flat ribbon, ~4.5 cm tall
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y, zz) in zip(sp.points, pts):
        p.co = (x, y, zz, 1)
    sp.use_cyclic_u = True
    cu.materials.append(f.M["led_white"])
    ob = bpy.data.objects.new(f.it["id"], cu)
    ob.location, ob.rotation_euler = (*f.it["pos"], z), (0, 0, f.rot)
    f.coll.objects.link(ob)
    for lx in (-a * 0.7, 0.0, a * 0.7):  # three thin cables to the ceiling
        f.cyl((lx, 0, (z + CEILING) / 2), 0.0012, CEILING - z, "steel")
    f.cyl((0, 0, CEILING - 0.01), 0.06, 0.02, "steel")


def nightstand(f):
    """Bedside table with two drawers and a small lamp with a warm linen shade (agency bedroom example)."""
    w, d, h = f.w, f.d, f.h
    finish = f.it.get("finish", "oak")
    f.part((0, 0, h / 2 + 0.05), (w, d, h - 0.1), finish, 0.006)
    for zc in (h * 0.4, h * 0.75):  # drawer reveals
        f.part((0, -d / 2 - 0.001, zc), (w - 0.06, 0.004, 0.006), "black", 0.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.cyl((sx * (w / 2 - 0.04), sy * (d / 2 - 0.04), 0.025), 0.015, 0.05, finish)
    f.cyl((0, 0.03, h + 0.12), 0.06, 0.24, "ceramic", r_top=0.035)
    f.cyl((0, 0.03, h + 0.33), 0.11, 0.18, "cream", r_top=0.085)
    light = bpy.data.lights.new(f.it["id"] + "_bulb", "POINT")
    light.energy, light.color, light.shadow_soft_size = 15, (1.0, 0.75, 0.5), 0.05
    ob = bpy.data.objects.new(f.it["id"] + "_bulb", light)
    ob.location = (*f.at(0, 0.03), h + 0.33)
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
    finish = f.it.get("finish", "oak")
    f.part((0, 0, f.h / 2), (f.w, f.d, f.h), finish, 0.004)
    for i in range(int(f.w / 0.05)):
        f.part((-f.w / 2 + 0.025 + i * 0.05, -f.d / 2 - 0.006, f.h / 2), (0.03, 0.012, f.h - 0.06), finish, 0.002)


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
    finish = f.it.get("finish", "oak")
    f.part((0, 0, h - 0.02), (w, d, 0.04), finish, 0.005)
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.part((sx * (w / 2 - 0.12), sy * (d / 2 - 0.1), (h - 0.04) / 2), (0.07, 0.07, h - 0.04), finish, 0.004)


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


def recolor(objs, colours):
    """item["recolor"] = {"material name part": [r, g, b], ...}: flat base colour on a copy of each matching material
    (bump/normal maps stay), so the model matches the client's finishes without touching other items."""
    for o in objs:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            key = m and next((k for k in colours if k.lower() in m.name.lower()), None)
            if not key or not m.use_nodes:
                continue
            m = slot.material = m.copy()
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            for link in list(bsdf.inputs["Base Color"].links):
                m.node_tree.links.remove(link)
            bsdf.inputs["Base Color"].default_value = (*colours[key], 1)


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
    if item.get("recolor"):
        recolor(objs, item["recolor"])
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
            and name not in ("box", "cylinder", "import_model", "import_bk", "recolor", "shaker", "Item", "Vector", "Matrix")}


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
