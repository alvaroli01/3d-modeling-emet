"""Render-time tweaks for the hallway still (client round 2026-11-09). Run before render_view.py; never saves the .blend.
Closes the bath-2 door, makes the entry door white, hall wardrobe white oak with steel handles."""
import bpy, bmesh, math
from mathutils import Matrix, Vector

def verts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]

def close_leaf(prefix):
    j0, j1 = (sum(verts(bpy.data.objects[f"{prefix}_jamb{i}"]), Vector()) / 8 for i in (0, 1))
    c = (j0 + j1) / 2; u = (j1 - j0); u.z = 0; u.normalize()
    leaf = bpy.data.objects[f"{prefix}_leaf"]; vs = verts(leaf)
    lc = sum(vs, Vector()) / len(vs)
    # hinge = leaf end nearest the opening centre line
    far = max(vs, key=lambda v: (v - lc).xy.length); d = (far - lc); d.z = 0; d.normalize()
    ends = [lc + d * max((v - lc).dot(d) for v in vs), lc - d * max((lc - v).dot(d) for v in vs)]
    hinge = min(ends, key=lambda e: (e - c).xy.length)
    best = None
    for ang in (math.pi / 2, -math.pi / 2):
        R = Matrix.Translation(Vector((hinge.x, hinge.y, 0))) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Translation(Vector((-hinge.x, -hinge.y, 0)))
        nc = R @ lc
        if best is None or (nc - c).xy.length < best[0]: best = ((nc - c).xy.length, R)
    leaf.data.transform(leaf.matrix_world.inverted() @ best[1] @ leaf.matrix_world)
    leaf.data.update()

close_leaf("door_b2")
M = bpy.data.materials
bpy.data.objects["door_entry_leaf"].material_slots[0].material = M["door"]
steel = M.get("steel_handle") or M.new("steel_handle")
steel.use_nodes = True
b = steel.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.62, 0.62, 0.63, 1); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.32
for o in bpy.data.objects:
    if o.name.startswith("wr_hall_"):
        for s in o.material_slots:
            if s.material and s.material.name == "oak": s.material = M["white_oak"]
            elif s.material and s.material.name == "brass": s.material = steel
# kitchen tall unit next to the hallway: white like the rest of the kitchen (client wants light kitchen units)
for o in bpy.data.objects:
    if o.name.startswith("wr_kit_"):
        for s in o.material_slots:
            if s.material and s.material.name == "walnut": s.material = M["door"]
            elif s.material and s.material.name == "brass": s.material = steel
# whole kitchen white with steel handles (client: light kitchen units); island marble top stays
for o in bpy.data.objects:
    if o.name.startswith(("kitchen", "tall_kit", "island")):
        for s in o.material_slots:
            if s.material and s.material.name == "walnut": s.material = M["door"]
            elif s.material and s.material.name == "brass": s.material = steel
