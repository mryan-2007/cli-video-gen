"""Write timed subtitle files and cache transparent caption overlays."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.environments.assets import ROOT

FONT_DIRS = (
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/data/data/com.termux/files/usr/share/fonts/TTF"),
    Path("/opt/homebrew/share/fonts"),
    Path("/usr/local/share/fonts"),
)


def font(name, size):
    for directory in FONT_DIRS:
        if (directory / name).exists():
            return ImageFont.truetype(str(directory / name), size)
    return ImageFont.truetype(name, size)


def read_captions():
    dialogue = json.loads((ROOT / ".build/dialogue.json").read_text(encoding="utf-8"))
    return [c for line in dialogue for c in line["captions"]]


def stamp(total, punctuation):
    hours, total = divmod(round(total * 1000), 3_600_000)
    minutes, total = divmod(total, 60_000)
    seconds, milliseconds = divmod(total, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}{punctuation}{milliseconds:03}"


def write(captions, base):
    srt, vtt = [], ["WEBVTT"]
    previous_end = 0
    for index, cue in enumerate(captions, 1):
        start, end, text = cue["start"], cue["end"], cue["text"]
        if not previous_end <= start < end <= 90 or len(text.splitlines()) > 2:
            raise ValueError(f"Invalid subtitle cue {index}: {cue}")
        previous_end = end
        srt.append(f'{index}\n{stamp(start, ",")} --> {stamp(end, ",")}\n{text}')
        vtt.append(f'{stamp(start, ".")} --> {stamp(end, ".")} line:77% align:center\n{text}')
    base.with_suffix(".srt").write_text("\n\n".join(srt) + "\n", encoding="utf-8")
    base.with_suffix(".vtt").write_text("\n\n".join(vtt) + "\n", encoding="utf-8")


def caption_sprite(text, width):
    size = round(width * 0.046)
    canvas = Image.new("RGBA", (width, round(size * 3.2)))
    draw = ImageDraw.Draw(canvas)
    while True:
        face = font("DejaVuSans-Bold.ttf", size)
        if max(face.getlength(line) for line in text.splitlines()) < width * 0.90:
            break
        size -= 1
    spacing = round(size * 0.21)
    stroke = max(1, round(width * 0.003))
    x, y = width / 2, canvas.height * 0.49
    draw.multiline_text((x, y + stroke), text, font=face, anchor="mm", align="center",
                        fill=(10, 9, 9, 235), stroke_width=stroke + 1,
                        stroke_fill=(10, 9, 9, 180), spacing=spacing)
    draw.multiline_text((x, y), text, font=face, anchor="mm", align="center",
                        fill=(255, 250, 240), stroke_width=stroke,
                        stroke_fill=(29, 21, 20, 228), spacing=spacing)
    return canvas
