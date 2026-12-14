"""The approved look (Alvaro, 2026-11-03): white walls and ceiling, warm sun, brighter fill. Shared by stills and panos."""
import bpy


def apply_look(scene, fill=1.0, exposure=None, wb=None):
    for lt in bpy.data.lights:
        if lt.name.startswith("ceil_"):
            lt.energy *= fill
    for name in ("ceiling", "plaster"):  # client wants white ceiling and walls: flat white paint, keep the plaster normal map
        if name not in bpy.data.materials:  # exterior scenes have neither
            continue
        nt = bpy.data.materials[name].node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        for link in list(bsdf.inputs["Base Color"].links):
            nt.links.remove(link)
        bsdf.inputs["Base Color"].default_value = (0.86, 0.86, 0.85, 1)
    if exposure is not None:
        scene.cycles.film_exposure = exposure
    if wb:
        scene.view_settings.use_white_balance = True
        scene.view_settings.white_balance_temperature = wb
