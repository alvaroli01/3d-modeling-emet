"""Perspective test render of out/flat.blend.

Usage: blender -b out/flat.blend -P blender/render_view.py -- OUT.png --eye X Y Z --target X Y Z
       [--lens 16] [--res 1600 900] [--samples 64]
"""
import argparse
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.gpu import use_gpu  # noqa: E402
from blender.look import apply_look  # noqa: E402
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--eye", type=float, nargs=3, required=True)
p.add_argument("--target", type=float, nargs=3, required=True)
p.add_argument("--lens", type=float, default=16)
p.add_argument("--res", type=int, nargs=2, default=[1600, 900])
p.add_argument("--samples", type=int, default=64)
p.add_argument("--exposure", type=float)
p.add_argument("--wb", type=float, help="white balance temperature in K; lower neutralises the warm sun")
p.add_argument("--hide", nargs="*", default=[], help="object name prefixes to hide in this shot (e.g. a curtain right in front of the lens)")
p.add_argument("--hide-near", type=float, default=0, help="also hide curtains and door leaves closer than this (m, in plan) to the camera")
p.add_argument("--fill", type=float, default=1.0, help="multiplier on the soft ceiling lights")
p.add_argument("--clay", action="store_true", help="every surface plain white (bare 3D model), windows stay glass")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
for o in bpy.data.objects:
    if any(o.name.startswith(h) for h in a.hide):
        o.hide_render = True
    elif a.hide_near and ("curtain" in o.name.lower() or o.name.split(".")[0].endswith("_leaf")):
        c = sum((o.matrix_world @ Vector(v) for v in o.bound_box), Vector()) / 8
        r = a.hide_near * (1.4 if o.name.split(".")[0].endswith("_leaf") else 1.0)  # an open door leaf blocks more
        if ((c.x - a.eye[0]) ** 2 + (c.y - a.eye[1]) ** 2) ** 0.5 < r:
            o.hide_render = True
use_gpu()
apply_look(scene, a.fill, a.exposure, a.wb)
if a.clay:  # bare-model stage for the website: white clay everywhere except glass, so daylight still comes in
    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    b = clay.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.82, 0.82, 0.8, 1), 0.7
    for o in bpy.data.objects:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if m and not any(k in m.name.lower() for k in ("glass", "sheer", "emission", "bulb", "light")):
                slot.material = clay
cam = bpy.data.objects.new("view_cam", bpy.data.cameras.new("view_cam"))
scene.collection.objects.link(cam)
cam.data.lens, cam.data.clip_start = a.lens, 0.05
cam.location = a.eye
cam.rotation_euler = (Vector(a.target) - Vector(a.eye)).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = *a.res, 100
scene.cycles.samples = a.samples
scene.render.filepath = a.out
bpy.ops.render.render(write_still=True)
