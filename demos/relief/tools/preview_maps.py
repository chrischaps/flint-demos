"""Side-by-side preview of a baked terrain: height (shaded relief) and splat."""
import sys
import numpy as np
from PIL import Image

stem, out = sys.argv[1], sys.argv[2]
h = np.asarray(Image.open(stem + "_height.png")).astype(np.float32)
h /= h.max() if h.max() > 0 else 1
gy, gx = np.gradient(h * 60)
light = np.clip((-gx * 0.6 - gy * 0.6 + 1) / np.sqrt(1 + gx**2 + gy**2) * 0.8, 0, 1)
shade = (np.stack([h * 0.6 + light * 0.4] * 3, -1) * 255).astype(np.uint8)
s = np.asarray(Image.open(stem + "_splat.png").convert("RGBA")).astype(np.float32) / 255
pal = np.array([[90, 150, 60], [140, 100, 60], [130, 130, 135], [220, 200, 140]], np.float32)
w = s / np.maximum(s.sum(-1, keepdims=True), 1e-6)
splat = (w @ pal).astype(np.uint8)
im = Image.fromarray(np.concatenate([shade, splat], 1))
im.save(out)
print(out, im.size, "height min/mean/max", float(h.min()), float(h.mean()), float(h.max()))
