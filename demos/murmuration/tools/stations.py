"""Every station, headless, scripts running, on one contact sheet:

    python demos/murmuration/tools/stations.py [seconds] [width]

Each station is cut to with its expression timeline (no words, no flight
in) and drawn `seconds` into it (default 8), to renders/murmuration/
station_NN_<id>.png and renders/murmuration/stations.png. Set FLINT to the
flint binary if it isn't engine/target/release/flint.
"""
import glob, os, subprocess, sys
from PIL import Image, ImageDraw
F = os.environ.get("FLINT", "engine/target/release/flint")
t = sys.argv[1] if len(sys.argv) > 1 else "8"
width = int(sys.argv[2]) if len(sys.argv) > 2 else 1600
only = sys.argv[3:]
os.makedirs("renders/murmuration", exist_ok=True)
tiles = []
for tl in sorted(glob.glob("demos/murmuration/shots/timelines/[0-9]*.timeline.json")):
    sid = os.path.basename(tl).split(".")[0]
    out = f"renders/murmuration/station_{sid}.png"
    if not only or any(o in sid for o in only):
        r = subprocess.run([F, "render", "demos/murmuration/murmuration.scene.toml", "--script-time", t,
                            "--expression-timeline", tl, "--no-grid", "--width", str(width), "--height", str(width * 9 // 16),
                            "--strict-scripts", "-o", out], capture_output=True, text=True)
        if r.returncode != 0:
            print(sid, r.stderr[-800:])
    im = Image.open(out).convert("RGB").resize((640, 360))
    ImageDraw.Draw(im).text((12, 10), sid, fill=(250, 240, 220))
    tiles.append(im)
cols = 4
sheet = Image.new("RGB", (cols * 640, -(-len(tiles) // cols) * 360), (10, 10, 12))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * 640, (i // cols) * 360))
sheet.save("renders/murmuration/stations.png")
print("renders/murmuration/stations.png")
