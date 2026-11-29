"""Every station of Cascade at T seconds in, on one sheet.

    python demos/cascade/tools/stations.py [T] [WIDTH] [STATIONS]

Each station is its own headless `flint playtest --render` run (physics
steps there, where `flint render` steps none), picked by an expression
timeline ({"station": N, "cut": true}, Flint#1776), so the frame is the same
every run and no window opens. Writes renders/cascade/stations_<T>.png and
each frame beside it. STATIONS is a comma list of station numbers (all
thirteen by default); CAPTIONS=0 leaves the words off.
"""

import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
FLINT = os.environ.get("FLINT", os.path.join(ROOT, "engine", "target", "release", "flint"))
T = float(sys.argv[1]) if len(sys.argv) > 1 else 9.0
WIDTH = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
PICK = [int(s) for s in sys.argv[3].split(",")] if len(sys.argv) > 3 else list(range(1, 14))
OUT = os.path.join(ROOT, "renders", "cascade")
os.makedirs(OUT, exist_ok=True)

frames = []
with tempfile.TemporaryDirectory() as tmp:
    for n in PICK:
        tl = os.path.join(tmp, f"{n}.json")
        with open(tl, "w") as fh:
            json.dump({"events": [{"t": 0, "station": n, "cut": True, "captions": os.environ.get("CAPTIONS", "1") == "1"}]}, fh)
        png = os.path.join(OUT, f"station_{n:02d}_t{T:g}.png")
        subprocess.run([FLINT, "playtest", "demos/cascade/cascade.scene.toml", "--render", "--frame-step", "0.0333333",
                        "--expression-timeline", tl, "--width", str(WIDTH), "--height", str(WIDTH * 9 // 16),
                        "--screenshot", png, "--screenshot-at", f"{T}", "--exit-after", f"{T + 0.1}"],
                        cwd=ROOT, check=True, capture_output=True)
        frames.append((n, png))
        print(f"station {n}: {os.path.relpath(png, ROOT)}")

ims = [(n, Image.open(p).convert("RGB")) for n, p in frames]
w, h = ims[0][1].size
cols = 4 if len(ims) > 3 else len(ims)
rows = (len(ims) + cols - 1) // cols
tw, th = w // 2, h // 2
sheet = Image.new("RGB", (tw * cols, th * rows), (20, 18, 16))
for i, (n, im) in enumerate(ims):
    sheet.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    ImageDraw.Draw(sheet).text(((i % cols) * tw + 8, (i // cols) * th + 6), str(n), fill=(255, 220, 160))
path = os.path.join(OUT, f"stations_{T:g}.png")
sheet.save(path)
print(path)
