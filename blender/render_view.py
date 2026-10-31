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
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--eye", type=float, nargs=3, required=True)
p.add_argument("--target", type=float, nargs=3, required=True)
p.add_argument("--lens", type=float, default=16)
p.add_argument("--res", type=int, nargs=2, default=[1600, 900])
p.add_argument("--samples", type=int, default=64)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
use_gpu()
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
