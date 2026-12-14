"""Shared cut-away look for the dollhouse orbit and the floor plan: no ceilings (nor anything hung from them or stacked
above them), soft neutral daylight from high up, interior lights on but never seen as glowing squares."""
import math

import bpy
from mathutils import Vector


def zmin(o):
    return min((o.matrix_world @ Vector(c)).z for c in o.bound_box)


def cutaway(cut=None):
    """Remove ceilings, false ceilings, pendants, lamps, storeys above and the hallway glimpses behind ajar front doors;
    with cut, every wall and piece taller than cut metres is sliced flat there (Matterport-style dollhouse walls).
    Returns the walls' bounding box and the height they now reach."""
    ceil = [o for o in bpy.data.collections["Ceilings"].objects if o.name.startswith("ceiling_slab")]
    top = zmin(ceil[0]) if ceil else 2.6
    for o in list(bpy.data.objects):
        if o.type == "CURVE" and (o.name.startswith("pend_") or zmin(o) >= (cut or top) - 0.25):  # pendant glow rings
            bpy.data.objects.remove(o)
            continue
        if o.type != "MESH":
            continue
        if (o.name in bpy.data.collections["Ceilings"].objects or o.name.startswith(("fc_", "pend_", "lamp_"))
                or "_vest_" in o.name or zmin(o) >= (cut or top) - 0.25):
            bpy.data.objects.remove(o)
    floors = [o.matrix_world @ Vector(c) for o in bpy.data.collections["Floors"].objects if o.name.startswith("floor_")
              for c in o.bound_box]
    fx0, fx1 = min(q.x for q in floors) - 0.25, max(q.x for q in floors) + 0.25
    fy0, fy1 = min(q.y for q in floors) - 0.25, max(q.y for q in floors) + 0.25
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:  # ajar front doors swing out past the shell
        c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
        if not (fx0 <= c.x <= fx1 and fy0 <= c.y <= fy1):
            bpy.data.objects.remove(o)
    if cut:
        for o in [o for o in bpy.data.objects if o.type == "MESH"]:
            mw = o.matrix_world
            zmax = max((mw @ Vector(c)).z for c in o.bound_box)
            if zmax <= cut:
                continue
            if o.name.startswith("stair") and zmax > cut + 0.3:  # a stair soffit or rail rising past the cut would flatten into a ramp
                bpy.data.objects.remove(o)
                continue
            o.data = o.data.copy()  # shared meshes sit at different heights
            inv = mw.inverted()
            for v in o.data.vertices:
                w = mw @ v.co
                if w.z > cut:
                    w.z = cut
                    v.co = inv @ w
        top = cut
    for lt in bpy.data.lights:  # ceiling area lights would pool as bright squares on the floor seen from above
        if lt.type != "SUN":  # pendant point lights too: they leave a round glow on the floor
            lt.energy = 0
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.visible_camera = False
    return (fx0 + 0.05, fy0 + 0.05, fx1 - 0.05, fy1 - 0.05, top)


def studio(sun_elev=55, sun_az=-35, strength=0.7):
    """Neutral soft sky + a warm sun from high up, so walls throw short real shadows into the rooms."""
    w = bpy.context.scene.world
    nt = w.node_tree
    nt.nodes.clear()
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.93, 0.93, 0.95, 1), strength
    nt.links.new(bg.outputs[0], out.inputs[0])
    sun = bpy.data.objects["sun"]
    sun.data.color, sun.data.energy, sun.data.angle = (1, 0.95, 0.88), 4.5, math.radians(6)
    sun.rotation_euler = (math.radians(90 - sun_elev), 0, math.radians(sun_az))
