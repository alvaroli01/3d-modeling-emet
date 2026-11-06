"""Export the flat without ceilings as a web-sized GLB for the dollhouse view.

Usage: blender -b out/flat.blend -P blender/export_dollhouse.py -- OUT.glb [--tex 512] [--max-polys 5000]
The dollhouse is seen from far away, so every texture is shrunk to --tex px and re-encoded as JPEG,
and any mesh denser than --max-polys is decimated down to about that many faces.
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("out")
p.add_argument("--tex", type=int, default=512)
p.add_argument("--max-polys", type=int, default=5000)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

for o in list(bpy.data.collections["Ceilings"].objects):
    bpy.data.objects.remove(o)
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    if o.data.shape_keys:  # some BlenderKit models carry shape keys the glTF exporter trips over
        o.shape_key_clear()
    n = len(o.data.polygons)
    if n > a.max_polys:
        o.modifiers.new("web", "DECIMATE").ratio = max(0.01, a.max_polys / n)
for mat in bpy.data.materials:  # height/displacement maps can't be saved as WebP and glTF ignores them anyway
    if mat.use_nodes:
        for node in [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
                     and any(k in n.image.name.lower() for k in ("height", "disp", "bump"))]:
            mat.node_tree.nodes.remove(node)
for img in bpy.data.images:
    if img.size[0] > a.tex:  # packed BlenderKit textures included; JPEG export re-encodes from these pixels
        img.scale(a.tex, max(1, img.size[1] * a.tex // img.size[0]))

out = os.path.abspath(a.out)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_image_format="JPEG",
                          export_apply=True, export_lights=False, export_cameras=False, use_visible=False,
                          export_morph=False, export_animations=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)  # web: ~5x smaller
print(f"DOLLHOUSE {out} {os.path.getsize(out) / 1e6:.1f} MB")
