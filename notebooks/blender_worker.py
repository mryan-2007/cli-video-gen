"""Run from Blender in background mode. Scene and materials are only changed in memory."""
import json
from pathlib import Path
import sys
import time

import bpy

EVENT = "LINDON_RENDER "


def emit(kind, **fields):
    print(EVENT + json.dumps({"event": kind, **fields}), flush=True)


def inspect(scene):
    rigs = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    skinned = [obj for obj in scene.objects if obj.type == "MESH"
               and any(mod.type == "ARMATURE" and mod.object in rigs for mod in obj.modifiers)]
    animated = sum(bool(rig.animation_data and
                        (rig.animation_data.action or rig.animation_data.nla_tracks)) for rig in rigs)
    # Blender 4.5's implementation skips packed entries with packed=False.
    external = sorted({path for path in bpy.utils.blend_paths(absolute=True, packed=False) if path})
    emit("scene", version=list(bpy.app.version), camera=bool(scene.camera),
         first=scene.frame_start, last=scene.frame_end,
         fps=scene.render.fps / scene.render.fps_base,
         armatures=len(rigs), skinned_meshes=len(skinned), animated_armatures=animated,
         external=external)


def configure(scene, settings, backend):
    render = scene.render
    render.resolution_x, render.resolution_y = settings["dimensions"]
    render.resolution_percentage = 100
    render.use_border = False
    render.use_persistent_data = True
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    render.image_settings.compression = 15
    if backend == "eevee":
        render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = settings["samples"]
        scene.eevee.use_raytracing = settings["raytracing"]
        return

    render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.samples = settings["samples"]
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = settings["noise_threshold"]
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_prefilter = settings["denoising_prefilter"]
    cycles.denoising_use_gpu = settings["gpu_denoise"] and backend != "cpu"
    if backend == "cpu":
        cycles.device = "CPU"
        emit("device", backend="cpu", names=["CPU"])
        return

    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = backend.upper()
    devices = preferences.get_devices_for_type(backend.upper())
    for device in devices:
        device.use = device.type == backend.upper()
    names = [device.name for device in devices if device.use]
    if not names:
        raise RuntimeError(f"Cycles found no usable {backend.upper()} devices.")
    cycles.device = "GPU"
    emit("device", backend=backend, names=names)


def confirm_eevee(info):
    vendor = info.get("vendor", "")
    renderer = info.get("renderer", "")
    if "nvidia" not in (vendor + " " + renderer).lower():
        raise RuntimeError(f"Eevee did not get NVIDIA graphics. Vendor {vendor}, renderer {renderer}.")
    emit("device", backend="eevee", names=[renderer], vendor=vendor)


def render_frames(scene, job):
    backend = job["backend"]
    configure(scene, job["settings"], backend)
    graphics = {}

    def record_graphics(_scene):
        import gpu
        graphics["vendor"] = gpu.platform.vendor_get()
        graphics["renderer"] = gpu.platform.renderer_get()

    if backend == "eevee":
        bpy.app.handlers.render_post.append(record_graphics)
    if job["operation"] == "probe":
        scene.render.resolution_x, scene.render.resolution_y = 32, 56
        scene.eevee.taa_render_samples = 1
        scene.frame_set(job["frames"][0])
        result = bpy.ops.render.render()
        if "FINISHED" not in result:
            raise RuntimeError("The Eevee probe render did not finish.")
        confirm_eevee(graphics)
        return

    for index, frame in enumerate(job["frames"]):
        start = time.monotonic()
        scene.frame_set(frame)
        scene.render.filepath = str(Path(job["scratch"]) / f"frame_{frame:04d}.png")
        result = bpy.ops.render.render(write_still=True)
        if "FINISHED" not in result:
            raise RuntimeError(f"Blender did not finish frame {frame:04d}.")
        seconds = time.monotonic() - start
        if index == 0 and backend == "eevee":
            confirm_eevee(graphics)
        emit("frame", frame=frame, seconds=seconds)


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())
    scene = bpy.context.scene
    if job["operation"] == "inspect":
        inspect(scene)
    else:
        render_frames(scene, job)


if __name__ == "__main__":
    main()
