"""Verify every frame timestamp, uniqueness, and the finished MP4 streams."""
from fractions import Fraction
import argparse
import json
from pathlib import Path
import subprocess


def probe(path, entries, *extra):
    return json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", *extra, "-show_entries", entries, "-of", "json", str(path)]
    ))


def validate(path, size=(1080, 1920)):
    data = probe(path, "stream:format=duration")
    video, audio = data["streams"]
    if video["codec_name"] != "h264" or audio["codec_name"] != "aac":
        raise ValueError("Expected one H.264 video stream followed by an AAC audio stream")
    if (video["width"], video["height"]) != tuple(size):
        raise ValueError("Wrong picture dimensions")
    if video["pix_fmt"] != "yuv420p" or video["sample_aspect_ratio"] != "1:1":
        raise ValueError("Expected square pixels and yuv420p")
    if any(video[key] != "30/1" for key in ("r_frame_rate", "avg_frame_rate")):
        raise ValueError("Expected 30 fps")
    for stream in (data["format"], video, audio):
        if Fraction(stream["duration"]) != 90:
            raise ValueError(f'Expected 90 seconds, got {stream["duration"]}')
    metadata = probe(path, "packet=pts,duration", "-select_streams", "v:0")["packets"]
    tick = Fraction(1, 30) / Fraction(video["time_base"])
    if len(metadata) != 2700 or int(video["nb_frames"]) != 2700:
        raise ValueError(f"Expected exactly 2700 video packets and frames, got {len(metadata)}")
    for index, packet in enumerate(metadata):
        if int(packet["pts"]) != index * tick or int(packet["duration"]) != tick:
            raise ValueError(f"Missing, duplicate, or irregular presentation timestamp at frame {index}")
    # Decode every frame at original size. This also checks for broken bitstream sections.
    hashes = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2", "-i", str(path), "-map", "0:v:0",
        "-fps_mode", "passthrough", "-threads", "1", "-f", "framemd5", "-",
    ], text=True)
    decoded = [line.rsplit(",", 1)[-1].strip() for line in hashes.splitlines() if not line.startswith("#")]
    if len(decoded) != 2700 or len(set(decoded)) != len(decoded):
        raise ValueError(f"Decoded {len(decoded)} frames, of which {len(set(decoded))} are unique")
    return {
        "resolution": f"{video['width']}x{video['height']}", "fps": 30,
        "constant_frame_rate": True, "duration_seconds": 90, "frames": len(decoded),
        "decoded_unique_frames": len(set(decoded)), "video_codec": video["codec_name"],
        "audio_codec": audio["codec_name"], "audio_sample_rate": int(audio["sample_rate"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    print(json.dumps(validate(args.path, (540, 960) if args.preview else (1080, 1920)), indent=2))
