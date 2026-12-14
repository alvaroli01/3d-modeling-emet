"""Top-down orthographic render of the flat with ceilings hidden, plus the pixel mapping for the viewer.

Usage: blender -b out/flat.blend -P blender/render_floorplan.py -- OUTDIR [--px-per-m 80] [--samples 64]
Writes OUTDIR/floorplan.jpg and OUTDIR/floorplan.json {px_per_m, x0, y1}: pixel = ((x - x0), (y1 - y)) * px_per_m.
"""
import argparse
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.gpu import use_gpu  # noqa: E402
from blender.cutaway import cutaway, studio  # noqa: E402
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("outdir")
p.add_argument("--px-per-m", type=int, default=110)
p.add_argument("--samples", type=int, default=64)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
use_gpu()
cutaway()  # no ceilings, coves, pendants or lamp squares over the rooms
studio(sun_elev=62, sun_az=-35, strength=0.8)  # soft daylight with short real wall shadows
walls = [o for o in bpy.data.collections["Walls"].objects]
pts = [o.matrix_world @ Vector(c) for o in walls for c in o.bound_box]
margin = 0.5
x0, x1 = min(p.x for p in pts) - margin, max(p.x for p in pts) + margin
y0, y1 = min(p.y for p in pts) - margin, max(p.y for p in pts) + margin

cam_data = bpy.data.cameras.new("top")
cam_data.type, cam_data.ortho_scale = "ORTHO", max(x1 - x0, y1 - y0)
cam = bpy.data.objects.new("top", cam_data)
scene.collection.objects.link(cam)
cam.location = ((x0 + x1) / 2, (y0 + y1) / 2, 30)
cam.rotation_euler = (0, 0, 0)
cam_data.clip_end = 100
scene.camera = cam
scene.render.resolution_x = round((x1 - x0) * a.px_per_m)
scene.render.resolution_y = round((y1 - y0) * a.px_per_m)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 90
scene.cycles.samples, scene.cycles.use_denoising = a.samples, True
os.makedirs(a.outdir, exist_ok=True)
scene.render.filepath = os.path.join(os.path.abspath(a.outdir), "floorplan.jpg")
bpy.ops.render.render(write_still=True)
with open(os.path.join(a.outdir, "floorplan.json"), "w") as f:
    json.dump({"px_per_m": a.px_per_m, "x0": x0, "y1": y1,
               "width": scene.render.resolution_x, "height": scene.render.resolution_y}, f)
print("FLOORPLAN done", scene.render.resolution_x, scene.render.resolution_y)
