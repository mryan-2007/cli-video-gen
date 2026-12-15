"""Render the shot and verify its PNG sequence and constant-rate MP4."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
STILLS = (12, 29, 76, 124, 151, 174)
MODES = {"draft": (360, 640), "preview": (720, 1280), "final": (1080, 1920)}
FPS, FRAMES = 30, 180


def run(*command):
    subprocess.run([str(x) for x in command], check=True)


def probe(path):
    meta = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_read_frames,duration",
        "-of", "json", str(path)], text=True)
    return json.loads(meta)["streams"][0]


def check_frames(path, frames, dimensions, exact=False):
    files = {p.name for p in path.glob("frame_*.png")}
    expected = {f"frame_{i:04d}.png" for i in frames}
    if not expected.issubset(files) or (exact and expected != files):
        raise ValueError(f"Frame inventory mismatch in {path}. Missing {sorted(expected-files)}")
    for i in frames:
        png = path / f"frame_{i:04d}.png"
        with png.open("rb") as f:
            header = f.read(24)
            f.seek(-12, 2)
            end = f.read()
        if (len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                or struct.unpack(">II",header[16:]) != dimensions
                or end != b"\x00\x00\x00\x00IEND\xaeB\x60\x82"):
            raise ValueError(f"Invalid PNG or unexpected dimensions: {png}")


def blender_worker():
    import bpy

    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", choices=("bench", "sequence"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=FRAMES)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not 1 <= args.first <= args.last <= FRAMES:
        parser.error("The worker frame range must be inside frames 1–180")
    scene = bpy.context.scene
    directory = args.output / "frames"
    directory.mkdir(parents=True, exist_ok=True)
    selected = args.output / "preview-frames"
    selected.mkdir(exist_ok=True)
    work = STILLS if args.worker == "bench" else range(args.first, args.last + 1)
    timings = []
    for frame in work:
        filename = directory / f"frame_{frame:04d}.png"
        if args.worker == "sequence" and frame in STILLS:
            continue
        start = time.monotonic()
        scene.frame_set(frame)
        scene.render.filepath = str(filename)
        bpy.ops.render.render(write_still=True)
        elapsed = time.monotonic() - start
        timings.append({"frame": frame, "seconds": round(elapsed,3)})
        if frame in STILLS:
            shutil.copyfile(filename,selected/filename.name)
        print(f"Frame {frame:03d}: {elapsed:.2f} s",flush=True)
    with (args.output/f"{args.worker}-timings.json").open("w") as file:
        json.dump(timings,file,indent=2)


def diagnostic(output):
    from PIL import Image, ImageDraw, ImageFont

    motion = json.loads((output/"motion.json").read_text())
    width,height = 960,640
    font = ImageFont.load_default()
    path = output/"lindon-rig-diagnostic.mp4"
    temp = path.with_suffix(".partial.mp4")
    command = ["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo",
               "-pixel_format","rgb24","-video_size",f"{width}x{height}","-framerate",str(FPS),
               "-i","-","-an","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",
               "-movflags","+faststart",str(temp)]

    def projection(p,index):
        x,y,z=p
        if index==0:
            return 267+296*y, 549-330*z
        return 736+350*(.81*x+.59*y),549-330*z+55*(.59*x-.81*y)

    def color(name):
        if name.startswith("left"):
            return "#e0aa63"
        if name.startswith("right"):
            return "#59d5cb"
        return "#c9d2e5"

    with subprocess.Popen(command,stdin=subprocess.PIPE) as ffmpeg:
        for i,frame in enumerate(motion["frames"],1):
            im=Image.new("RGB",(width,height),"#111b2a")
            draw=ImageDraw.Draw(im)
            label=("APPROACH" if i<61 else "SETTLE" if i<91 else
                   "REACH" if i<151 else "CONTACT / REACTION")
            draw.text((29,21),"LINDON  /  ARMATURE PLAYBACK",fill="#f2f4f7",font=font)
            draw.text((585,21),f"{i:03d} / 180    {(i-1)/FPS:0.2f} s    {label}",fill="#f2f4f7",font=font)
            bx,by,bz,br=motion["bowl"]
            for view,title in enumerate(("RIGHT SIDE","FRONT THREE-QUARTER")):
                xmin=24+view*468
                draw.rounded_rectangle((xmin,65,xmin+444,576),radius=12,
                                       fill="#172536",outline="#34465b")
                draw.text((xmin+14,78),title,fill="#a9bdcf",font=font)
                for j in range(-4,4):
                    y=j*.24
                    draw.line([projection((-.3,y,0),view),projection((.3,y,0),view)],
                              fill="#394b61",width=1)
                draw.line([projection((0,-1.03,0),view),projection((0,.62,0),view)],
                          fill="#536a7f",width=1)
                circle=[projection((bx+br*math.cos(a*math.tau/48),
                                    by+br*math.sin(a*math.tau/48),bz),view) for a in range(49)]
                draw.line(circle,fill="#ab8354",width=2)
                for name,(a,b) in frame["bones"].items():
                    end=projection(b,view)
                    draw.line([projection(a,view),end],fill=color(name),width=3)
                    r=1 if any(f in name for f in ("Index","Little","Ring","Thumb","Middle")) else 3
                    draw.ellipse((end[0]-r,end[1]-r,end[0]+r,end[1]+r),fill=color(name))
                for name,p in frame["controls"].items():
                    x,y=projection(p,view)
                    draw.rectangle((x-5,y-5,x+5,y+5),outline="#faf1dc",width=1)
                for p in frame["tips"].values():
                    x,y=projection(p,view)
                    draw.ellipse((x-3,y-3,x+3,y+3),outline="#f7fbff",width=1)
            draw.text((29,600),"Teal   right side     Amber   left side     Squares   IK targets     White rings   fingertips",
                      fill="#dfe5ec",font=font)
            ffmpeg.stdin.write(im.tobytes())
        ffmpeg.stdin.close()
        if ffmpeg.wait():
            raise RuntimeError("FFmpeg could not encode the rig diagnostic")
    temp.replace(path)
    return path


def require_video(path,dimensions):
    entry=probe(path)
    if (entry["width"],entry["height"]) != dimensions or entry["r_frame_rate"] != "30/1" \
            or entry["avg_frame_rate"] != "30/1" or int(entry["nb_read_frames"]) != FRAMES \
            or abs(float(entry["duration"])-6)>1e-5:
        raise ValueError(f"Unexpected video metadata for {path}: {entry}")
    return entry


def assemble(output, mode):
    frames=output/"frames"
    bench=json.loads((output/"bench-timings.json").read_text())
    check_frames(frames,range(1,FRAMES+1),MODES[mode],exact=True)
    video=output/"blender-animation-test.mp4"
    temp=video.with_suffix(".partial.mp4")
    run("ffmpeg","-hide_banner","-loglevel","error","-xerror","-y","-framerate",FPS,
        "-start_number",1,"-i",frames/"frame_%04d.png","-frames:v",FRAMES,
        "-an","-c:v","libx264","-preset","medium","-crf","17","-pix_fmt","yuv420p",
        "-movflags","+faststart",temp)
    meta=require_video(temp,MODES[mode])
    temp.replace(video)
    report={"mode":mode,"verified_png_frames":FRAMES,"video":meta,"benchmark":bench,
            "motion":json.loads((output/"motion.json").read_text())["metrics"]}
    (output/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=MODES,default="draft")
    parser.add_argument("--output",type=Path,default=ROOT/"output")
    parser.add_argument("--blender",default=os.environ.get("BLENDER","blender"))
    parser.add_argument("--threads",type=int,default=0)
    parser.add_argument("--asset",type=Path,default=ROOT/"assets/cache/fumiriya.vrm")
    operation=parser.add_mutually_exclusive_group()
    operation.add_argument("--benchmark-only",action="store_true")
    operation.add_argument("--assemble-only",action="store_true",
                           help="Validate and encode the existing numbered PNGs")
    args=parser.parse_args()
    if args.threads < 0:
        parser.error("--threads must be nonnegative")
    output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    if args.assemble_only:
        assemble(output,args.mode)
        return
    frames=output/"frames"
    frames.mkdir(exist_ok=True)
    for previous in frames.glob("frame_[0-9][0-9][0-9][0-9].png"):
        previous.unlink()
    blend=output/"lindon-ceremony.blend"
    run(args.blender,"-b","--factory-startup","--python-exit-code","97","-P",ROOT/"scripts/build_scene.py",
        "--","--mode",args.mode,"--output",output,"--asset",args.asset.resolve(),"--threads",args.threads)

    def render(kind):
        run(args.blender,"-b",blend,"--python-exit-code","98","-P",Path(__file__).resolve(),
            "--","--worker",kind,"--output",output)

    render("bench")
    check_frames(frames,STILLS,MODES[args.mode])
    bench=json.loads((output/"bench-timings.json").read_text())
    average = sum(row["seconds"] for row in bench)/len(bench)
    print(f"Representative frames averaged {average:.2f} s; estimated remaining CPU render "
          f"time {average*(FRAMES-len(STILLS))/60:.1f} min on this runner.",flush=True)
    rig_preview=diagnostic(output)
    require_video(rig_preview,(960,640))
    if args.benchmark_only:
        return
    render("sequence")
    assemble(output,args.mode)


if __name__ == "__main__":
    if "--worker" in sys.argv:
        blender_worker()
    else:
        main()
