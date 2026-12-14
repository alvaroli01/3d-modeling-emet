"""Procedural residential tower at sunset for the website demo (hero + façade close-up).
Usage: blender -b --factory-startup -P blender/demo_tower.py -- OUT.png --shot wide|close [--res 2400 1350] [--samples 96]"""
import argparse, math, random, sys
import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("out"); p.add_argument("--shot", default="wide")
p.add_argument("--res", type=int, nargs=2, default=[2400, 1350]); p.add_argument("--samples", type=int, default=96)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = a.samples; sc.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences; prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    sc.cycles.device = "GPU"
except Exception: pass
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"

def mat(name, col, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m

def box(name, loc, size, m):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object
    o.name = name; o.scale = (size[0] / 2, size[1] / 2, size[2] / 2); o.data.materials.append(m)
    return o

# sky: Nishita sunset
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True; nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"
sky.sun_elevation, sky.sun_rotation = math.radians(float(__import__("os").environ.get("SE", 2))), math.radians(float(__import__("os").environ.get("SR", 0)))
sky.air_density, sky.aerosol_density, sky.ozone_density = 1.4, 4.0, 2.0

bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.get("World Output") or nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0]); bg.inputs[1].default_value = 0.35

glass = mat("glass", (0.05, 0.07, 0.09), rough=0.04, metal=0.85)
frame = mat("frame", (0.06, 0.06, 0.065), rough=0.4, metal=0.6)
slab = mat("slab", (0.55, 0.52, 0.48), rough=0.6)
rail = mat("rail", (0.3, 0.35, 0.38), rough=0.02, metal=0.3)
gold = mat("soffit", (0.9, 0.7, 0.4), emit=(1.0, 0.62, 0.3), strength=2.0)
warm = [mat(f"room{i}", (0.2, 0.15, 0.1), emit=(1.0, 0.68 - i * 0.04, 0.38), strength=s)
        for i, s in enumerate((0.0, 0.0, 0.5, 0.9, 1.5))]
city = mat("city", (0.08, 0.08, 0.09), rough=0.7)
cwin = mat("cwin", (0.1, 0.1, 0.1), emit=(1.0, 0.7, 0.4), strength=0.4)
tree = mat("tree", (0.03, 0.06, 0.03), rough=0.9)
ground = mat("ground", (0.04, 0.05, 0.04), rough=0.9)

W, D, FL, H = 26.0, 18.0, 28, 3.3
for f in range(FL):
    z = f * H
    box(f"slab{f}", (0, -0.9, z + 0.15), (W + 0.4, D + 1.8, 0.3), slab)
    box(f"soff{f}", (0, -D / 2 - 1.79, z + 0.02), (W + 0.3, 0.02, 0.03), gold)  # warm strip under each balcony edge
    box(f"rail{f}", (0, -D / 2 - 1.75, z + 0.85), (W + 0.3, 0.04, 1.1), rail)
    box(f"core{f}", (0, 1.0, z + H / 2 + 0.15), (W - 0.2, D - 2.2, H - 0.3), glass)
    for u in range(8):  # rooms glowing behind the south glass
        x = -W / 2 + (u + 0.5) * W / 8
        box(f"rm{f}_{u}", (x, -D / 2 + 0.6, z + H / 2 + 0.15), (W / 8 - 0.15, 0.4, H - 0.4), glass if random.random() < 0.45 else random.choice(warm[2:]))
    for u in range(9):
        x = -W / 2 + u * W / 8
        box(f"mul{f}_{u}", (x, -D / 2 - 0.01, z + H / 2 + 0.15), (0.12, 0.12, H - 0.3), frame)
box("crown", (0, 0, FL * H + 2), (W + 0.4, D + 0.4, 4), frame)
bpy.ops.mesh.primitive_plane_add(size=2000); bpy.context.object.data.materials.append(ground)
for i in range(140):  # low-rise city around the park
    x, y = random.uniform(-500, 500), random.uniform(60, 700)
    hgt = random.uniform(8, 45) * (1.6 if random.random() < 0.15 else 1)
    o = box(f"bld{i}", (x, y, hgt / 2), (random.uniform(12, 35), random.uniform(12, 35), hgt), city)
    if random.random() < 0.6: o.data.materials.append(cwin); o.data.polygons[random.randrange(6)].material_index = 1
for i in range(260):  # park trees in front
    x, y = random.uniform(-160, 160), random.uniform(-160, -18)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=random.uniform(3, 6), location=(x, y, random.uniform(3, 6)))
    bpy.context.object.data.materials.append(tree)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy, sun.data.color = 2.5, (1.0, 0.6, 0.35); sun.rotation_euler = (math.radians(88), 0, math.radians(-160))

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
if a.shot == "wide":
    eye, tgt, cam.data.lens = Vector((-40, -150, 25)), Vector((-28, 0, 52)), 32
else:
    eye, tgt, cam.data.lens = Vector((-3, -36, 46)), Vector((0, -9, 47)), 30
cam.location = eye; cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x, sc.render.resolution_y = a.res
sc.render.filepath = a.out
bpy.ops.render.render(write_still=True)
