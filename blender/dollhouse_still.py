"""Studio look for a dollhouse still (website demo): no ceilings, soft light-grey studio, sun from high above.
Chain before render_view.py: blender -b out/flat.blend -P blender/dollhouse_still.py -P blender/render_view.py -- OUT.png --clay ..."""
import math
import bpy

for o in list(bpy.data.collections["Ceilings"].objects):
    bpy.data.objects.remove(o)
w = bpy.context.scene.world
nt = w.node_tree
nt.nodes.clear()
bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.92, 0.93, 0.92, 1), 0.55
nt.links.new(bg.outputs[0], out.inputs[0])
sun = bpy.data.objects["sun"]
sun.data.color, sun.data.energy, sun.data.angle = (1, 0.97, 0.92), 4.0, math.radians(8)
sun.rotation_euler = (math.radians(35), 0, math.radians(-30))
for lt in bpy.data.lights:
    if lt.name.startswith("ceil_"):
        lt.energy = 0
bpy.context.scene.render.film_transparent = True  # the web page supplies the studio backdrop
