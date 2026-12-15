"""Render independent shot chunks, recover failed chunks, then mux and validate."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess

from PIL import __version__ as pillow_version

from src.audio import score, voices
from src.environments import assets
from src.scenes.film import Film, SCALE, TIMELINE
from src.subtitles import captions
from scripts.validate import validate

ROOT = assets.ROOT
OUTPUT = ROOT / "output"
MODES = {"preview": (540, 960, 23), "final": (1080, 1920, 17)}


def check_timeline():
    end = 0
    ids = set()
    for shot in TIMELINE["shots"]:
        if shot["start"] != end or shot["end"] - end < 2 or shot["id"] in ids:
            raise ValueError(f"Gap, overlap, short shot, or duplicate ID at {shot['id']}")
        end = shot["end"]
        ids.add(shot["id"])
    if end != 2700 or end != TIMELINE["frames"] or TIMELINE["fps"] != 30:
        raise ValueError("The timeline must cover all 2700 frames at 30 FPS")


def command(args, **options):
    return subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args],
                          check=True, **options)


def count_frames(video):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=nb_frames", "-of", "default=noprint_wrappers=1:nokey=1", str(video),
    ])
    return int(result)


def chunk_signature(shot, mode, cue_list, assets_hash):
    digest = hashlib.sha256(repr((shot, mode, cue_list, assets_hash, pillow_version)).encode())
    for name in ("scripts/render.py", "src/scenes/film.py", "src/characters/animation.py",
                 "src/effects/motion.py", "src/subtitles/captions.py", "src/environments/assets.py"):
        digest.update((ROOT / name).read_bytes())
    return digest.hexdigest()


def render_chunk(shot, stage, mode, cue_list, assets_hash, threads):
    width, height, crf = MODES[mode]
    target = stage / f'{shot["id"]}.mp4'
    manifest = target.with_suffix(".json")
    signature = chunk_signature(shot, mode, cue_list, assets_hash)
    if target.exists() and manifest.exists():
        try:
            saved = json.loads(manifest.read_text(encoding="utf-8"))
            if saved["signature"] == signature and count_frames(target) == shot["end"] - shot["start"]:
                return target, saved["hashes"]
        except (ValueError, KeyError, subprocess.CalledProcessError):
            pass
    film = Film([shot], cue_list)
    partial = target.with_name(target.stem + ".partial.mp4")
    args = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{SCALE[0]}x{SCALE[1]}",
        "-framerate", "30", "-i", "pipe:0", "-an",
        "-filter_threads", "1", "-vf",
        f"scale={width}:{height}:flags=bicubic:out_color_matrix=bt709,setsar=1,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-threads", str(threads),
        "-profile:v", "high", "-bf", "0", "-r", "30", "-fps_mode", "cfr",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-video_track_timescale", "30000", str(partial),
    ]
    for attempt in range(3):
        hashes = []
        try:
            with subprocess.Popen(args, stdin=subprocess.PIPE) as ffmpeg:
                try:
                    for frame_index in range(shot["start"], shot["end"]):
                        frame = film.frame(shot, frame_index).tobytes()
                        hashes.append(hashlib.sha256(frame).hexdigest())
                        ffmpeg.stdin.write(frame)
                finally:
                    ffmpeg.stdin.close()
                if ffmpeg.wait() != 0:
                    raise RuntimeError(f'x264 failed for {shot["id"]}')
            if count_frames(partial) != len(hashes) or len(set(hashes)) != len(hashes):
                raise ValueError(f"Frame coverage or uniqueness check failed for {shot['id']}")
            partial.replace(target)
            manifest.write_text(json.dumps({"signature": signature, "hashes": hashes}), encoding="utf-8")
            return target, hashes
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError):
            if attempt == 2:
                raise
    raise AssertionError("Unreachable render retry state")


def mux(stage, target, chunks):
    concat = stage / "inputs.ffconcat"
    concat.write_text("ffconcat version 1.0\n" + "".join(
        f"file '{chunk.name}'\n" for chunk in chunks), encoding="utf-8")
    partial = target.with_name(f"{target.stem}.partial.mp4")
    command(["-f", "concat", "-safe", "1", "-i", str(concat), "-i", str(ROOT / ".build/master.wav"),
             "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-video_track_timescale", "30000", "-movflags", "+faststart",
             "-metadata", f"title={TIMELINE['title']}", str(partial)])
    return partial


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=MODES, default="preview")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 2))
    parser.add_argument("--still", type=int, metavar="FRAME", help="Export one frame as a PNG")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    check_timeline()
    actions = TIMELINE["shots"]
    OUTPUT.mkdir(exist_ok=True)
    assets.prepare()
    voices.prepare()
    cue_list = captions.read_captions()
    if args.still is not None:
        shot = next((item for item in actions if item["start"] <= args.still < item["end"]), None)
        if shot is None:
            parser.error("--still must be in [0, 2699]")
        Film([shot], cue_list).frame(shot, args.still).save(OUTPUT / f"frame-{args.still:04d}.png")
        return
    stage = ROOT / ".build" / args.mode
    stage.mkdir(parents=True, exist_ok=True)
    provenance = (assets.ASSETS / "provenance.json").read_text(encoding="utf-8")
    assets_hash = hashlib.sha256(provenance.encode()).hexdigest()
    suffix = "" if args.mode == "final" else "-preview"
    target = OUTPUT / (TIMELINE["slug"] + suffix + ".mp4")
    captions.write(cue_list, target)
    print("Composing and mixing audio", flush=True)
    score.score()
    score.foley()
    score.mix()
    chunks = [None] * len(actions)
    seen = set()
    print(f"Rendering {len(actions)} shots in {args.mode} mode", flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        queue = {pool.submit(render_chunk, shot, stage, args.mode, cue_list, assets_hash, 2): index
                 for index, shot in enumerate(actions)}
        for ready in as_completed(queue):
            index = queue[ready]
            path, hashes = ready.result()
            chunks[index] = path
            if seen.intersection(hashes):
                raise ValueError(f"Duplicate raw frame across shot boundary at {path.name}")
            seen.update(hashes)
            print(f"  {path.stem} / {len(hashes)} frames", flush=True)
    if len(seen) != TIMELINE["frames"]:
        raise ValueError("Frame hash coverage is incomplete")
    partial = mux(stage, target, chunks)
    report = validate(partial, MODES[args.mode][:2])
    report.update({"filename": target.name, "raw_unique_frames": len(seen), "shots": len(actions)})
    target.with_suffix(".validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    partial.replace(target)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
