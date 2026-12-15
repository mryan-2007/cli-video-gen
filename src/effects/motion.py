"""Animate image-generated surfaces in camera space using deterministic mesh sampling."""
from math import cos, exp, pi, sin, sqrt
from PIL import Image, ImageChops

from src.characters.animation import ease, falloff, portrait_field, PORTRAITS


def field(shot, x, y, local, u):
    motion, name = shot["motion"], shot["plate"]
    if name in PORTRAITS:
        dx, dy = portrait_field(name, x, y, local, u)
        if motion == "ending":
            dy += 0.009 * sin(local * 0.95 + x * 6.2) * falloff(x, y, 0.31, 0.72, 0.34, 0.25)
        return dx, dy
    if motion == "mist":
        fog = falloff(x, y, 0.45, 0.58, 0.75, 0.41)
        return 0.026 * (u - 0.5) * fog, 0.009 * sin(1.42 * local + x * 5) * fog
    if motion == "crowd":
        edge = (1 - min(1, abs(x - 0.50) * -2 + 0.93)) * 1.85
        audience = edge * falloff(x, y, 0.5, 0.74, 0.91, 0.20)
        return 0.006 * sin(2.8 * local + 9 * x) * audience, 0.008 * cos(1.7 * local + 14 * x) * audience
    if motion == "light":
        return 0.004 * sin(1.15 * local + 5 * x) * falloff(x, y, 0.33, 0.34, 0.31, 0.41), 0
    if motion in {"enforcer", "striker", "ruler", "forger"}:
        activation = ease((local - 0.20) / 1.46)
        liquid = falloff(x, y, 0.52, 0.51, 0.47, 0.31)
        fluid = sin(3.1 * local - 13 * y + 9 * x) * activation
        if motion == "enforcer":
            return liquid * (0.017 * fluid + 0.009 * activation), liquid * (0.018 * fluid + 0.032 * activation)
        if motion == "striker":
            return liquid * (-0.075 * activation + 0.014 * fluid), liquid * (0.021 * fluid - 0.010 * activation)
        if motion == "ruler":
            return liquid * (0.031 * fluid), liquid * (0.012 * fluid + 0.090 * activation)
        return liquid * (-0.014 * fluid + (0.50 - x) * 0.067 * activation), liquid * (0.011 * fluid)
    if motion == "reach":
        hand = falloff(x, y, 0.67, 0.41, 0.51, 0.32)
        approach = ease(u)
        return hand * (0.044 * approach), hand * (-0.071 * approach + 0.002 * sin(local * 7))
    if motion == "touch":
        # Displace the painted highlight and its reflections. No light or spell layer.
        center_x, center_y = 0.43, 0.61
        radial = sqrt(((x - center_x) * 1.2) ** 2 + ((y - center_y) * 3.6) ** 2)
        damping = exp(-0.88 * local - 3.6 * radial)
        ring = damping * sin(74 * radial - 15 * local) * falloff(x, y, center_x, center_y, 0.52, 0.14)
        touch = falloff(x, y, 0.67, 0.40, 0.40, 0.23) * (1 - ease(local * 2.95))
        return 0.012 * ring, 0.010 * ring + 0.026 * touch
    if motion == "steps":
        gait = sin(local * (pi / 0.69) + 0.55)
        legs = falloff(x, y, 0.53, 0.67, 0.46, 0.23)
        return legs * 0.021 * gait * sin(x * 12), legs * 0.033 * gait * cos(x * 9)
    if motion == "hands":
        together = 1 - ease(u)
        joint = falloff(x, y, 0.48, 0.57, 0.47, 0.29)
        return 0.025 * together * joint * cos(x * 6), 0.017 * together * joint * sin(x * 6)
    if motion == "leave":
        body = falloff(x, y, 0.50, 0.62, 0.38, 0.53)
        gait = local * pi / 0.67
        hems = falloff(x, y, 0.52, 0.78, 0.34, 0.25)
        return body * 0.013 * sin(gait) + hems * 0.013 * cos(gait + 14 * y), body * 0.007 * cos(2 * gait)
    return 0, 0


def warp(image, shot, local, u):
    width, height = image.size
    fine = shot["motion"] == "touch"
    columns, rows = (21, 38) if fine else (12, 22)
    xs = [round(width * i / columns) for i in range(columns + 1)]
    ys = [round(height * j / rows) for j in range(rows + 1)]
    nodes = []
    for cy in ys:
        row = []
        for cx in xs:
            x, y = cx / width, cy / height
            dx, dy = field(shot, x, y, local, u)
            vx = min(1, x * 18, (1 - x) * 18)
            vy = min(1, y * 18, (1 - y) * 18)
            row.append((cx + dx * width * vx, cy + dy * height * vy))
        nodes.append(row)
    grid = []
    for j in range(rows):
        for i in range(columns):
            source = nodes[j][i] + nodes[j + 1][i] + nodes[j + 1][i + 1] + nodes[j][i + 1]
            grid.append(((xs[i], ys[j], xs[i + 1], ys[j + 1]), source))
    return image.transform((width, height), Image.Transform.MESH, grid, Image.Resampling.BILINEAR)


def screen_layer(base, layer, u, strength, travel):
    """Drift a generated atmosphere plate and prevent hard texture boundaries."""
    width, height = base.size
    ox, oy = (layer.width - width) / 2, (layer.height - height) / 2
    x = ox - width * travel[0] * (u - 0.5)
    y = oy - height * travel[1] * (u - 0.5)
    floating = layer.transform(base.size, Image.Transform.AFFINE, (1, 0, x, 0, 1, y),
                               Image.Resampling.BILINEAR)
    return Image.blend(base, ImageChops.screen(base, floating), strength)
