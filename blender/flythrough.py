"""One continuous camera move for the website demo: dollhouse from above → drop into the living room → walk
to the windows, dining, kitchen and down the hallway. Rendered as a frame sequence the page scrubs on scroll.

Usage: blender -b out/flat.blend -P blender/flythrough.py -- OUT_DIR [--clay] [--frames 0 85] [--only 0 85 150]
       [--res 1280 720] [--samples 24]
"""
import argparse, math, os, sys
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.gpu import use_gpu  # noqa: E402
from blender.look import apply_look  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--clay", action="store_true")
p.add_argument("--frames", type=int, nargs=2)
p.add_argument("--only", type=int, nargs="*")
p.add_argument("--res", type=int, nargs=2, default=[1280, 720])
p.add_argument("--samples", type=int, default=24)
p.add_argument("--exposure", type=float, default=0.9)
p.add_argument("--step", type=int, default=1)
p.add_argument("--eevee", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

# (frame, eye, target, lens). Interior eye height 1.45 m, as approved for the client stills.
KEYS = [
    (0,   (20, -7, 22),      (6.6, 10.6, 0),   33),
    (40,  (12.5, -3, 12),    (6.0, 5.0, 0),    28),
    (66,  (5.4, 8.6, 5.5),   (5.4, 2.0, 0.3),  20),
    (86,  (5.2, 6.6, 1.5),   (5.6, 0.3, 1.05), 16),
    (104, (5.0, 5.8, 1.45),  (5.9, 0.3, 1.0),  16),
    (128, (5.6, 5.3, 1.45),  (8.6, 1.0, 1.0),  16),
    (152, (6.6, 6.7, 1.45),  (8.2, 3.0, 0.9),  16),
    (186, (6.95, 6.3, 1.5),  (8.6, 10.3, 1.0), 16),
    (214, (9.3, 9.0, 1.5),   (10.0, 13.0, 1.1), 14),
    (246, (10.05, 10.2, 1.45), (10.0, 13.6, 1.0), 12),
    (272, (10.1, 11.6, 1.45), (10.3, 15.0, 1.1), 12),
]
CEIL_FROM = 82  # camera is below ceiling height from here on

sc = bpy.context.scene
use_gpu()
apply_look(sc, 1.5, a.exposure, 5000)
sc.render.use_persistent_data = True
if a.eevee:  # real-time engine: seconds per frame instead of minutes, with ray-traced reflections and GI
    sc.render.engine = "BLENDER_EEVEE"
    e = sc.eevee
    for attr, val in (("use_raytracing", True), ("taa_render_samples", 32), ("use_shadows", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
        if hasattr(e, attr): setattr(e, attr, val)
sc.cycles.samples = a.samples
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *a.res, 100
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 90

# camera rays that miss everything see a plain studio backdrop; light and views through glass still see the sky
nt = sc.world.node_tree
outn = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
src = outn.inputs["Surface"].links[0].from_socket
lp, mix, studio = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBackground")
studio.inputs["Color"].default_value, studio.inputs["Strength"].default_value = (0.86, 0.86, 0.84, 1), 1.0
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
nt.links.new(src, mix.inputs[1]); nt.links.new(studio.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], outn.inputs["Surface"])

for o in bpy.data.collections["Ceilings"].objects:  # roof off while we look down at the model
    o.hide_render = True; o.keyframe_insert("hide_render", frame=CEIL_FROM - 1)
    o.hide_render = False; o.keyframe_insert("hide_render", frame=CEIL_FROM)

if a.clay:
    clay = bpy.data.materials.new("clay"); clay.use_nodes = True
    b = clay.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.82, 0.82, 0.8, 1), 0.7
    for o in bpy.data.objects:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if m and not any(k in m.name.lower() for k in ("glass", "sheer", "emission", "bulb", "light")):
                slot.material = clay

cam = bpy.data.objects.new("fly", bpy.data.cameras.new("fly")); sc.collection.objects.link(cam)
tgt = bpy.data.objects.new("fly_target", None); sc.collection.objects.link(tgt)
c = cam.constraints.new("TRACK_TO"); c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
cam.data.clip_start = 0.05
for f, eye, look, lens in KEYS:
    cam.location, tgt.location, cam.data.lens = eye, look, lens
    cam.keyframe_insert("location", frame=f); tgt.keyframe_insert("location", frame=f); cam.data.keyframe_insert("lens", frame=f)
for ob in (cam, tgt, cam.data):  # ease in/out at every stop so it reads as one smooth move
    for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
        for k in fc.keyframe_points:
            k.interpolation = "BEZIER"; k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
sc.camera = cam
os.makedirs(a.out, exist_ok=True)
frames = a.only if a.only is not None else range(a.frames[0], a.frames[1] + 1, a.step) if a.frames else range(0, KEYS[-1][0] + 1, a.step)
if a.only is None:  # animation mode keeps the scene loaded between frames (much faster than one render per call)
    sc.frame_start, sc.frame_end, sc.frame_step = frames.start, frames.stop - 1, frames.step
    sc.render.filepath = os.path.join(a.out, "####")
    bpy.ops.render.render(animation=True)
for f in a.only or []:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(a.out, f"{f:04d}.jpg")
    bpy.ops.render.render(write_still=True)
