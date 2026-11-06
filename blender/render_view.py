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
p.add_argument("--fill", type=float, default=1.0, help="multiplier on the soft ceiling lights")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
for o in bpy.data.objects:
    if any(o.name.startswith(h) for h in a.hide):
        o.hide_render = True
use_gpu()
apply_look(scene, a.fill, a.exposure, a.wb)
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
