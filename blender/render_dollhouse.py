"""Photoreal dollhouse for the web viewer: a Cycles orbit of the flat without ceilings, N frames you drag through.

Usage: blender -b out/flat.blend -P blender/render_dollhouse.py -- OUTDIR TOUR_JSON [--frames 24] [--res 1600 1000] [--samples 48]
Writes OUTDIR/doll_00.webp ... and OUTDIR/dollhouse.json {frames, width, height, pins: {node_id: [[u, v] per frame]}}
(u, v in 0..1 from the top-left), so the page can put each room's dot on every frame.
"""
import argparse
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.cutaway import cutaway, studio  # noqa: E402
from blender.gpu import use_gpu  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("outdir")
p.add_argument("tour")
p.add_argument("--frames", type=int, default=24)
p.add_argument("--res", type=int, nargs=2, default=[1600, 1000])
p.add_argument("--samples", type=int, default=48)
p.add_argument("--elev", type=float, default=55)
p.add_argument("--cut", type=float, default=2.2)
p.add_argument("--exposure", type=float, default=-0.1)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

scene = bpy.context.scene
use_gpu()
x0, y0, x1, y1, top = cutaway(cut=a.cut)
studio(strength=0.45)
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
radius = math.hypot(x1 - x0, y1 - y0) / 2

cam_data = bpy.data.cameras.new("orbit")
cam_data.lens, cam_data.clip_end = 40, 300
cam = bpy.data.objects.new("orbit", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
w, h = a.res
fov = 2 * math.atan(cam_data.sensor_width / 2 / cam_data.lens) * min(1, h / w)  # vertical fov limits a wide frame
dist = radius / math.sin(fov / 2) * 0.92
target = Vector((cx, cy, top * 0.25))

scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising = a.samples, True
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "WEBP"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.quality = 78
scene.view_settings.exposure = a.exposure

tour = json.load(open(a.tour))
nodes = [n for n in tour["nodes"] if n.get("on_plan", True) and n.get("level", 0) == 0]
pins = {n["id"]: [] for n in nodes}
os.makedirs(a.outdir, exist_ok=True)
corners = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" and not o.hide_render and o.visible_camera
           and o.name in bpy.context.view_layer.objects for c in o.bound_box]


def aim(i):
    az = math.radians(-120 + 360 * i / a.frames)  # frame 0 looks from the south-west, like the façade photos
    el = math.radians(a.elev)
    cam.location = target + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.shift_x = cam_data.shift_y = 0
    bpy.context.view_layer.update()


def extent():
    uv = [world_to_camera_view(scene, cam, q) for q in corners]
    return min(q.x for q in uv), max(q.x for q in uv), min(q.y for q in uv), max(q.y for q in uv)


# one zoom for the whole orbit (no pulsing), so the widest view fills 94% of the frame; each frame is then centred
cam_data.lens = 40
worst = 0
for i in range(a.frames):
    aim(i)
    u0, u1, v0, v1 = extent()
    worst = max(worst, u1 - u0, v1 - v0)
print("FIT worst", round(worst, 3), flush=True)
cam_data.lens = 40 * 0.94 / worst
for i in range(a.frames):
    aim(i)
    u0, u1, v0, v1 = extent()
    cam_data.shift_x, cam_data.shift_y = (u0 + u1) / 2 - 0.5, ((v0 + v1) / 2 - 0.5) * h / w
    bpy.context.view_layer.update()
    for n in nodes:
        v = world_to_camera_view(scene, cam, Vector((n["plan_xy"][0], n["plan_xy"][1], 0.05)))
        pins[n["id"]].append([round(v.x, 4), round(1 - v.y, 4)])
    scene.render.filepath = os.path.join(os.path.abspath(a.outdir), f"doll_{i:02d}.webp")
    bpy.ops.render.render(write_still=True)
    print(f"DOLL frame {i + 1}/{a.frames}", flush=True)
json.dump({"frames": a.frames, "width": w, "height": h, "pins": pins}, open(os.path.join(a.outdir, "dollhouse.json"), "w"))
print("DOLLHOUSE done", a.outdir)
