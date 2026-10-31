"""Export the flat without ceilings as a web-sized GLB for the dollhouse view.

Usage: blender -b out/flat.blend -P blender/export_dollhouse.py -- OUT.glb [--tex 1024] [--max-mb 40]
Textures are shrunk to --tex px and heavy meshes are decimated until the file fits --max-mb.
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--tex", type=int, default=1024)
p.add_argument("--max-mb", type=float, default=40)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

for o in list(bpy.data.collections["Ceilings"].objects):
    bpy.data.objects.remove(o)
for img in bpy.data.images:
    if img.size[0] > a.tex and img.source == "FILE":
        img.scale(a.tex, max(1, img.size[1] * a.tex // img.size[0]))

out = os.path.abspath(a.out)
os.makedirs(os.path.dirname(out), exist_ok=True)


def export():
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="JPEG",
                              export_apply=True, export_lights=False, export_cameras=False, use_visible=False)
    return os.path.getsize(out) / 1e6


size = export()
ratio = 0.5
while size > a.max_mb and ratio > 0.05:
    for o in bpy.data.objects:  # thin out the densest meshes (sofa, bed, curtains) first
        if o.type == "MESH" and len(o.data.polygons) > 20000:
            m = o.modifiers.get("web") or o.modifiers.new("web", "DECIMATE")
            m.ratio = ratio
    size = export()
    ratio /= 2
print(f"DOLLHOUSE {out} {size:.1f} MB")
