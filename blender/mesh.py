"""Mesh helpers. Vertices are built in world space, and every face gets a world-space UV in metres
(projected along the face's dominant axis), so textures keep their real-world size on any object."""
import math

import bmesh
import bpy


def _world_uvs(bm):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = (co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y)


def _finish(name, bm, materials, coll, bevel=0.0, smooth=False):
    bm.normal_update()
    _world_uvs(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if bevel > 0:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 3, "ANGLE"
        mod.harden_normals = True
        for p in me.polygons:
            p.use_smooth = True
    return ob


def box(name, center, size, rot_z, mat, coll, bevel=0.0):
    """Axis box of `size` [x, y, z] centred at `center`, rotated `rot_z` radians about its centre."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    c, s = math.cos(rot_z), math.sin(rot_z)
    for v in bm.verts:
        x, y, z = v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]
        v.co = (center[0] + x * c - y * s, center[1] + x * s + y * c, center[2] + z)
    return _finish(name, bm, [mat], coll, bevel)


def prism(name, polygon, z0, z1, mat, coll):
    """Vertical extrusion of a 2D polygon (any shape) from z0 to z1."""
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, z0)) for x, y in polygon]
    face = bm.faces.new(bottom)
    if face.normal.z > 0:
        face.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    top = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, z1 - z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(name, bm, [mat], coll)


def cylinder(name, center, radius, height, mat, coll, segments=32, radius_top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                          radius2=radius if radius_top is None else radius_top, depth=height)
    bmesh.ops.translate(bm, verts=bm.verts, vec=center)
    return _finish(name, bm, [mat], coll, smooth=True)
