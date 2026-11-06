"""Render one equirectangular 360 pano per tour spot (spot_<id> empties in out/flat.blend).

Usage: blender -b out/flat.blend -P blender/render_panos.py -- OUTDIR [--samples 128] [--width 4096] [--ids s01 s02]
Pano centre (yaw 0) faces +y, the top of the plan. Existing panos are skipped, so an interrupted run resumes.
"""
import argparse
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.gpu import use_gpu  # noqa: E402
from blender.look import apply_look  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("outdir")
p.add_argument("--samples", type=int, default=128)
p.add_argument("--width", type=int, default=4096)
p.add_argument("--ids", nargs="*")
p.add_argument("--force", action="store_true")
p.add_argument("--exposure", type=float, default=1.0)  # stills look at 1.4, but panos face the windows
p.add_argument("--wb", type=float, default=5000)
p.add_argument("--fill", type=float, default=1.5)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
use_gpu()
apply_look(scene, a.fill, a.exposure, a.wb)
cam_data = bpy.data.cameras.new("pano")
cam_data.type = "PANO"
cam_data.panorama_type = "EQUIRECTANGULAR"
cam_data.clip_start = 0.05
cam = bpy.data.objects.new("pano", cam_data)
scene.collection.objects.link(cam)
cam.rotation_euler = (math.pi / 2, 0, 0)  # looks along +y with +z up
scene.camera = cam
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = a.width, a.width // 2, 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 88
scene.cycles.samples = a.samples

os.makedirs(a.outdir, exist_ok=True)
spots = [o for o in bpy.data.objects if o.name.startswith("spot_")]
for o in sorted(spots, key=lambda o: o.name):
    sid = o.name[len("spot_"):]
    out = os.path.join(os.path.abspath(a.outdir), f"{sid}.jpg")
    if (a.ids and sid not in a.ids) or (os.path.exists(out) and not a.force):
        continue
    cam.location = o.location
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print(f"PANO {sid} done", flush=True)
