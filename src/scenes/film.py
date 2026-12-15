"""Preloaded deterministic frame compositor, independent of playback time."""
import json
import math
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from src.characters.animation import blink, ease, reaching_arm, segment_walk
from src.effects.motion import screen_layer, warp
from src.environments.assets import PLATES, ROOT
from src.subtitles.captions import caption_sprite, font

TIMELINE = json.loads((ROOT / "src/scenes/timeline.json").read_text(encoding="utf-8"))
SCALE = (576, 1024)
FOCUS = {"steps": (0.50, 0.60), "hall": (0.50, 0.59), "emblems": (0.51, 0.47),
         "entryplate": (0.50, 0.54), "finishhero": (0.47, 0.53), "valley": (0.55, 0.49)}


def title_sprite(width):
    from PIL import ImageDraw

    canvas = Image.new("RGBA", (width, round(width * 0.28)))
    draw = ImageDraw.Draw(canvas)
    face = font("DejaVuSerif.ttf", round(width * 0.084))
    letters = "UNSOULED"
    tracking = width * 0.014
    advance = [face.getlength(char) + tracking for char in letters]
    cursor = (width - sum(advance) + tracking) / 2
    for char, length in zip(letters, advance):
        draw.text((cursor, canvas.height * 0.38 + 2), char, font=face, anchor="ls",
                  fill=(20, 14, 11, 212), stroke_width=1)
        draw.text((cursor, canvas.height * 0.38), char, font=face, anchor="ls",
                  fill=(250, 225, 176, 255))
        cursor += length
    return canvas


class Film:
    def __init__(self, shots, captions):
        self.plates = {}
        for shot in shots:
            name = shot["plate"]
            if name in self.plates:
                continue
            with Image.open(PLATES / f"{name}.jpg") as raw:
                source = raw.convert("RGB")
                if name == "touch":
                    source = ImageOps.mirror(source)
                self.plates[name] = (source.resize(SCALE, Image.Resampling.LANCZOS) if name == "emblems"
                                     else ImageOps.fit(source, SCALE, Image.Resampling.LANCZOS,
                                                       centering=FOCUS.get(name, (0.5, 0.5))))
        self.atmosphere = {}
        for layer in ("dust", "fog", "shaft", "embers"):
            with Image.open(PLATES / f"{layer}.png") as source:
                self.atmosphere[layer] = ImageOps.fit(source.convert("RGB"), (680, 1190),
                                                      Image.Resampling.BICUBIC)
        self.poses = {}
        if any(shot["motion"] == "walk" for shot in shots):
            for pose in ("walk-a", "walk-b", "walk-pass"):
                with Image.open(PLATES / f"{pose}.png") as sprite:
                    self.poses[pose] = sprite.convert("RGBA")
        if any(shot["motion"] == "arm" for shot in shots):
            with Image.open(PLATES / "arm.png") as sprite:
                self.poses["arm"] = sprite.convert("RGBA")
        self.captions = [(cue["start"], cue["end"], caption_sprite(cue["text"], SCALE[0]))
                         for cue in captions]
        self.title = title_sprite(SCALE[0])

    def frame(self, shot, frame_index):
        fps = TIMELINE["fps"]
        local = (frame_index - shot["start"]) / fps
        second = frame_index / fps
        u = (frame_index - shot["start"]) / (shot["end"] - shot["start"] - 1)
        motion, name = shot["motion"], shot["plate"]
        base = self.plates[name]
        if motion not in {"walk", "arm"}:
            base = warp(base, shot, local, u)
        if motion == "walk":
            base = base.copy()
            sprite, origin = segment_walk(self.poses, second, u, base.size)
            shade = sprite.getchannel("A").resize((sprite.width, max(8, sprite.height // 17)))
            shade = shade.filter(ImageFilter.GaussianBlur(5)).point(lambda p: round(0.33 * p))
            base.paste((38, 26, 22), (origin[0] + 8, origin[1] + sprite.height - shade.height // 2,
                                    origin[0] + 8 + shade.width, origin[1] + sprite.height + shade.height - shade.height // 2),
                       shade)
            base.paste(sprite, origin, sprite)
        if motion == "arm":
            base = base.copy()
            sprite, origin = reaching_arm(self.poses["arm"], u, base.size)
            base.paste(sprite, origin, sprite)
        if motion in {"face", "ending"}:
            base = blink(base, name, local, u)
        if motion == "crowd":
            base = screen_layer(base, self.atmosphere["shaft"], u, 0.18, (-0.05, 0.039))
        if motion == "mist":
            base = screen_layer(base, self.atmosphere["fog"], u, 0.30, (0.14, -0.045))
        elif motion in {"crowd", "light", "walk", "leave", "ending"}:
            level = 0.20 + 0.048 * math.sin(1.35 * local + 0.31)
            base = screen_layer(base, self.atmosphere["dust"], u, level, (-0.12, 0.082))
        elif motion in {"enforcer", "striker", "ruler", "forger"}:
            flare = 0.12 * ease((local - 0.30) / 0.75) * (0.82 + 0.18 * math.sin(3.3 * local))
            base = screen_layer(base, self.atmosphere["embers"], u, flare, (0.077, -0.14))
        dx, dy, zoom = shot["move"]
        amount = (0.038 if name == "emblems" else 0.065) + zoom * ease(u) + shot.get("crop", 0)
        scale = 1 / (1 + amount)
        width, height = SCALE
        travel = 0.82 * (u - 0.5) + 0.18 * (ease(u) - 0.5)
        x = (width - width * scale) / 2 + width * dx * travel
        y = (height - height * scale) / 2 + height * dy * travel
        base = base.transform(SCALE, Image.Transform.AFFINE, (scale, 0, x, 0, scale, y),
                              Image.Resampling.BILINEAR)
        if shot["id"] == "01-valley" and second < 0.65:
            base = Image.blend(Image.new("RGB", SCALE, (12, 15, 22)), base, ease(second / 0.65))
        if shot["id"] == "25-threshold":
            if second > 87.48:
                alpha = self.title.getchannel("A")
                strength = ease((second - 87.48) / 1.02)
                base.paste(self.title, (0, round(height * 0.866)), alpha.point(lambda p: round(p * strength)))
        for start, end, caption in self.captions:
            if start <= second < end:
                base.paste(caption, (0, round(height * 0.779) - caption.height // 2), caption)
                break
        return base
