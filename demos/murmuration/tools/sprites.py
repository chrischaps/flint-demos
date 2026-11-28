"""Murmuration's particle sprites, drawn from nothing but this file.

    python demos/murmuration/tools/sprites.py

writes three PNGs into demos/murmuration/particles/, beside the effects that
use them:

  leaves.png   a 4 x 1 sheet: four leaves (beech, maple, willow, birch), each
               white-veined on its own colour; `random_start_frame` picks one
  glint.png    a soft four-pointed star, white, for the sparkle on things
  bloom.png    a 4 x 4 flipbook: a flower of light opening and letting go,
               sixteen frames, played over each particle's life

Every pixel is computed, so the same file comes out every run.
"""

import math
import os
import sys

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "particles")


def grid(n):
    """Pixel centres in -1..1, as (x, y) arrays, y up."""
    c = (np.arange(n) + 0.5) / n * 2.0 - 1.0
    x, y = np.meshgrid(c, -c)
    return x, y


def smooth(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rgba(r, g, b, a):
    img = np.stack([r, g, b, a], axis=-1)
    return Image.fromarray((np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGBA")


# --- leaves -------------------------------------------------------------

def leaf(n, kind, colour):
    x, y = grid(n)
    # Turn the leaf a little off vertical so the sheet doesn't look stamped
    a = math.radians({"beech": 12, "maple": -6, "willow": 28, "birch": -18}[kind])
    u = x * math.cos(a) - y * math.sin(a)
    v = x * math.sin(a) + y * math.cos(a)
    if kind == "maple":
        # Five lobes round a centre
        r = np.hypot(u, v + 0.15)
        th = np.arctan2(u, v + 0.15)
        edge = 0.58 + 0.24 * np.cos(5.0 * th) ** 2 - 0.12 * (th > 2.4) - 0.12 * (th < -2.4)
        body = smooth(0.02, -0.02, r - edge)
    else:
        # An almond: wide in the middle, a point at each end
        w = {"beech": 0.46, "willow": 0.2, "birch": 0.5}[kind]
        length = {"beech": 0.86, "willow": 0.94, "birch": 0.72}[kind]
        half = w * np.sqrt(np.clip(1.0 - (v / length) ** 2, 0.0, 1.0)) * (1.0 - 0.25 * v)
        if kind == "birch":
            half = half * (1.0 + 0.06 * np.sin(v * 40.0))   # a toothed edge
        body = smooth(0.02, -0.02, np.abs(u) - half) * (np.abs(v) < length)
    # A stalk below the leaf
    stalk = smooth(0.025, 0.0, np.abs(u)) * ((v < -0.6) & (v > -0.98))
    # Veins: the midrib and a few side veins, paler than the leaf
    mid = smooth(0.03, 0.0, np.abs(u))
    side = smooth(0.035, 0.0, np.abs(np.sin((v - np.abs(u) * 0.9) * 9.0)) * 0.12) * (np.abs(u) > 0.04)
    vein = np.clip(mid + 0.5 * side, 0.0, 1.0) * body
    shade = 0.82 + 0.18 * (u + v) * 0.5
    c = np.array(colour)
    r = (c[0] * shade) * (1 - vein) + 0.95 * vein
    g = (c[1] * shade) * (1 - vein) + 0.9 * vein
    b = (c[2] * shade) * (1 - vein) + 0.7 * vein
    a = np.clip(body + stalk, 0.0, 1.0)
    r = np.where(stalk > body, c[0] * 0.6, r)
    g = np.where(stalk > body, c[1] * 0.5, g)
    b = np.where(stalk > body, c[2] * 0.4, b)
    return rgba(r, g, b, a)


def leaves():
    n = 128
    kinds = [("beech", (0.86, 0.42, 0.12)), ("maple", (0.82, 0.16, 0.08)),
             ("willow", (0.78, 0.66, 0.18)), ("birch", (0.94, 0.72, 0.20))]
    sheet = Image.new("RGBA", (n * 4, n), (0, 0, 0, 0))
    for i, (k, c) in enumerate(kinds):
        sheet.paste(leaf(n, k, c), (i * n, 0))
    return sheet


# --- glint --------------------------------------------------------------

def glint():
    n = 128
    x, y = grid(n)
    r = np.hypot(x, y)
    core = np.exp(-(r / 0.12) ** 2)
    rays = np.exp(-(np.abs(x) / 0.025)) * np.exp(-np.abs(y) * 2.6) \
         + np.exp(-(np.abs(y) / 0.025)) * np.exp(-np.abs(x) * 2.6)
    diag = (np.exp(-(np.abs(x - y) / 0.03)) + np.exp(-(np.abs(x + y) / 0.03))) * np.exp(-r * 5.0) * 0.45
    halo = np.exp(-(r / 0.45) ** 2) * 0.25
    a = np.clip(core + rays + diag + halo, 0.0, 1.0) * smooth(1.0, 0.85, r)
    one = np.ones_like(a)
    return rgba(one, one, one, a)


# --- bloom flipbook -----------------------------------------------------

def bloom_frame(n, k):
    """k in 0..1: a bud, six petals opening, then the light letting go."""
    x, y = grid(n)
    r = np.hypot(x, y)
    th = np.arctan2(y, x) + k * 0.9
    open_ = smooth(0.0, 0.55, k)
    fade = 1.0 - smooth(0.6, 1.0, k)
    petal_r = 0.18 + 0.62 * open_
    petals = 0.55 + 0.45 * np.cos(6.0 * th)
    edge = petal_r * (0.55 + 0.45 * petals ** (1.0 + 2.0 * open_))
    body = smooth(0.06, -0.04, r - edge)
    inner = np.exp(-(r / (0.12 + 0.1 * open_)) ** 2)
    rim = np.exp(-((r - edge) / 0.05) ** 2) * open_ * 0.6
    a = np.clip((body * (0.35 + 0.4 * (1.0 - r)) + inner + rim) * fade, 0.0, 1.0)
    # White at the heart, the petals tinted warm; the particle's colour multiplies it
    warm = np.clip(r / max(edge.max(), 1e-3), 0.0, 1.0)
    return rgba(np.ones_like(a), 1.0 - 0.18 * warm, 1.0 - 0.4 * warm, a)


def bloom():
    n = 96
    sheet = Image.new("RGBA", (n * 4, n * 4), (0, 0, 0, 0))
    for i in range(16):
        sheet.paste(bloom_frame(n, i / 15.0), ((i % 4) * n, (i // 4) * n))
    return sheet


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, img in [("leaves", leaves()), ("glint", glint()), ("bloom", bloom())]:
        path = os.path.join(OUT, f"{name}.png")
        img.save(path)
        print(f"{path}  {img.size[0]} x {img.size[1]}")


if __name__ == "__main__":
    sys.exit(main())
