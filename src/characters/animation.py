"""Localized portrait deformation and a keyed cutout walk cycle."""
import math

from PIL import Image


def ease(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


# (head pivot x, head pivot y, radius x, radius y, look-to-screen-right amplitude)
PORTRAITS = {
    "hope": (0.50, 0.36, 0.36, 0.34, 0.009),
    "mother": (0.48, 0.35, 0.31, 0.34, -0.012),
    "wish": (0.51, 0.35, 0.34, 0.33, -0.014),
    "call": (0.49, 0.33, 0.34, 0.34, 0.008),
    "confusion": (0.50, 0.41, 0.39, 0.37, 0.010),
    "elder": (0.51, 0.36, 0.36, 0.35, 0.007),
    "tense": (0.51, 0.32, 0.31, 0.31, -0.012),
    "hurt": (0.50, 0.39, 0.36, 0.36, -0.012),
    "finishhero": (0.45, 0.41, 0.40, 0.35, 0.011),
}
# Eye-line centers are measured on the framed plates.
EYES = {
    "hope": ((0.33, 0.347, 0.091, 0.030), (0.63, 0.345, 0.088, 0.030)),
    "mother": ((0.565, 0.176, 0.056, 0.025), (0.72, 0.182, 0.039, 0.022)),
    "wish": ((0.441, 0.224, 0.057, 0.025), (0.606, 0.219, 0.055, 0.024)),
    "call": ((0.509, 0.166, 0.062, 0.029), (0.71, 0.162, 0.055, 0.029)),
    "confusion": ((0.396, 0.451, 0.098, 0.036), (0.731, 0.482, 0.092, 0.033)),
    "elder": ((0.364, 0.211, 0.088, 0.029), (0.698, 0.208, 0.091, 0.030)),
    "tense": ((0.545, 0.25, 0.071, 0.028), (0.799, 0.229, 0.062, 0.026)),
    "hurt": ((0.454, 0.444, 0.081, 0.032), (0.698, 0.472, 0.077, 0.031)),
}


def falloff(x, y, cx, cy, rx, ry):
    return math.exp(-2.1 * (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))


def portrait_field(name, x, y, t, phase):
    cx, cy, rx, ry, turn = PORTRAITS[name]
    head = falloff(x, y, cx, cy, rx, ry)
    breath = math.sin(t * 1.72 + 0.4)
    settle = ease(phase * 1.45)
    shoulder = falloff(x, y, cx, 0.76, rx * 1.44, 0.29)
    dx = head * (turn * (settle - 0.36) + (y - cy) * 0.018 * breath)
    dy = head * (0.004 * breath + (x - cx) * turn * settle)
    dy += 0.0049 * shoulder * breath
    return dx, dy


def blink(image, name, t, phase):
    measurements = EYES.get(name)
    blink_time = {"hope": 1.25, "mother": 0.95, "wish": 0.45, "call": 1.55, "tense": 0.62}.get(name, 2.38)
    if name == "hurt":
        blink_time = 0.64
    closure = 1 - abs(t - blink_time) / 0.123
    if not measurements or closure <= 0:
        return image
    width, height = image.size
    for x, y, ow, oh in measurements:
        left, top = round((x - ow) * width), round((y - oh) * height)
        right, bottom = round((x + ow) * width), round((y + oh) * height)
        span = bottom - top
        if span < 8:
            continue
        move = round(span * 0.32 * ease(closure))
        if move < 1:
            continue
        patch = image.crop((left, top, right, bottom))
        third = span // 3
        warped = Image.new("RGB", patch.size)
        warped.paste(patch.crop((0, 0, patch.width, third)).resize((patch.width, third + move)), (0, 0))
        height_mid = max(1, span - 2 * (third + move))
        warped.paste(patch.crop((0, third, patch.width, span - third)).resize(
            (patch.width, height_mid), Image.Resampling.BILINEAR), (0, third + move))
        warped.paste(patch.crop((0, span - third, patch.width, span)).resize(
            (patch.width, third + move)), (0, span - third - move))
        mask = Image.new("L", patch.size)
        mask.putdata([round(255 * min(1, i / 5, (patch.width - 1 - i) / 5,
                                     j / 4, (span - 1 - j) / 4))
                      for j in range(span) for i in range(patch.width)])
        image.paste(warped, (left, top), mask)
    return image


def segment_walk(poses, absolute, u, canvas):
    """Feet strike on the foley beat. The pivot remains at the ground plane."""
    anchor = 55.63
    stride = (absolute - anchor) / 0.59
    index = math.floor(stride)
    swing = stride - index
    primary = poses["walk-a" if index % 2 == 0 else "walk-b"]
    secondary = poses["walk-b" if index % 2 == 0 else "walk-a"]
    if swing < 0.5:
        blend = ease((swing - 0.18) / 0.22)
        prior, after = primary, poses["walk-pass"]
    else:
        blend = ease((swing - 0.56) / 0.29)
        prior, after = poses["walk-pass"], secondary
    height = (0.54 - 0.20 * u + 0.009 * math.sin(swing * math.pi)) * canvas[1]
    def aligned(source):
        dimensions = (round(source.width / source.height * height), round(height))
        image = Image.new("RGBA", (round(height * 0.57), dimensions[1]))
        tile = source.resize(dimensions, Image.Resampling.BICUBIC)
        image.paste(tile, ((image.width - tile.width) // 2, 0))
        return image
    sprite = Image.blend(aligned(prior), aligned(after), blend)
    sway = (-1 if index % 2 else 1) * math.sin(math.pi * swing) * 1.1
    sprite = sprite.rotate(sway, Image.Resampling.BICUBIC, expand=True)
    x = (0.32 + 0.19 * u) * canvas[0] - sprite.width / 2
    ground = (0.95 - 0.23 * u) * canvas[1]
    return sprite, (round(x), round(ground - sprite.height))



def reaching_arm(layer, u, canvas):
    width, height = canvas
    reach = ease(u)
    arm_w = round(width * (0.71 + 0.025 * reach))
    sprite = layer.resize((arm_w, round(layer.height * arm_w / layer.width)), Image.Resampling.BICUBIC)
    sprite = sprite.rotate(8 - 14 * reach, Image.Resampling.BICUBIC, expand=True)
    return sprite, (round(width * (0.51 - 0.105 * reach)), round(height * (-0.15 + 0.205 * reach)))
