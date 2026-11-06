"""Materials for the Wep scene: scanned CC0 PBR textures plus a few plain shaders (paint, metal, glass, light).

Meshes carry world-space UVs in metres (see blender/mesh.py), so `scale_m` is the real size one texture tile covers.
"""
import glob
import os

import bpy

# filename patterns per map: Poly Haven first, then ambientCG
MAPS = {
    "color": ("*_diff_*.jpg", "*_albedo_*.jpg", "*_Color.jpg"),
    "normal": ("*_nor_gl_*.jpg", "*_NormalGL.jpg"),
    "rough": ("*_rough_*.jpg", "*_Roughness.jpg"),
    "ao": ("*_ao_*.jpg", "*_AmbientOcclusion.jpg"),
}


def _find(asset_dir, key):
    for pattern in MAPS[key]:
        hits = sorted(glob.glob(os.path.join(asset_dir, "**", pattern), recursive=True))
        if hits:
            return hits[0]
    return None


def _new(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def pbr(name, asset_dir, scale_m, tint=None, rough_mul=1.0, normal_strength=1.0, rotate_uv=0.0, desaturate=False, wash=0.0):
    """Principled BSDF fed by the asset's colour, normal, roughness and AO maps at real-world scale."""
    if not os.path.isdir(asset_dir):
        raise FileNotFoundError(f"{name}: missing {asset_dir} (run tools/fetch_assets.py)")
    mat, nt, bsdf = _new(name)
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / scale_m, 1 / scale_m, 1)
    mapping.inputs["Rotation"].default_value[2] = rotate_uv
    nt.links.new(uv.outputs["UV"], mapping.inputs["Vector"])

    def image(key, colour):
        path = _find(asset_dir, key)
        if not path:
            return None
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        nt.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    color, ao = image("color", True), image("ao", False)
    if color is None:
        raise FileNotFoundError(f"{name}: no colour map in {asset_dir}")
    col_out = color.outputs["Color"]
    if ao is not None:
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 0.6
        nt.links.new(col_out, mul.inputs["A"])
        nt.links.new(ao.outputs["Color"], mul.inputs["B"])
        col_out = mul.outputs["Result"]
    if tint is not None:
        if desaturate:  # keep the weave/grain detail but drop the scan's own colour
            bw = nt.nodes.new("ShaderNodeRGBToBW")
            nt.links.new(col_out, bw.inputs["Color"])
            col_out = bw.outputs["Val"]
        t = nt.nodes.new("ShaderNodeMix")
        t.data_type, t.blend_type = "RGBA", "MULTIPLY"
        t.inputs["Factor"].default_value = 1.0
        t.inputs["B"].default_value = (*tint, 1)
        nt.links.new(col_out, t.inputs["A"])
        col_out = t.outputs["Result"]
    if wash:  # whitewash: blend toward white so the grain stays but softly (white-wood closets)
        w = nt.nodes.new("ShaderNodeMix")
        w.data_type = "RGBA"
        w.inputs["Factor"].default_value = wash
        w.inputs["B"].default_value = (0.92, 0.91, 0.88, 1)
        nt.links.new(col_out, w.inputs["A"])
        col_out = w.outputs["Result"]
    nt.links.new(col_out, bsdf.inputs["Base Color"])

    rough = image("rough", False)
    if rough is not None:
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = rough_mul
        nt.links.new(rough.outputs["Color"], m.inputs[0])
        nt.links.new(m.outputs["Value"], bsdf.inputs["Roughness"])
    normal = image("normal", False)
    if normal is not None:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(normal.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def paint(name, color, rough=0.45, coat=0.0):
    mat, _, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def metal(name, color, rough=0.25):
    mat, _, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def glass(name, rough=0.0):
    """Window glass that lets sun shadows through (shadow rays see it as transparent)."""
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["IOR"].default_value = 1.45
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def sheer(name, color=(0.93, 0.9, 0.84)):
    """Sheer linen curtain: translucent and partly see-through."""
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.55
    bsdf.inputs["Subsurface Weight"].default_value = 0.3
    return mat


def emission(name, color, strength):
    mat, nt, bsdf = _new(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Emission Color"].default_value = (*color, 1)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat
