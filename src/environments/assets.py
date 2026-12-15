"""Import the original imagegen plates and extract editorial framing and alpha layers."""
from pathlib import Path
import hashlib
import json

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets/generated"
ATLASES = ASSETS / "atlases"
PLATES = ASSETS / "plates"
GROUPS = {
    "opening": ("valley", "gate", "hall", "emblems"),
    "trials": ("enforcer", "striker", "ruler", "forger"),
    "hope": ("hope", "hammer", "mother", "wish"),
    "approach": ("call", "steps", "procession", "reach"),
    "verdict": ("touch", "confusion", "elder", "tense"),
    "exit": ("hurt", "hands", "leaving", "threshold"),
    "atmosphere": ("dust", "fog", "shaft", "embers"),
    "layers": ("walk-a", "walk-b", "walk-pass", "arm"),
    "cast": ("cast-lindon", "cast-seisha", "cast-elder", "cast-family"),
}
SINGLE = ("entryplate", "finishhero", "quietbowl")


def plates():
    cache = {}
    for filename in (*GROUPS, *SINGLE):
        path = ATLASES / f"{filename}.png"
        if not path.exists():
            raise FileNotFoundError(f"Missing original imagegen artwork {path.relative_to(ROOT)}")
        cache[filename] = {
            "path": str(path.relative_to(ROOT)),
            "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest(),
        }
    return cache


def quadrants(image):
    width, height = image.size
    for index in range(4):
        x, y = index % 2, index // 2
        # A narrow overscan removes quadrant seam pixels before additional framing.
        yield image.crop((round(x * width / 2) + 7, round(y * height / 2) + 7,
                          round((x + 1) * width / 2) - 7, round((y + 1) * height / 2) - 7))


def key_magenta(image):
    red, green, blue = image.split()
    chroma = ImageChops.subtract(ImageChops.darker(red, blue), green)
    alpha = chroma.point(lambda x: max(0, min(255, round((115 - x) * 3.5))))
    cutout = image.convert("RGBA")
    cutout.putalpha(alpha)
    box = alpha.point(lambda value: 255 if value > 100 else 0).getbbox()
    if box is None:
        raise ValueError("Imagegen sprite has no foreground")
    return cutout.crop(box)


def prepare():
    PLATES.mkdir(parents=True, exist_ok=True)
    sources = plates()
    for filename, tiles in GROUPS.items():
        with Image.open(ATLASES / f"{filename}.png") as source:
            for name, tile in zip(tiles, quadrants(source.convert("RGB"))):
                if filename == "layers":
                    key_magenta(tile).save(PLATES / f"{name}.png")
                elif filename == "atmosphere":
                    tile.save(PLATES / f"{name}.png")
                else:
                    tile.save(PLATES / f"{name}.jpg", quality=96, subsampling=0)
    for name in SINGLE:
        with Image.open(ATLASES / f"{name}.png") as source:
            source.convert("RGB").save(PLATES / f"{name}.jpg", quality=96, subsampling=0)
    (ASSETS / "provenance.json").write_text(json.dumps({
        "provider": "ChatGPT built-in image_gen",
        "atlases": sources, "tiles": GROUPS, "single_plates": SINGLE,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare()
