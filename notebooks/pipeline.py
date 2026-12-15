"""Shared notebook runtime. The notebook generator embeds this and the Blender worker."""
from dataclasses import dataclass
from hashlib import sha256
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import stat
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from uuid import uuid4
from zipfile import ZIP_STORED, ZipFile, is_zipfile

VERSION = "4.5.17"
BLENDER_TAR_SHA256 = "b7d09d1aa7c346fed1e56390e815dbf1589d47324734fbad9e2007fe75ca0b8d"
BLENDER_TAR = f"blender-{VERSION}-linux-x64.tar.xz"
PRESETS = {"draft": (360, 640, 3, .19, 32), "preview": (720, 1280, 8, .13, 48),
           "final": (1080, 1920, 12, .10, 64)}
BENCH_FRAMES = (29, 124, 174)
POSES = {29: "Stride", 124: "Reach", 174: "Contact and reaction"}
FRAME_COUNT, FPS = 180, 30
EVENT = "LINDON_RENDER "
PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
PNG_END = b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
GIB = 1024 ** 3


@dataclass
class Job:
    folder: Path
    scratch: Path
    blender: Path
    blend: Path
    worker: Path
    gpus: str
    settings: dict


def run(*args, **kwargs):
    return subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def json_text(value):
    return json.dumps(value, sort_keys=True, indent=2) + "\n"


def file_hash(path):
    digest = sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def publish(path, *, source=None, text=None):
    """A partial transfer never occupies a frame's final filename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.{uuid4().hex}.part")
    try:
        if source is not None:
            shutil.copyfile(source, partial)
        else:
            partial.write_text(text, encoding="utf-8")
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def get_https(url, output, max_bytes):
    if urlsplit(url).scheme != "https":
        raise ValueError("Downloads require HTTPS.")
    pending = output.with_suffix(output.suffix + ".part")
    try:
        request = Request(url, headers={"User-Agent": "Lindon-Notebook-Render/1"})
        with urlopen(request, timeout=90) as response, pending.open("wb") as file:
            size = 0
            while data := response.read(1024 * 1024):
                size += len(data)
                if size > max_bytes:
                    raise ValueError(f"Download exceeds the {max_bytes // (1024 ** 2)} MiB limit.")
                file.write(data)
        pending.replace(output)
    except (URLError, OSError) as error:
        # URLs for Actions artifacts can contain a short-lived signed credential.
        detail = f"HTTP {error.code}" if isinstance(error, HTTPError) else type(error).__name__
        raise RuntimeError(f"Download failed ({detail}). Check the runtime's Internet access and the source.") from None
    finally:
        pending.unlink(missing_ok=True)
    return output


def install_tools(scratch, compare_eevee):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Use the Linux x86-64 runtime supplied by Colab or Kaggle.")
    tools = scratch / "tools"
    tools.mkdir(exist_ok=True)
    install_name = BLENDER_TAR.removesuffix(".tar.xz")
    blender = tools / install_name / "blender"
    if not blender.is_file():
        archive = tools / BLENDER_TAR
        if not archive.is_file() or file_hash(archive) != BLENDER_TAR_SHA256:
            print(f"Downloading Blender {VERSION} LTS.")
            get_https(f"https://download.blender.org/release/Blender4.5/{BLENDER_TAR}", archive, GIB)
        if file_hash(archive) != BLENDER_TAR_SHA256:
            raise RuntimeError("The Blender archive failed SHA-256 verification.")
        with tempfile.TemporaryDirectory(dir=tools) as unpack:
            run("tar", "-xJf", archive, "-C", unpack)
            (Path(unpack) / install_name).replace(blender.parent)
        archive.unlink()

    linked = run("ldd", blender, capture_output=True, text=True).stdout
    packages = []
    if "not found" in linked:
        packages.extend(("libx11-6", "libxfixes3", "libxi6", "libxrender1",
                         "libxxf86vm1", "libgl1", "libxkbcommon0"))
    if compare_eevee:
        libraries = run("ldconfig", "-p", capture_output=True, text=True).stdout
        packages.extend(pkg for lib, pkg in (("libEGL.so.1", "libegl1"), ("libGL.so.1", "libgl1"))
                        if lib not in libraries)
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        packages.append("ffmpeg")
    if packages:
        prefix = [] if os.geteuid() == 0 else ["sudo"]
        run(*prefix, "apt-get", "-qq", "update")
        run(*prefix, "apt-get", "-qq", "install", "-y", "--no-install-recommends", *sorted(set(packages)))

    if importlib.util.find_spec("PIL") is None:
        run(sys.executable, "-m", "pip", "install", "--quiet", "Pillow")
    print(run(blender, "--version", capture_output=True, text=True).stdout.splitlines()[0])
    print(run("ffmpeg", "-version", capture_output=True, text=True).stdout.splitlines()[0])
    return blender


def detect_nvidia():
    if not shutil.which("nvidia-smi"):
        raise RuntimeError("No NVIDIA GPU is visible. Select a GPU accelerator and restart the notebook session.")
    result = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total",
                             "--format=csv,noheader"], text=True, capture_output=True)
    if result.returncode or not result.stdout.strip() or "No devices" in result.stdout:
        raise RuntimeError("No NVIDIA GPU is visible. Select a GPU accelerator and restart the notebook session.")
    return result.stdout.strip()


class StopRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def github_artifact(repo, artifact_id, token, output):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or int(artifact_id) <= 0:
        raise ValueError("Use a GitHub owner/repository and a positive Actions artifact ID.")
    if not token:
        raise RuntimeError("Provide GITHUB_TOKEN through notebook Secrets or use an uploaded artifact ZIP.")
    api = f"https://api.github.com/repos/{repo}/actions/artifacts/{int(artifact_id)}/zip"
    request = Request(api, headers={"Authorization": f"Bearer {token}",
                                     "Accept": "application/vnd.github+json"})
    try:
        with build_opener(StopRedirect()).open(request, timeout=30):
            raise RuntimeError("The GitHub artifact API did not return a download redirect.")
    except HTTPError as error:
        location = error.headers.get("Location")
        if error.code not in (301, 302, 303, 307, 308) or not location:
            raise RuntimeError(f"GitHub artifact lookup returned HTTP {error.code}. "
                               "Check the artifact ID, expiration and Actions read permission.") from None
    except URLError:
        raise RuntimeError("GitHub artifact lookup failed. Check the runtime's Internet access.") from None
    # The authenticated request ends at api.github.com. The signed download uses no token.
    return get_https(location, output, 4 * GIB)


def safe_unzip(path, root):
    root.mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 20_000 or sum(entry.file_size for entry in entries) > 4 * GIB:
            raise ValueError("Use a project or checkpoint ZIP with fewer files and under 4 GiB unpacked.")
        seen = set()
        for entry in entries:
            name = PurePosixPath(entry.filename)
            attributes = stat.S_IFMT(entry.external_attr >> 16)
            if (name.is_absolute() or ".." in name.parts or "\\" in entry.filename or name in seen
                    or attributes not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError(f"Invalid ZIP member {entry.filename!r}.")
            target = root.joinpath(*name.parts)
            if not target.resolve().is_relative_to(root.resolve()):
                raise ValueError(f"Invalid ZIP destination {entry.filename!r}.")
            seen.add(name)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)


def select_blend(path, scratch, member=""):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Project input was not found at {path}.")
    if path.suffix.lower() == ".blend":
        return path
    root = Path(tempfile.mkdtemp(prefix="project-", dir=scratch))
    safe_unzip(path, root)
    if member:
        selected = (root / member).resolve()
        if not selected.is_relative_to(root) or not selected.is_file() or selected.suffix.lower() != ".blend":
            raise ValueError("BLEND_MEMBER must point to a .blend inside the ZIP.")
        return selected
    candidates = sorted(root.rglob("*.blend"))
    named = [file for file in candidates if file.name == "lindon-ceremony.blend"]
    candidates = named or candidates
    if len(candidates) != 1:
        found = ", ".join(str(file.relative_to(root)) for file in candidates) or "none"
        raise ValueError("Use the Actions artifact ZIP containing the saved Blender project, or set "
                         f"BLEND_MEMBER for a ZIP with several projects. Candidates: {found}")
    return candidates[0]


def kaggle_project():
    candidates = []
    for path in Path("/kaggle/input").rglob("*"):
        if path.suffix.lower() == ".blend" and path.is_file():
            candidates.append(path)
        elif path.suffix.lower() == ".zip" and is_zipfile(path):
            with ZipFile(path) as archive:
                if any(name.lower().endswith(".blend") for name in archive.namelist()):
                    candidates.append(path)
    if len(candidates) != 1:
        found = ", ".join(str(path) for path in candidates) or "none"
        raise ValueError("Attach the Actions artifact as a private Kaggle input or set "
                         f"SOURCE_PATH to its exact path. Candidates: {found}")
    return candidates[0]


def png_size(path):
    try:
        with path.open("rb") as file:
            header = file.read(24)
            if len(header) != 24 or header[:16] != PNG_HEADER:
                return None
            file.seek(-12, os.SEEK_END)
            if file.read() != PNG_END:
                return None
    except (OSError, ValueError):
        return None
    return struct.unpack(">II", header[16:24])


def frame_file(directory, frame):
    return directory / f"frame_{frame:04d}.png"


def blender_job(job, operation, backend="", configuration=None, frames=(), save_to=None, timeout=None):
    work = Path(tempfile.mkdtemp(prefix=f"{operation}-{backend}-", dir=job.scratch))
    settings = work / "job.json"
    settings.write_text(json_text(dict(operation=operation, backend=backend, frames=list(frames),
                                      settings=configuration, scratch=str(work))))
    log_path = work / "blender.log"
    command = [str(job.blender), "-b", "--factory-startup", "--disable-autoexec", str(job.blend),
               "--python-exit-code", "71", "-P", str(job.worker), "--", str(settings)]
    events = []
    environment = os.environ.copy()
    environment.pop("DISPLAY", None)
    environment.pop("WAYLAND_DISPLAY", None)
    with log_path.open("w") as log:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors="replace", bufsize=1, env=environment,
                                   start_new_session=True)
        timer = None
        timed_out = threading.Event()

        def terminate(which):
            try:
                os.killpg(process.pid, which)
            except ProcessLookupError:
                pass

        def expire():
            timed_out.set()
            terminate(signal.SIGKILL)

        if timeout is not None:
            timer = threading.Timer(timeout, expire)
            timer.start()
        try:
            for line in process.stdout:
                log.write(line)
                if not line.startswith(EVENT):
                    continue
                event = json.loads(line[len(EVENT):])
                if event["event"] == "frame":
                    frame = event["frame"]
                    image = frame_file(work, frame)
                    if png_size(image) != tuple(configuration["dimensions"]):
                        raise RuntimeError(f"Blender wrote an invalid PNG for frame {frame:04d}.")
                    if save_to is not None:
                        publish(frame_file(save_to, frame), source=image)
                        image.unlink()
                    print(f"{backend.upper()} frame {frame:03d} · {event['seconds']:.2f} s", flush=True)
                if event["event"] == "device":
                    print(f"{backend.upper()} device · {', '.join(event['names'])}", flush=True)
                events.append(event)
            code = process.wait()
        finally:
            if timer:
                timer.cancel()
            if process.poll() is None:
                terminate(signal.SIGTERM)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    terminate(signal.SIGKILL)
                    process.wait()
            process.stdout.close()

    if timed_out.is_set() or code:
        reason = "timed out" if timed_out.is_set() else f"exited with status {code}"
        tail = "\n".join(log_path.read_text(errors="replace").splitlines()[-9:])
        raise RuntimeError(f"Blender {operation} {reason}. Log at {log_path}\n{tail}")
    if operation == "render":
        saved = [row["frame"] for row in events if row["event"] == "frame"]
        if saved != list(frames):
            raise RuntimeError(f"Blender did not complete the requested frame set. Log at {log_path}")
    return events


def prepare(scratch, output, blend, gpu_list, blender, worker_code, preset,
            cycles_samples, eevee_samples, eevee_raytracing, gpu_denoise):
    scratch = Path(scratch)
    worker = scratch / "worker.py"
    worker.write_text(worker_code)
    w, h, samples, threshold, taa = PRESETS[preset]
    for count in (cycles_samples, eevee_samples):
        if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= 4096:
            raise ValueError("Sample overrides must be integers from 0 through 4096.")
    job = Job(Path(output), scratch, blender, blend, worker, gpu_list, {})
    entries = blender_job(job, "inspect", timeout=90)
    scene = next((row for row in entries if row["event"] == "scene"), None)
    if not scene or (scene["first"], scene["last"], scene["fps"]) != (1, FRAME_COUNT, FPS):
        raise ValueError("Use the saved Blender project with frames 1–180 at 30 FPS.")
    if not (scene["camera"] and scene["armatures"] and scene["animated_armatures"] and scene["skinned_meshes"]):
        raise ValueError("The saved scene must contain a camera, an animated rig and armature-deformed geometry.")
    if tuple(scene["version"]) != tuple(map(int, VERSION.split("."))):
        raise RuntimeError("The Blender worker is running a different release.")
    dependencies = {}
    for filename in scene["external"]:
        path = Path(filename)
        if not path.is_file():
            raise FileNotFoundError(f"Missing linked asset {filename}. Upload a ZIP with its relative assets or use the packed Actions project.")
        dependencies[os.path.relpath(path, blend.parent)] = file_hash(path)
    job.settings = dict(blender=VERSION, scene=file_hash(blend), assets=dependencies, preset=preset,
                        dimensions=[w, h], fps=FPS, frames=FRAME_COUNT, revision=1)
    job.settings["cycles"] = dict(samples=cycles_samples or samples, noise_threshold=threshold,
                                  denoising_prefilter="FAST" if preset == "draft" else "ACCURATE",
                                  gpu_denoise=gpu_denoise)
    job.settings["eevee"] = dict(samples=eevee_samples or taa, raytracing=eevee_raytracing)
    print(f"{scene['animated_armatures']} animated armature(s), {scene['skinned_meshes']} skinned meshes · "
          f"{w} × {h} · {FRAME_COUNT} frames at {FPS} FPS.")
    return job


def engine_settings(job, engine):
    if engine not in ("cycles", "eevee"):
        raise ValueError("ENGINE must be cycles or eevee.")
    return {k: v for k, v in job.settings.items() if k not in ("cycles", "eevee")} | {
        "engine": engine, **job.settings[engine]
    }


def profile_for(job, engine):
    settings = engine_settings(job, engine)
    digest = sha256(json_text(settings).encode()).hexdigest()[:16]
    profile = job.folder / f"{settings['preset']}-{engine}-{digest}"
    manifest = profile / "profile.json"
    if manifest.is_file():
        if json.loads(manifest.read_text()) != settings:
            raise RuntimeError(f"Checkpoint settings mismatch in {profile}.")
    else:
        publish(manifest, text=json_text(settings))
    return profile


def checked_frames(profile, dimensions):
    directory = profile / "frames"
    return [frame for frame in range(1, FRAME_COUNT + 1)
            if png_size(frame_file(directory, frame)) == tuple(dimensions)]


def measure(job, backend, directory):
    engine = "eevee" if backend == "eevee" else "cycles"
    events = blender_job(job, "render", backend, engine_settings(job, engine),
                         BENCH_FRAMES, directory)
    device = next(event["names"] for event in events if event["event"] == "device")
    return {"backend": backend, "device": device, "source": "this runtime",
            "frames": {str(row["frame"]): round(row["seconds"], 3)
                       for row in events if row["event"] == "frame"}}


def archived_cpu(job):
    path = job.blend.parent
    images = path / "preview-frames"
    timings = path / "bench-timings.json"
    settings = job.settings
    if (not timings.is_file() or settings["cycles"]["samples"] != PRESETS[settings["preset"]][2]
            or any(png_size(frame_file(images, frame)) != tuple(settings["dimensions"])
                   for frame in BENCH_FRAMES)):
        return None
    frames = {str(row["frame"]): row["seconds"] for row in json.loads(timings.read_text())}
    if not all(str(frame) in frames for frame in BENCH_FRAMES):
        return None
    return {"backend": "archived-cpu", "device": ["GitHub Actions CPU"], "source": "uploaded artifact",
            "frames": {str(frame): frames[str(frame)] for frame in BENCH_FRAMES}}, images


def visual_comparison(images, primary):
    from PIL import Image, ImageChops, ImageDraw
    from IPython.display import display

    width, height = 188, 334
    keys = list(images)
    for frame in BENCH_FRAMES:
        columns = []
        for key in keys:
            with Image.open(frame_file(images[key], frame)) as src:
                columns.append(src.convert("RGB"))
        sheet = Image.new("RGB", (width * len(keys), height + 47), "#202432")
        draw = ImageDraw.Draw(sheet)
        reference = columns[keys.index(primary)]
        draw.text((10, 8), f"Frame {frame:03d} · {POSES[frame]}", fill="white")
        for i, (key, image) in enumerate(zip(keys, columns)):
            x = i * width
            sheet.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, 25))
            difference = ImageChops.difference(reference, image).histogram()
            error = sum((i % 256) * count for i, count in enumerate(difference)) / (image.width * image.height * 3)
            label = key.upper() if key == primary else f"{key.upper()}  |  RGB delta {error:.1f}/255"
            draw.text((x + 8, height + 29), label, fill="white")
        display(sheet)


def benchmark(job, gpu_backend, compare_eevee, compare_both, compare_cpu, show_images=True):
    if gpu_backend not in ("auto", "optix", "cuda"):
        raise ValueError("GPU_BACKEND must be auto, optix or cuda.")
    backends = ("optix", "cuda") if gpu_backend == "auto" or compare_both else (gpu_backend,)
    results, images, issues = {}, {}, {}
    # Keep each benchmark together with its settings and measurements; a new session
    # has its own GPU comparison and can still reuse the committed animation frames.
    location = job.folder / "benchmarks" / f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:6]}"
    for backend in backends:
        directory = location / backend
        try:
            results[backend] = measure(job, backend, directory)
            images[backend] = directory
            if not compare_both:
                break
        except RuntimeError as error:
            issues[backend] = str(error)
            print(f"{backend.upper()} benchmark unavailable. {error}", flush=True)
    measured = [key for key in backends if key in results]
    if not measured:
        publish(location / "benchmark.json", text=json_text({"failed": issues, "gpus": job.gpus}))
        raise RuntimeError("Cycles GPU could not render the three test frames. Try the other GPU backend or a fresh GPU session.")
    selected = (gpu_backend if gpu_backend in measured else
                min(measured, key=lambda key: statistics.mean(list(results[key]["frames"].values())[1:])))

    if compare_eevee:
        directory = location / "eevee"
        try:
            blender_job(job, "probe", "eevee", engine_settings(job, "eevee"), BENCH_FRAMES[:1], timeout=105)
            results["eevee"] = measure(job, "eevee", directory)
            images["eevee"] = directory
        except RuntimeError as error:
            issues["eevee"] = str(error)
            print(f"Eevee GPU comparison unavailable on this session. {error}", flush=True)
    if compare_cpu:
        directory = location / "cpu"
        try:
            results["cpu"] = measure(job, "cpu", directory)
            images["cpu"] = directory
        except RuntimeError as error:
            issues["cpu"] = str(error)
            print(f"CPU reference benchmark unavailable. {error}", flush=True)
    else:
        archived = archived_cpu(job)
        if archived:
            results["archived-cpu"], images["archived-cpu"] = archived

    for result in results.values():
        times = list(result["frames"].values())
        result["mean_seconds"] = round(statistics.mean(times), 3)
        result["warm_mean_seconds"] = round(statistics.mean(times[1:]), 3)
        result["speed_vs_selected_cycles"] = round(
            statistics.mean(results[selected]["frames"].values()) / statistics.mean(times), 3)
    report = {"settings": job.settings, "gpus": job.gpus, "selected_cycles": selected,
              "results": results, "skipped": issues}
    publish(location / "benchmark.json", text=json_text(report))

    heading = "Backend          F029 (s)  F124 (s)  F174 (s)  Mean (s)  Warm (s)  vs Cycles"
    print(f"\n{heading}\n{'-' * len(heading)}")
    for name, result in results.items():
        times = [result["frames"][str(frame)] for frame in BENCH_FRAMES]
        print(f"{name:<16} {times[0]:>7.2f}   {times[1]:>7.2f}   {times[2]:>7.2f}   "
              f"{result['mean_seconds']:>7.2f}   {result['warm_mean_seconds']:>7.2f}   "
              f"{result['speed_vs_selected_cycles']:>6.2f}×")
    print(f"Selected Cycles backend · {selected.upper()}. 1.00× is its mean speed.")
    if "archived-cpu" in results:
        print("Archived CPU timings are from a separate runner at the same dimensions and sample preset.")
    print(f"Full-resolution benchmark PNGs and timings · {location}")
    if show_images:
        visual_comparison(images, selected)
    return report, images, location


def restore_checkpoint(job, profile, source):
    if not source:
        return
    path = Path(source).expanduser()
    if path.is_dir():
        roots = sorted({manifest.parent for manifest in path.rglob("profile.json")})
    else:
        root = Path(tempfile.mkdtemp(prefix="checkpoint-", dir=job.scratch))
        safe_unzip(path, root)
        roots = sorted({manifest.parent for manifest in root.rglob("profile.json")})
    target = json.loads((profile / "profile.json").read_text())
    matching = [root for root in roots if json.loads((root / "profile.json").read_text()) == target]
    if not matching:
        raise ValueError("The checkpoint contains no matching project, engine, resolution and sample settings.")
    directory = profile / "frames"
    saved = set(checked_frames(profile, target["dimensions"]))
    count = 0
    for root in matching:
        for frame in range(1, FRAME_COUNT + 1):
            source = frame_file(root / "frames", frame)
            if frame not in saved and png_size(source) == tuple(target["dimensions"]):
                publish(frame_file(directory, frame), source=source)
                saved.add(frame)
                count += 1
    print(f"Restored {count} frames. {len(saved)} of {FRAME_COUNT} are ready.")


def render_chunk(job, bench, engine, first=1, last=180, limit=45, resume_from=""):
    report, images, location = bench
    if report["settings"] != job.settings:
        raise ValueError("Run the benchmark with the current settings before rendering chunks.")
    if not 1 <= first <= last <= FRAME_COUNT or not 1 <= limit <= FRAME_COUNT:
        raise ValueError("Use a range inside 1–180 and a chunk size between 1 and 180.")
    if engine not in ("cycles", "eevee"):
        raise ValueError("Choose cycles or eevee.")
    backend = report["selected_cycles"] if engine == "cycles" else "eevee"
    if backend not in images:
        raise RuntimeError(f"The {engine} GPU benchmark did not succeed on this runtime.")
    profile = profile_for(job, engine)
    restore_checkpoint(job, profile, resume_from)
    directory = profile / "frames"
    settings = engine_settings(job, engine)
    saved = set(checked_frames(profile, settings["dimensions"]))
    for frame in BENCH_FRAMES:
        if first <= frame <= last and frame not in saved:
            publish(frame_file(directory, frame), source=frame_file(images[backend], frame))
            saved.add(frame)
    todo = [frame for frame in range(first, last + 1) if frame not in saved][:limit]
    print(f"{len(saved)}/{FRAME_COUNT} ready. Rendering {len(todo)} new frames in range {first}–{last}.")
    if todo:
        try:
            blender_job(job, "render", backend, settings, todo, directory)
        except RuntimeError:
            n = len(checked_frames(profile, settings["dimensions"]))
            print(f"{n}/{FRAME_COUNT} frames are saved. Resume this chunk when a GPU is available.")
            raise
    n = len(checked_frames(profile, settings["dimensions"]))
    print(f"{n}/{FRAME_COUNT} ready · {profile}")
    if n != FRAME_COUNT:
        print("Run this cell again for the next chunk, or export a checkpoint before exiting.")
    publish(profile / "benchmark.json", source=location / "benchmark.json")
    return profile


def checkpoint(profile, dimensions, scratch):
    ready = checked_frames(profile, dimensions)
    if not ready:
        raise ValueError("Render at least one frame before exporting a checkpoint.")
    path = profile.parent / f"lindon-checkpoint-{profile.name}.zip"
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        local = Path(directory) / path.name
        with ZipFile(local, "w", compression=ZIP_STORED, allowZip64=True) as archive:
            archive.write(profile / "profile.json", "profile.json")
            for frame in ready:
                file = frame_file(profile / "frames", frame)
                archive.write(file, f"frames/{file.name}")
        publish(path, source=local)
    print(f"Checkpoint · {len(ready)}/{FRAME_COUNT} frames · {path}")
    return path


def assemble_video(profile, dimensions, scratch):
    ready = set(checked_frames(profile, dimensions))
    missing = [frame for frame in range(1, FRAME_COUNT + 1) if frame not in ready]
    if missing:
        print(f"Video pending · {len(ready)}/{FRAME_COUNT} ready. First missing frames: {missing[:12]}.")
        return None
    path = profile / "blender-animation-test.mp4"
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        video = Path(directory) / path.name
        try:
            run("ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror", "-y",
                "-framerate", FPS, "-start_number", 1, "-i", profile / "frames/frame_%04d.png",
                "-frames:v", FRAME_COUNT, "-an", "-c:v", "libx264", "-preset", "medium",
                "-crf", 17, "-pix_fmt", "yuv420p", "-movflags", "+faststart", video)
        except subprocess.CalledProcessError:
            from PIL import Image
            rejected = profile / "rejected-pngs"
            invalid = []
            for frame in sorted(ready):
                png = frame_file(profile / "frames", frame)
                try:
                    with Image.open(png) as image:
                        image.verify()
                except (OSError, SyntaxError, ValueError):
                    rejected.mkdir(exist_ok=True)
                    png.replace(rejected / f"{uuid4().hex[:6]}-{png.name}")
                    invalid.append(frame)
            if invalid:
                print(f"Moved unreadable frames {invalid} to {rejected}. Re-run the render cell.")
                return None
            raise
        result = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                     "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_read_frames,duration",
                     "-of", "json", video, capture_output=True, text=True)
        meta = json.loads(result.stdout)["streams"][0]
        if ((meta["width"], meta["height"]) != tuple(dimensions) or
                meta["r_frame_rate"] != "30/1" or meta["avg_frame_rate"] != "30/1" or
                int(meta["nb_read_frames"]) != FRAME_COUNT or
                not math.isclose(float(meta["duration"]), 6, abs_tol=1e-6)):
            raise RuntimeError(f"Unexpected encoded video metadata: {meta}")
        publish(path, source=video)
    publish(profile / "validation.json", text=json_text(
        {"video": meta, "png_frames": len(ready), "settings": json.loads((profile / "profile.json").read_text())}))
    print(f"Verified 180 frames at 30 FPS · {path}")
    return path
