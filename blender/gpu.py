"""Switch Cycles to the Mac GPU (Metal). The device lives in user preferences, not in the .blend,
so every render script calls this before rendering."""
import bpy


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
    except TypeError:
        print("GPU: Metal not available, rendering on CPU", flush=True)
        bpy.context.scene.cycles.device = "CPU"
        return False
    prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    for d in prefs.devices:
        d.use = d.type == "METAL"  # GPU only: mixing in the CPU slows Apple Silicon down
    bpy.context.scene.cycles.device = "GPU"
    print("GPU:", ", ".join(d.name for d in gpus), flush=True)
    return bool(gpus)
