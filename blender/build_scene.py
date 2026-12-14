"""Build the 3D flat from plan/flat.json.

Usage: blender -b -P blender/build_scene.py -- plan/flat.json out/flat.blend
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh
import bpy  # noqa: E402
import numpy as np  # noqa: E402  (bundled with Blender)
from mathutils import Vector  # noqa: E402

from blender import furniture, materials as mt  # noqa: E402
from blender.mesh import box, cylinder, prism  # noqa: E402
from plan.geometry import joint_ext, offset_polygon, piece_box, wall_pieces  # noqa: E402
from plan.validate import load_plan, point_in_polygon, validate  # noqa: E402

SUN_FROM = Vector((-0.55, -0.8, 0)).normalized()  # golden-hour sun from the south-west, through the façade windows
WARM = (1.0, 0.82, 0.64)  # about 3000 K


def collections(*names):
    scene = bpy.context.scene
    out = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        out[n] = c
    return out


def make_materials(assets):
    a = lambda role: os.path.join(ROOT, "assets", assets[role]["id"])  # noqa: E731
    s = lambda role: assets[role]["scale_m"]  # noqa: E731
    return {
        "stone": mt.pbr("stone", a("floor_stone"), s("floor_stone"), rough_mul=0.6),
        "wood_floor": mt.pbr("wood_floor", a("floor_wood"), s("floor_wood")),
        "plaster": mt.pbr("plaster", a("wall_plaster"), s("wall_plaster"), tint=(0.99, 0.98, 0.96), normal_strength=0.6, desaturate=True),
        "ceiling": mt.pbr("ceiling", a("wall_plaster"), s("wall_plaster"), tint=(0.98, 0.96, 0.92), normal_strength=0.3, desaturate=True),
        "travertine": mt.pbr("travertine", a("bath_wall"), s("bath_wall"), rough_mul=0.8),
        "marble": mt.pbr("marble", a("counter"), s("counter"), tint=(1.0, 0.98, 0.95), rough_mul=0.35, desaturate=True),
        "marble_gold": mt.pbr("marble_gold", a("counter_gold"), s("counter_gold"), tint=(1.08, 1.05, 1.0), rough_mul=0.3),  # client kitchen: warm white, gold veins
        "oak": mt.pbr("oak", a("wood_oak"), s("wood_oak"), rough_mul=0.9),
        "white_oak": mt.pbr("white_oak", a("wood_oak"), s("wood_oak"), tint=(1.6, 1.55, 1.45), rough_mul=0.9, desaturate=True, wash=0.6),  # client: white wood closets
        "linen": mt.pbr("linen", a("linen"), s("linen"), tint=(0.82, 0.76, 0.66), desaturate=True),
        "linen_dark": mt.pbr("linen_dark", a("linen"), s("linen"), tint=(0.38, 0.4, 0.33), desaturate=True),
        "white_linen": mt.pbr("white_linen", a("linen"), s("linen"), tint=(1.0, 0.98, 0.94), desaturate=True),
        "rug": mt.pbr("rug", a("linen"), 0.25, tint=(0.55, 0.45, 0.32), normal_strength=2.0, desaturate=True),  # jute, like the client photos
        "leather": mt.pbr("leather", a("leather"), s("leather")),
        # finishes matched to the client's reference photos (kitchen, main bath, bath 2)
        "stone_dark": mt.pbr("stone_dark", a("stone_dark"), s("stone_dark"), tint=(0.5, 0.5, 0.5), rough_mul=0.8, desaturate=True),
        "stone_beige": mt.pbr("stone_beige", a("stone_beige"), s("stone_beige"), rough_mul=0.7),
        "stone_light": mt.pbr("stone_light", a("stone_light"), s("stone_light"), tint=(0.85, 0.85, 0.84), rough_mul=0.7, desaturate=True),
        "zellige": mt.pbr("zellige", a("zellige"), s("zellige"), tint=(0.2, 0.19, 0.17), rough_mul=0.15, normal_strength=1.5,
                          rotate_uv=math.pi / 2, desaturate=True),
        "black_stone": mt.paint("black_stone", (0.02, 0.02, 0.022), rough=0.2, coat=0.6),
        "charcoal": mt.paint("charcoal", (0.07, 0.07, 0.075), rough=0.5),
        "cream": mt.paint("cream", (0.8, 0.77, 0.72), rough=0.45),
        "walnut": mt.pbr("walnut", a("walnut"), s("walnut"), tint=(0.19, 0.12, 0.085), rough_mul=0.7),
        "frosted": mt.glass("frosted", rough=0.35),
        "led": mt.emission("led", (1.0, 0.78, 0.5), 6.0),
        "led_white": mt.emission("led_white", (1.0, 0.95, 0.88), 8.0),  # client dining ribbon lamp
        "opal": mt.emission("opal", (1.0, 0.94, 0.86), 2.5),  # client kitchen globe lamps
        "black": mt.paint("black", (0.015, 0.015, 0.015), rough=0.5),
        "black_glass": mt.paint("black_glass", (0.01, 0.01, 0.012), rough=0.05, coat=1.0),
        "ceramic": mt.paint("ceramic", (0.92, 0.92, 0.9), rough=0.08, coat=1.0),
        "brass": mt.metal("brass", (0.78, 0.56, 0.3), rough=0.3),
        "steel": mt.metal("steel", (0.75, 0.75, 0.74), rough=0.25),
        "mirror": mt.metal("mirror", (0.95, 0.95, 0.95), rough=0.02),
        "frame": mt.metal("frame", (0.03, 0.03, 0.03), rough=0.4),
        "glass": mt.glass("glass"),
        "door": mt.paint("door", (0.85, 0.85, 0.83), rough=0.35),  # client: white lacquered interior doors
        # Client 2 show-flat finishes: polished cream marble floor, light oak joinery, beige granite, gold, navy rug
        "floor_cream": mt.pbr("floor_cream", a("stone_beige"), 1.6, tint=(1.12, 1.08, 1.02), rough_mul=0.18),
        "bath_beige": mt.pbr("bath_beige", a("stone_beige"), 1.2, tint=(1.05, 1.0, 0.92), rough_mul=1.0),  # matte: 0.3 and 0.7 still mirrored the vanity and backlit mirror
        "oak_light": mt.pbr("oak_light", a("wood_oak"), s("wood_oak"), tint=(1.2, 1.08, 0.92), rough_mul=0.8),
        "granite_beige": mt.pbr("granite_beige", a("stone_beige"), 0.8, tint=(0.8, 0.74, 0.64), rough_mul=0.35),
        "black_wood": mt.paint("black_wood", (0.025, 0.025, 0.027), rough=0.35),
        "gold": mt.metal("gold", (0.85, 0.66, 0.36), rough=0.25),
        "rug_navy": mt.pbr("rug_navy", a("linen"), 0.25, tint=(0.07, 0.1, 0.24), normal_strength=2.0, desaturate=True),
    }


def outline(plan):
    """The flat's outer loop, chaining exterior wall centrelines end to end."""
    same = lambda p, q: math.dist(p, q) < 1e-3  # noqa: E731
    left = [w for w in plan["walls"] if w["kind"] == "exterior"]
    first = left.pop(0)
    pts, end = [list(first["a"])], first["b"]
    while left:
        nxt = next((w for w in left if same(w["a"], end) or same(w["b"], end)), None)
        if nxt is None:
            raise ValueError(f"exterior walls do not form a loop at {end}")
        left.remove(nxt)
        pts.append(list(end))
        end = nxt["b"] if same(nxt["a"], end) else nxt["a"]
    return pts


def build_shell(plan, M, C):
    ceiling = plan["ceiling"]
    loop = outline(plan)
    prism("floor_slab", loop, -0.2, 0.0, M["plaster"], C["Floors"])  # cut edges at stairwells read as plaster, not red slab
    cslab = prism("ceiling_slab", loop, ceiling, ceiling + 0.2, M["ceiling"], C["Ceilings"])
    shaft = plan.get("shaft")  # open stairwell: no ceiling over the flights, its walls rise to a roof slab with the storeys' flights stacked inside
    if shaft:
        cut = prism("shaft_cut", shaft["open"], ceiling - 1.0, ceiling + 1.0, M["stone"], C["Ceilings"])
        mod = cslab.modifiers.new("shaft", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", cut
        bpy.context.view_layer.objects.active = cslab
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cut)
        rect, top = shaft["walls"], shaft["top"]
        for i, ((ax, ay), (bx, by)) in enumerate(zip(rect, rect[1:] + rect[:1])):  # walls just outside the rectangle
            ln, ang = math.hypot(bx - ax, by - ay), math.atan2(by - ay, bx - ax)
            cx, cy = (ax + bx) / 2 + 0.1 * math.sin(ang), (ay + by) / 2 - 0.1 * math.cos(ang)
            box(f"shaft_wall_{i}", (cx, cy, (ceiling + top) / 2), (ln + 0.4, 0.2, top - ceiling), ang, M["plaster"], C["Walls"])
        roof = prism("shaft_roof", rect, top, top + 0.2, M["ceiling"], C["Ceilings"])
        if shaft.get("skylight"):  # daylight falling down the stairwell from the roof
            cut = prism("sky_cut", shaft["skylight"], top - 1.0, top + 1.0, M["stone"], C["Ceilings"])
            mod = roof.modifiers.new("sky", "BOOLEAN")
            mod.operation, mod.object = "DIFFERENCE", cut
            bpy.context.view_layer.objects.active = roof
            bpy.ops.object.modifier_apply(modifier=mod.name)
            bpy.data.objects.remove(cut)
            prism("skylight_glass", shaft["skylight"], top + 0.17, top + 0.18, M["glass"], C["Openings"])
    floor_mat = {"wood": M["wood_floor"]}
    for r in plan["rooms"]:  # stone is the slab itself; other rooms get an overlay that runs under the walls
        mat = M[r["floor_finish"]] if "floor_finish" in r else floor_mat.get(r["floor"])
        if mat:
            prism(f"floor_{r['id']}", offset_polygon(r["polygon"], 0.04), 0.0, 0.004, mat, C["Floors"])
    for i, poly in enumerate(plan.get("voids", [])):  # stairwell openings: the flight from the floor below shows through
        cut = prism(f"void_{i}", poly, -1.0, 1.0, M["stone"], C["Floors"])
        for ob in [o for o in C["Floors"].objects if o.name.startswith("floor_")]:
            mod = ob.modifiers.new(f"void_{i}", "BOOLEAN")
            mod.operation, mod.object = "DIFFERENCE", cut
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cut)
    if plan.get("voids"):  # the storey below, seen through the opening: plaster walls round the footprint and a floor
        for i, ((ax, ay), (bx, by)) in enumerate(zip(loop, loop[1:] + loop[:1])):
            box(f"below_wall_{i}", ((ax + bx) / 2, (ay + by) / 2, -1.7), (math.hypot(bx - ax, by - ay) + 0.2, 0.2, 3.0),
                math.atan2(by - ay, bx - ax), M["plaster"], C["Walls"])
        prism("below_floor", loop, -3.2, -3.0, M["floor_cream"], C["Floors"])

    bath_mats, baths = [], []  # (polygon, material slot) for each bathroom's wall finish
    for r in plan["rooms"]:
        if r["floor"] == "tile":
            m = M[r.get("wall", "travertine")]
            if m not in bath_mats:
                bath_mats.append(m)
            baths.append((r["polygon"], 1 + bath_mats.index(m)))
    for w in plan["walls"]:
        for i, piece in enumerate(wall_pieces(w, plan["openings"], ceiling, joint_ext(w, plan["walls"]))):
            b = piece_box(w, piece)
            ob = box(f"wall_{w['id']}_{i}", b["center"], b["size"], b["rot_z"], M["plaster"], C["Walls"], bevel=0.003)
            for m in bath_mats:
                ob.data.materials.append(m)
            if baths:  # a wall shared by a bathroom and another room: split it where the bathroom ends, so tile stays inside
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                d = (math.cos(b["rot_z"]), math.sin(b["rot_z"]), 0)
                for bp, _ in baths:
                    for x, y in bp:
                        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, y, 0), plane_no=d)
                bm.to_mesh(ob.data)
                bm.free()
            for poly in ob.data.polygons:  # faces looking into a bathroom take that bathroom's wall finish
                probe = poly.center + poly.normal * 0.08
                slot = next((i for bp, i in baths if point_in_polygon((probe.x, probe.y), bp)), None)
                if abs(poly.normal.z) < 0.5 and slot:
                    poly.material_index = slot
            if piece["z0"] == 0:  # black skirting on every room face but the tiled bathrooms (client kitchen photo)
                nx, ny = -math.sin(b["rot_z"]), math.cos(b["rot_z"])
                for side in (1, -1):
                    off = side * (w["thickness"] / 2 + 0.006)
                    probe = (b["center"][0] + nx * side * (w["thickness"] / 2 + 0.1), b["center"][1] + ny * side * (w["thickness"] / 2 + 0.1))
                    rooms = [r for r in plan["rooms"] if point_in_polygon(probe, r["polygon"])]
                    if rooms and rooms[0]["floor"] != "tile":
                        box(f"skirt_{w['id']}_{i}_{side}", (b["center"][0] + nx * off, b["center"][1] + ny * off, 0.04),
                            (b["size"][0], 0.012, 0.08), b["rot_z"], M["black"], C["Walls"], 0.002)


def build_openings(plan, M, C):
    walls = {w["id"]: w for w in plan["walls"]}
    door_mat = M[plan.get("door_finish", "door")]  # client 2: oak doors
    for o in plan["openings"]:
        w = walls[o["wall"]]
        length = math.dist(w["a"], w["b"])
        ux, uy = (w["b"][0] - w["a"][0]) / length, (w["b"][1] - w["a"][1]) / length
        rot = math.atan2(uy, ux)
        mid = o["offset"] + o["width"] / 2
        cx, cy = w["a"][0] + ux * mid, w["a"][1] + uy * mid
        z0, z1 = o["sill"], o["head"]
        if o["type"] in ("window", "balcony_door"):
            fw, fd = 0.05, 0.07
            fm = M[o.get("frame", "frame")]  # black by default; "door" = white (client: vestidor window)
            for name, (dx, dz, sx, sz) in {
                "l": (-o["width"] / 2 + fw / 2, (z0 + z1) / 2, fw, z1 - z0),
                "r": (o["width"] / 2 - fw / 2, (z0 + z1) / 2, fw, z1 - z0),
                "b": (0, z0 + fw / 2, o["width"], fw),
                "t": (0, z1 - fw / 2, o["width"], fw),
            }.items():
                box(f"{o['id']}_frame_{name}", (cx + ux * dx, cy + uy * dx, dz), (sx, fd, sz), rot, fm, C["Openings"], 0.002)
            if o["width"] > 1.0:
                box(f"{o['id']}_mullion", (cx, cy, (z0 + z1) / 2), (0.04, fd, z1 - z0), rot, fm, C["Openings"], 0.002)
            box(f"{o['id']}_glass", (cx, cy, (z0 + z1) / 2), (o["width"] - 0.02, 0.012, z1 - z0 - 0.02), rot, M["glass"], C["Openings"])
            if o["sill"] > 0:
                box(f"{o['id']}_sill", (cx, cy, z0 - 0.015), (o["width"] + 0.06, w["thickness"] + 0.04, 0.03), rot, M["marble"], C["Openings"], 0.003)
        else:
            # interior doors stand open at 90 degrees so the tour can see through; the entry door is shut
            # "hinge": "b" puts the hinge at the opening's end nearer wall point b; "swing": -1 opens to the other side
            sw = o.get("swing", 1)
            nx, ny = -uy * sw, ux * sw
            # hinge 6 cm inside the opening so the open leaf stands proud of the side wall instead of sinking into it
            ho = o["offset"] + (o["width"] - 0.06 if o.get("hinge") == "b" else 0.06)
            hx, hy = w["a"][0] + ux * ho, w["a"][1] + uy * ho
            leaf = o["width"] - 0.04
            for dx in (-o["width"] / 2 - 0.03, o["width"] / 2 + 0.03):  # white frame (jambs and head) matching the door
                box(f"{o['id']}_jamb{dx > 0:d}", (cx + ux * dx, cy + uy * dx, z1 / 2), (0.06, w["thickness"] + 0.03, z1), rot, door_mat, C["Openings"], 0.002)
            box(o["id"] + "_head", (cx, cy, z1 + 0.03), (o["width"] + 0.12, w["thickness"] + 0.03, 0.06), rot, door_mat, C["Openings"], 0.002)
            # front doors (walnut) are shut, or stand "ajar" by that many degrees (building walk: about to go in)
            front = o["id"] == "door_entry" or o.get("closed") or "ajar" in o
            ang = math.radians(o.get("ajar", 0)) if front else math.radians(o.get("open", 90))
            if front:  # a shut or ajar leaf hangs right at the jamb
                ho = o["offset"] + (o["width"] - 0.02 if o.get("hinge") == "b" else 0.02)
                hx, hy = w["a"][0] + ux * ho, w["a"][1] + uy * ho
            e = -1 if o.get("hinge") == "b" else 1  # shut leaf runs from the hinge along +-u
            dx, dy = ux * e * math.cos(ang) + nx * math.sin(ang), uy * e * math.cos(ang) + ny * math.sin(ang)
            t = 0.045 if front else 0.04
            box(o["id"] + "_leaf", (hx + dx * leaf / 2, hy + dy * leaf / 2, z1 / 2), (leaf, t, z1 - 0.01),
                math.atan2(dy, dx), M["walnut"] if front else door_mat, C["Openings"], 0.002)  # entry doors match the walnut kitchen
            if "ajar" in o:  # a glimpse of the flat behind an ajar front door: 1.6 m of hallway, not open sky
                for nm, (a0, a1, b0, b1, z0_, z1_) in {"floor": (-0.7, 0.7, 0.1, 1.7, -0.05, 0.0), "back": (-0.7, 0.7, 1.6, 1.7, 0, 2.7),
                                                     "sideL": (-0.8, -0.7, 0.1, 1.7, 0, 2.7), "sideR": (0.7, 0.8, 0.1, 1.7, 0, 2.7),
                                                     "ceil": (-0.8, 0.8, 0.1, 1.7, 2.7, 2.75)}.items():
                    ca, cb = (a0 + a1) / 2, (b0 + b1) / 2
                    box(f"{o['id']}_vest_{nm}", (cx + ux * ca + nx * cb, cy + uy * ca + ny * cb, (z0_ + z1_) / 2),
                        (a1 - a0, b1 - b0, z1_ - z0_), rot, M["marble"] if nm == "floor" else M["plaster"], C["Openings"])
            # handle on both faces: steel plate + lever pointing back to the hinge, 1 m up near the free edge
            px, py = hx + dx * (leaf - 0.07), hy + dy * (leaf - 0.07)
            mx, my = -dy, dx
            for sgn in (1, -1):
                off = sgn * (t / 2 + 0.004)
                box(f"{o['id']}_plate{sgn > 0:d}", (px + mx * off, py + my * off, 1.0), (0.045, 0.008, 0.2 if front else 0.15),
                    math.atan2(dy, dx), M["steel"], C["Openings"], 0.002)
                off = sgn * (t / 2 + 0.04)
                box(f"{o['id']}_lever{sgn > 0:d}", (px - dx * 0.05 + mx * off, py - dy * 0.05 + my * off, 1.03), (0.13, 0.018, 0.02),
                    math.atan2(dy, dx), M["steel"], C["Openings"], 0.004)
                off = sgn * (t / 2 + 0.02)
                box(f"{o['id']}_neck{sgn > 0:d}", (px + mx * off, py + my * off, 1.03), (0.018, 0.04, 0.018),
                    math.atan2(dy, dx), M["steel"], C["Openings"], 0.002)


def sun_in_hdri(path):
    """Direction towards the brightest pixel of an equirectangular HDRI, in Blender's world mapping."""
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[:, :, :3].sum(axis=2)
    row, col = np.unravel_index(int(lum.argmax()), lum.shape)
    phi, theta = ((col + 0.5) / w - 0.5) * 2 * math.pi, ((row + 0.5) / h - 0.5) * math.pi
    return img, Vector((-math.cos(theta) * math.cos(phi), math.cos(theta) * math.sin(phi), math.sin(theta)))


def build_light(plan, assets, C):
    scene = bpy.context.scene
    img, sun_tex = sun_in_hdri(os.path.join(ROOT, "assets", assets["sky"]["id"],
                                            next(f for f in os.listdir(os.path.join(ROOT, "assets", assets["sky"]["id"])) if f.endswith(".hdr"))))
    # rotate the sky so its sun sits in SUN_FROM's direction, keeping the HDRI's own (low) elevation
    alpha = math.atan2(sun_tex.y, sun_tex.x) - math.atan2(SUN_FROM.y, SUN_FROM.x)
    elev = math.asin(max(min(sun_tex.z, 1), -1))
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    coord, mapping = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    env, bg, out = nt.nodes.new("ShaderNodeTexEnvironment"), nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    clamp = nt.nodes.new("ShaderNodeVectorMath")
    clamp.operation, clamp.inputs[1].default_value = "MINIMUM", (4.0, 4.0, 4.0)  # the sun lamp replaces the HDRI's sun disc
    env.image = img
    mapping.inputs["Rotation"].default_value[2] = alpha
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], clamp.inputs[0])
    nt.links.new(clamp.outputs["Vector"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 2.5
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.color, sun.angle = 18.0, (1.0, 0.7, 0.45), math.radians(0.8)
    ob = bpy.data.objects.new("sun", sun)
    elev = max(elev, math.radians(9))  # the HDRI sun sits ~2 deg up; 9 deg throws long golden patches onto the floor
    towards = Vector((SUN_FROM.x * math.cos(elev), SUN_FROM.y * math.cos(elev), math.sin(elev)))
    ob.rotation_euler = (-towards).to_track_quat("-Z", "Y").to_euler()
    C["Lights"].objects.link(ob)

    for r in plan["rooms"]:  # soft warm ceiling light over each tour spot (room centre if none), on as dusk starts
        xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
        area = 0.5 * abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(r["polygon"], r["polygon"][1:] + r["polygon"][:1])))
        spots = [s["pos"] for s in plan["spots"] if s["room"] == r["id"]] or [((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)]
        for i, (x, y) in enumerate(spots):
            light = bpy.data.lights.new(f"ceil_{r['id']}_{i}", "AREA")
            light.shape, light.size, light.size_y = "RECTANGLE", 0.8, 0.8
            light.energy, light.color = (12 + 3 * area) * 2.2 / len(spots), WARM
            ob = bpy.data.objects.new(f"ceil_{r['id']}_{i}", light)
            ob.location = (*r.get("light_at", (x, y)), r.get("light_z", plan["ceiling"]) - 0.01)
            C["Lights"].objects.link(ob)
    for i, (x, y, z) in enumerate(plan.get("lamps", [])):  # flush opal ceiling lamp + its light (stairwell, one per storey)
        cylinder(f"lamp_{i}", (x, y, z - 0.02), 0.16, 0.04, bpy.data.materials["opal"], C["Lights"])
        light = bpy.data.lights.new(f"lamp_{i}", "AREA")
        light.shape, light.size, light.energy, light.color = "DISK", 0.3, 40, WARM
        ob = bpy.data.objects.new(f"lamp_{i}", light)
        ob.location = (x, y, z - 0.045)
        C["Lights"].objects.link(ob)
    return elev


def render_settings(samples=64):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
    except TypeError:
        scene.cycles.device = "CPU"
    c = scene.cycles
    c.samples, c.use_denoising, c.max_bounces, c.caustics_reflective, c.caustics_refractive = samples, True, 10, False, False
    c.sample_clamp_indirect = 8.0
    c.film_exposure = 2.1  # brighter so rooms read open
    view = scene.view_settings
    for vt in ("AgX", "Filmic"):
        try:
            view.view_transform = vt
            break
        except TypeError:
            pass
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            view.look = look
            break
        except TypeError:
            pass


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    plan_path, out_path = argv[0], argv[1]
    plan = load_plan(plan_path)
    errors = validate(plan)
    if errors:
        sys.exit("plan has errors:\n" + "\n".join(errors))
    with open(os.path.join(ROOT, "assets.json"), encoding="utf-8") as f:
        assets = json.load(f)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    C = collections("Walls", "Floors", "Ceilings", "Openings", "Furniture", "Lights", "Spots")
    M = make_materials(assets)
    furniture.CEILING = plan["ceiling"]
    build_shell(plan, M, C)
    build_openings(plan, M, C)
    for item in plan["furniture"]:
        furniture.place(item, M, C["Furniture"], assets, ROOT)
    elev = build_light(plan, assets, C)
    for s in plan["spots"]:
        e = bpy.data.objects.new("spot_" + s["id"], None)
        e.location = (s["pos"][0], s["pos"][1], 1.6)
        C["Spots"].objects.link(e)
    render_settings()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_path))
    print(f"built {out_path}: {len(bpy.data.objects)} objects, sun elevation {math.degrees(elev):.1f} deg")


if __name__ == "__main__":
    main()
